#!/bin/bash
# One R5 lever against the delivery_area v0 splat, one variable each, on the v0 job's scratch (same images_3, poses,
# collider, laser scan and held-out split): train 3DGRUT 30k with the arm's change, then the same scorers as v0
# (grut_heldout.py, sealed splat_vs_collider.py with the laser, frame_check.py). Inside the rtos-recon image, from the
# folder holding da_v0's scratch (AWS: ~/recon/run via aws_run.sh). Takes the shared GPU lock for train and score.
#   r5.sh ARM EXP_ID     ARM: prior (MoGe-2 depth 0.2 and normal 0.1 losses from step 1000, R&D card 03 forms)
#                             cap3m (MCMC Gaussian cap 1M -> 3M); cap3m_s2 (the same, model init seed 7);
#                             cap3m_prior (cap 3M plus the prior losses); prior_smoke (cap3m_prior for 1200 steps,
#                             train only: the prior path loads, builds its targets and trains past step 1000);
#                             cap3m_mv (cap 3M plus R&D's multi-view photometric term, 0.15 from step 9000); mv_smoke
#                             (cap3m_mv for 1200 steps with the term from step 600, train only); mv_resume (300 steps of
#                             the term on card 07's converged checkpoint, train only: the gate stats on real geometry)
#                             cap3m_ppisp (cap 3M plus PPISP post-processing with its controller; 35k steps so the
#                             Gaussians get the same 30k, the last 5k distil only the controller; _s2: init seed 7); heldout_check (no
#                             training: grut_heldout.py on card 07's checkpoint must give its recorded per-view scores)
#                             ppisp_off (no training: card 23's PPISP checkpoints scored again as recorded, the gate, then
#                             with NO_POST=1, the Gaussians without the ISP); cap3m_35k (cap 3M, 35k steps, no post-processing)
#                             ppisp_static (card 26, no training: PP_STATIC replica as the gate, then crf, crf_vig and the
#                             fitted global gain and gamma on card 23's checkpoints, against card 25's ISP-on scores)
# Writes r5_<ARM>/ with metrics.json, the held-out pairs, svc_laser.json and the log; leaves r5_<ARM>.tar.
set -x
ARM=$1; EXP=$2
S=$_CONDOR_SCRATCH_DIR; export HOME=$S UV_PYTHON_INSTALL_DIR=/opt/uv-python TORCH_CUDA_ARCH_LIST=8.9
CODE=$S/code; D=$S/eth3d/delivery_area; W=$S/work/pm_da; G=$S/grut_da; O=$S/r5_$ARM
mkdir -p $CODE $O && tar xzf code.tgz -C $CODE
HELD=0
lock() { [ -n "${LOCKDIR:-}" ] || return 0; until mkdir $LOCKDIR 2>/dev/null; do sleep 20; done; HELD=1; echo "recon $EXP $1" > $LOCKDIR/owner; }
unlock() { [ "$HELD" = 1 ] || return 0; rm -f $LOCKDIR/owner; rmdir $LOCKDIR; HELD=0; }
trap unlock EXIT
[ -d $G/images_3 ] && [ -f $W/fill/collider.ply ] || { echo "run da_v0.sh first: no $G/images_3 or collider"; exit 1; }
[ -d $S/3dgrut ] || { mkdir -p $S/3dgrut && tar -C /opt/3dgrut --exclude=.venv -cf - . | tar -C $S/3dgrut -xf -; }
cd $S/3dgrut && . /opt/3dgrut/.venv/bin/activate
# MoGe and utils3d without their dependencies: a second torch in the overlay would shadow the venv's and break fused_ssim
X=$S/pyextra_r5; PIP="uv pip install -q --target $X --python /opt/3dgrut/.venv/bin/python"
[ -d $X/moge ] || { $PIP open3d==0.19.0 trimesh rtree huggingface_hub safetensors opencv-python-headless && \
  $PIP --no-deps "moge @ git+https://github.com/microsoft/MoGe.git" "utils3d @ git+https://github.com/EasternJournalist/utils3d.git"; }
export PYTHONPATH=$S/3dgrut:$S/pyextra_r5
COMMON="--config-name apps/colmap_3dgut_mcmc.yaml path=$G out_dir=$O/runs experiment_name=$ARM dataset.downsample_factor=3 dataset.load_exif=false n_iterations=30000 num_workers=8 checkpoint.iterations=[30000] export_usd.enabled=false"
if [ "$ARM" = heldout_check ]; then  # gate for a scorer change: identical per-view scores on a splat without post-processing
  lock check; python $CODE/grut_heldout.py $S/r5_cap3m/ckpt_last.pt $O/heldout > $O/check.log 2>&1; unlock
  python - $S/r5_cap3m/heldout/heldout.json $O/heldout/heldout.json <<'PY'
import json, sys
a, b = (json.load(open(p))["views"] for p in sys.argv[1:])
d = max(abs(x[k] - y[k]) for x, y in zip(a, b) for k in ("lpips", "psnr", "ssim"))
print("views", len(a), len(b), "max_abs_diff", d)
print("CHECK_OK" if len(a) == len(b) and d <= 1e-6 else "CHECK_FAIL")  # 1e-6: cuDNN kernel choice only
PY
  exit 0
fi
if [ "$ARM" = ppisp_off ]; then  # card 25: is card 23's gain in the ISP or in the Gaussians? no training
  lock score
  for a in cap3m_ppisp cap3m_ppisp_s2; do
    python $CODE/grut_heldout.py $S/r5_$a/ckpt_last.pt $O/$a/on > $O/$a.on.log 2>&1
    NO_POST=1 python $CODE/grut_heldout.py $S/r5_$a/ckpt_last.pt $O/$a/off $O/$a.off.json > $O/$a.off.log 2>&1
  done
  unlock
  python - $S $O <<'PY'
import json, sys
s, o = sys.argv[1:]
for a in ("cap3m_ppisp", "cap3m_ppisp_s2"):
    rec, on, off = (json.load(open(p))["views"] for p in (f"{s}/r5_{a}/heldout/heldout.json", f"{o}/{a}/on/heldout.json", f"{o}/{a}/off/heldout.json"))
    d = max(abs(x[k] - y[k]) for x, y in zip(rec, on) for k in ("lpips", "psnr", "ssim"))
    print(a, "gate_max_abs_diff", d, "lpips_on", round(sum(v["lpips"] for v in on) / len(on), 4), "lpips_off", round(sum(v["lpips"] for v in off) / len(off), 4))
    print("GATE_OK" if len(rec) == len(on) and d <= 1e-6 else "GATE_FAIL")
PY
  exit 0
fi
if [ "$ARM" = ppisp_static ]; then  # card 26: does one fixed post-process replace PPISP's per-view controller?
  lock score
  for a in cap3m_ppisp cap3m_ppisp_s2; do
    for m in replica crf crf_vig; do
      PP_STATIC=$m python $CODE/grut_heldout.py $S/r5_$a/ckpt_last.pt $O/$a/$m > $O/$a.$m.log 2>&1
    done
    gg=$(python $CODE/fit_gain_gamma.py $S/r5_ppisp_off/$a/off); echo "$a gain,gamma $gg"
    PP_STATIC=gg:$gg python $CODE/grut_heldout.py $S/r5_$a/ckpt_last.pt $O/$a/gg > $O/$a.gg.log 2>&1
  done
  unlock
  python - $S $O <<'PY'
import json, sys
s, o = sys.argv[1:]
V = lambda p: json.load(open(p))["views"]
out = {}
for a in ("cap3m_ppisp", "cap3m_ppisp_s2"):
    on = V(f"{s}/r5_ppisp_off/{a}/on/heldout.json")
    rep = V(f"{o}/{a}/replica/heldout.json")
    d = max(abs(x[k] - y[k]) for x, y in zip(on, rep) for k in ("lpips", "psnr", "ssim"))
    print(a, "gate_max_abs_diff", d); print("GATE_OK" if len(on) == len(rep) and d <= 1e-6 else "GATE_FAIL")
    for m in ("crf", "crf_vig", "gg"):
        v = V(f"{o}/{a}/{m}/heldout.json")
        deficit = [round(x["psnr"] - y["psnr"], 3) for x, y in zip(on, v)]
        out.setdefault(m, {})[a] = {"psnr_deficit_db": deficit, "max_deficit_db": max(deficit),
                                     "lpips_mean": round(sum(y["lpips"] for y in v) / len(v), 4), "views": [y["view"] for y in v]}
for m, r in out.items():
    ok = all(x["max_deficit_db"] <= 1.0 and x["lpips_mean"] <= 0.20 for x in r.values())
    print(m, json.dumps({a: (x["max_deficit_db"], x["lpips_mean"]) for a, x in r.items()}), "PASS" if ok else "FAIL")
json.dump(out, open(f"{o}/static_summary.json", "w"), indent=1)
PY
  exit 0
fi
if [ "$ARM" = c27_export ]; then  # card 27: card 23 seed 42 with PPISP as Omniverse SPG shaders and the controller
  mkdir -p $S/c27; lock export
  python -m threedgrut.export.scripts.export_usd -c $S/r5_cap3m_ppisp/ckpt_last.pt -o $S/c27/ppisp_spg.usdz --format nurec \
    --no-transform --ppisp-integration-mode spg-runtime --enable-ppisp-controller-export > $S/c27/export.log 2>&1; echo "export rc $?"
  unlock; exit 0
fi
if [ "$ARM" = c27_score ]; then  # card 27: the Isaac renders through the sealed scorer, 3DGRUT's photo and alpha per view
  I=$S/c27; K=$S/r5_cap3m_ppisp/ckpt_last.pt; lock score
  PNG_FROM=$I/isaac_r:ldr python $CODE/grut_heldout.py $S/r5_cap3m/ckpt_last.pt $I/score_R > $I/score_R.log 2>&1
  for a in ldr ae spg; do
    [ -f $I/isaac_p/${a}_0.png ] && PNG_FROM=$I/isaac_p:$a python $CODE/grut_heldout.py $K $I/score_p$a > $I/score_p$a.log 2>&1
  done
  HDR_FROM=$I/isaac_p python $CODE/grut_heldout.py $K $I/score_B > $I/score_B.log 2>&1
  HDR_FROM=$I/isaac_p NO_POST=1 python $CODE/grut_heldout.py $K $I/score_hdr > $I/score_hdr.log 2>&1
  unlock
  python - $I <<'PY'
import json, os, sys
I = sys.argv[1]
V = lambda a: json.load(open(f"{I}/score_{a}/heldout.json"))["views"]
R = V("R"); out = {"R": {"lpips": [r["lpips"] for r in R], "psnr": [r["psnr"] for r in R]}}
for a, arm in (("pspg", "A"), ("B", "B"), ("pae", "C"), ("pldr", "ppisp_gaussians_isaac_default"), ("hdr", "isaac_hdr_no_post")):
    if not os.path.exists(f"{I}/score_{a}/heldout.json"):
        print(arm, "missing"); continue
    v = V(a); lp = sum(x["lpips"] for x in v) / len(v); drop = max(r["psnr"] - x["psnr"] for r, x in zip(R, v))
    ok = lp <= 0.20 and sum(r["lpips"] for r in R) / len(R) - lp > 0.006 and drop <= 1.0
    out[arm] = {"lpips": [x["lpips"] for x in v], "psnr": [x["psnr"] for x in v], "lpips_mean": lp, "max_psnr_drop_vs_R": drop,
                "counts": ok if arm in "ABC" else None}
    print(arm, round(lp, 4), round(drop, 3), "COUNTS" if ok and arm in "ABC" else "")
print("R", round(sum(out["R"]["lpips"]) / 6, 4), round(sum(out["R"]["psnr"]) / 6, 3))
json.dump(out, open(f"{I}/c27_summary.json", "w"), indent=1)
PY
  exit 0
fi
if [ "$ARM" = c28_train ]; then  # card 28: 3DGRUT's cap3m render of 6 training views (the target the settings must match)
  lock render; SPLIT=train python $CODE/grut_heldout.py $S/r5_cap3m/ckpt_last.pt $S/c28/grut_train > $S/c28/grut_train.log 2>&1; unlock; exit 0
fi
if [ "$ARM" = c28_select ]; then  # card 28: the declared rule, on training views only
  lock select
  python - $S/c28 $CODE <<'PY'
import json, sys
import numpy as np
from PIL import Image
I, code = sys.argv[1:]; sys.path.insert(0, code)
import compare_eval
from torchmetrics.image import StructuralSimilarityIndexMeasure
from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity
met = {"ssim": StructuralSimilarityIndexMeasure(data_range=1.0).cuda(), "lpips": LearnedPerceptualImagePatchSimilarity(net_type="alex", normalize=True).cuda()}
L = lambda p: np.asarray(Image.open(p).convert("RGB"), np.float32) / 255
cands = json.load(open(f"{I}/candidates.json")); out = {}
for c in cands:
    rows = [compare_eval.scores(L(f"{I}/isaac_train/{c}_{i}.png"), L(f"{I}/grut_train/render_{i}.png"), np.ones((1378, 2069), bool), met) for i in range(6)]
    out[c] = {"lpips_vs_grut": float(np.mean([r["lpips"] for r in rows])), "psnr_vs_grut": float(np.mean([r["psnr"] for r in rows]))}
    print(c, round(out[c]["lpips_vs_grut"], 4), round(out[c]["psnr_vs_grut"], 2))
eff = float(np.abs(L(f"{I}/isaac_train/clamp_0.png") - L(f"{I}/isaac_train/default_0.png")).mean())
print("settings_effect", eff)
if eff < 0.5 / 255:
    print("NO_EFFECT: the tone map setting changes nothing"); sys.exit(0)
pick = min(out, key=lambda c: out[c]["lpips_vs_grut"])
json.dump({"scores": out, "chosen": pick}, open(f"{I}/selection.json", "w"), indent=1)
json.dump({pick: cands[pick]}, open(f"{I}/chosen.json", "w"), indent=1)
print("CHOSEN", pick)
PY
  unlock; exit 0
fi
if [ "$ARM" = c28_score ]; then  # card 28: the chosen setting on the held-out views, against the photos (and against 3DGRUT)
  I=$S/c28; c=$(python -c "import json;print(next(iter(json.load(open('$I/chosen.json')))))"); lock score
  PNG_FROM=$I/isaac_held:$c python $CODE/grut_heldout.py $S/r5_cap3m/ckpt_last.pt $I/score_held > $I/score_held.log 2>&1
  unlock; grep "^mean" $I/score_held.log; exit 0
fi
if [ "$ARM" = c29_export ]; then  # card 29: cap3m seed 7 (card 12) exported like cap3m.usdz
  mkdir -p $S/c29; lock export
  python -m threedgrut.export.scripts.export_usd -c $S/r5_cap3m_s2/ckpt_last.pt -o $S/c29/cap3m_s2.usdz --format nurec --no-transform --no-cameras > $S/c29/export.log 2>&1; echo "export rc $?"
  unlock; exit 0
fi
if [ "$ARM" = c29_select ]; then  # card 29: AA choice and the gain, on card 28's training views only (Isaac against 3DGRUT renders)
  lock select
  python - $S/c29 $S/c28/grut_train $CODE <<'PY'
import json, sys
import numpy as np
from PIL import Image
I, G, code = sys.argv[1:]; sys.path.insert(0, code)
import compare_eval
from torchmetrics.image import StructuralSimilarityIndexMeasure
from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity
met = {"ssim": StructuralSimilarityIndexMeasure(data_range=1.0).cuda(), "lpips": LearnedPerceptualImagePatchSimilarity(net_type="alex", normalize=True).cuda()}
L = lambda p: np.asarray(Image.open(p).convert("RGB"), np.float32) / 255
cands = json.load(open(f"{I}/candidates.json")); g = [L(f"{G}/render_{i}.png") for i in range(6)]
lp = lambda imgs: float(np.mean([compare_eval.scores(x, y, np.ones(y.shape[:2], bool), met)["lpips"] for x, y in zip(imgs, g)]))
out = {c: lp([L(f"{I}/isaac_train/{c}_{i}.png") for i in range(6)]) for c in cands}
eff = float(np.mean([np.abs(L(f"{I}/isaac_train/aa_off_{i}.png") - L(f"{I}/isaac_train/base_{i}.png")).mean() for i in range(6)]))
print("lpips_vs_grut", json.dumps({k: round(v, 4) for k, v in out.items()}), "aa_effect", round(eff, 5))
pick = min(out, key=out.get) if eff >= 0.5 / 255 else "base"
x = np.concatenate([L(f"{I}/isaac_train/{pick}_{i}.png").ravel() for i in range(6)]); y = np.concatenate([a.ravel() for a in g])
gain = float((x * y).sum() / (x * x).sum())
with_gain = lp([np.clip(L(f"{I}/isaac_train/{pick}_{i}.png") * gain, 0, 1) for i in range(6)])
use_gain = with_gain < out[pick]
print("chosen", pick, "gain", round(gain, 4), "lpips_with_gain", round(with_gain, 4), "use_gain", use_gain)
json.dump({"lpips_vs_grut": out, "aa_effect": eff, "aa_has_effect": eff >= 0.5 / 255, "chosen": pick, "gain": gain,
           "lpips_with_gain": with_gain, "use_gain": bool(use_gain)}, open(f"{I}/selection.json", "w"), indent=1)
held = {"base": cands["base"]}
if pick != "base":
    held[pick] = cands[pick]
json.dump(held, open(f"{I}/held_candidates.json", "w"), indent=1)
print("SELECTED")
PY
  unlock; exit 0
fi
if [ "$ARM" = c29_score ]; then  # card 29: held-out scores for both seeds, base and final (final = chosen, times the gain if kept)
  I=$S/c29; lock score
  python - $I <<'PY'
import json, sys
import numpy as np
from PIL import Image
I = sys.argv[1]; sel = json.load(open(f"{I}/selection.json"))
g = sel["gain"] if sel["use_gain"] else 1.0
for d in ("isaac_held42", "isaac_held7", "v601"):
    for i in range(6):
        try:
            x = np.asarray(Image.open(f"{I}/{d}/{sel['chosen']}_{i}.png").convert("RGB"), np.float32) / 255
        except FileNotFoundError:
            continue
        Image.fromarray((np.clip(x * g, 0, 1) * 255).round().astype(np.uint8)).save(f"{I}/{d}/final_{i}.png")
PY
  for a in "isaac_held42:base r5_cap3m s42_base" "isaac_held42:final r5_cap3m s42_final" "isaac_held7:base r5_cap3m_s2 s7_base" "isaac_held7:final r5_cap3m_s2 s7_final" "v601:final r5_cap3m s42_final_601"; do
    set -- $a; [ -f $I/${1%%:*}/${1##*:}_0.png ] || continue
    PNG_FROM=$I/$1 python $CODE/grut_heldout.py $S/$2/ckpt_last.pt $I/score_$3 > $I/score_$3.log 2>&1
  done
  unlock
  python - $S $I <<'PY'
import json, os, sys
import numpy as np
S, I = sys.argv[1:]
M = lambda p: json.load(open(p))
grut = {"42": M(f"{S}/r5_cap3m/heldout/heldout.json"), "7": M(f"{S}/r5_cap3m_s2/heldout/heldout.json")}
out = {"grut_lpips": {k: v["mean"]["lpips"] for k, v in grut.items()}, "grut_psnr": {k: v["mean"]["psnr"] for k, v in grut.items()}}
need = ("s42_base", "s42_final", "s7_base", "s7_final")
for k in need + ("s42_final_601",):
    p = f"{I}/score_{k}/heldout.json"
    if not os.path.exists(p):
        continue
    h = M(p); g = grut["42" if k.startswith("s42") else "7"]["views"]
    out[k] = {"lpips": h["mean"]["lpips"], "psnr": h["mean"]["psnr"], "per_view": [v["lpips"] for v in h["views"]],
              "paired_gaps": [v["lpips"] - w["lpips"] for v, w in zip(h["views"], g)]}
missing = [k for k in need if k not in out]
if missing:
    print("C29_SCORE_MISSING", missing); json.dump(out, open(f"{I}/c29_summary.json", "w"), indent=1); sys.exit(1)
def stats(a, b):
    x = np.array(out[a]["paired_gaps"] + out[b]["paired_gaps"])
    return {"mean": float(x.mean()), "se": float(x.std(ddof=1) / np.sqrt(len(x))), "positive": int((x > 0).sum()), "n": len(x)}
out["base_gap"], out["final_gap"] = stats("s42_base", "s7_base"), stats("s42_final", "s7_final")
c28 = M(f"{S}/c28/score_held/heldout.json")["views"]
d = [a["lpips"] - b for a, b in zip(c28, out["s42_base"]["per_view"])]
out["repeat_spread_lpips"] = {"max_abs": float(max(abs(x) for x in d)), "mean": float(np.mean(d))}
out["seed7_psnr_minus_grut"] = out["s7_base"]["psnr"] - out["grut_psnr"]["7"]
b, f = out["base_gap"]["mean"], out["final_gap"]["mean"]
out["rule"] = ("base_meets_bar" if b <= 0.01 else "base_misses_bar") + (
    ", final_replaces" if b - f > 0.003 and f <= 0.01 else ", final_best_known" if b - f > 0.003 else ", base_stays")
print("base_gap", json.dumps(out["base_gap"]), "final_gap", json.dumps(out["final_gap"]))
print("repeat", json.dumps(out["repeat_spread_lpips"]), "seed7_psnr_minus_grut", round(out["seed7_psnr_minus_grut"], 3))
print("RULE", out["rule"])
json.dump(out, open(f"{I}/c29_summary.json", "w"), indent=1)
PY
  exit 0
fi
if [ "$ARM" = c31_select ]; then  # card 31: per-arm gates on card 28's 6 training views (Isaac against 3DGRUT renders); fixes the adoption candidate
  lock select
  python - $S/c31 $S/c28/grut_train $CODE <<'PY'
import json, sys
import numpy as np
from PIL import Image
I, G, code = sys.argv[1:]; sys.path.insert(0, code)
import compare_eval
from shift_map import fit, tiles
from torchmetrics.image import StructuralSimilarityIndexMeasure
from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity
met = {"ssim": StructuralSimilarityIndexMeasure(data_range=1.0).cuda(), "lpips": LearnedPerceptualImagePatchSimilarity(net_type="alex", normalize=True).cuda()}
L = lambda p: np.asarray(Image.open(p).convert("RGB"), np.float32) / 255
g = [L(f"{G}/render_{i}.png") for i in range(6)]
out = {}
for c in ("base", "dlaa", "pad", "dlaa_pad"):
    x = [L(f"{I}/isaac_train/{c}_{i}.png") for i in range(6)]
    lp = float(np.mean([compare_eval.scores(a, b, np.ones(b.shape[:2], bool), met)["lpips"] for a, b in zip(x, g)]))
    f = [fit(tiles(a, b)) for a, b in zip(x, g)]
    sh = {f"{d}_{q}": float(np.mean([v[d][q] for v in f])) for d in ("dx", "dy") for q in ("const", "per_1000px_u", "per_1000px_v")}
    out[c] = {"lpips_vs_grut": lp, "shift": sh}
    print(c, round(lp, 4), json.dumps({k: round(v, 3) for k, v in sh.items()}), flush=True)
# pad must remove the x offset and scale (to 0.05) and leave the other four terms within 0.05 of its own no-pad setting's
pad_ok = all(abs(out[c]["shift"][k]) <= 0.05 for c in ("pad", "dlaa_pad") for k in ("dx_const", "dx_per_1000px_u")) and all(
    abs(out[c]["shift"][k] - out[r]["shift"][k]) <= 0.05 for c, r in (("pad", "base"), ("dlaa_pad", "dlaa"))
    for k in ("dx_per_1000px_v", "dy_const", "dy_per_1000px_u", "dy_per_1000px_v"))
dlaa_ok = out["base"]["lpips_vs_grut"] - out["dlaa"]["lpips_vs_grut"] >= 0.003
arms = {"a": "dlaa"} if dlaa_ok else {}
if pad_ok:
    arms["b"] = "pad"
    if dlaa_ok:
        arms["c"] = "dlaa_pad"
adopt = min(arms.values(), key=lambda c: out[c]["lpips_vs_grut"]) if arms else None
json.dump({"train": out, "pad_gate": pad_ok, "dlaa_gate": dlaa_ok, "arms": arms, "adoption_candidate": adopt}, open(f"{I}/selection.json", "w"), indent=1)
cands = json.load(open(f"{I}/candidates.json"))
json.dump({c: cands[c] for c in ["base"] + list(arms.values())}, open(f"{I}/held_candidates.json", "w"), indent=1)  # in-session base
print("GATES pad", "PASS" if pad_ok else "FAIL", "dlaa", "PASS" if dlaa_ok else "FAIL", "arms", json.dumps(arms), "adopt", adopt)
PY
  unlock; exit 0
fi
if [ "$ARM" = c35 ]; then  # card 35, one lock: 3DGRUT's PPISP render as recorded (G, saving its radiance), the 8-bit inputs, the
  # smoke gate (P60), then PPISP (controller, prior 0, as card 23 scored) on each input against the photos. Gives up on the lock at 23:00 UTC.
  I=$S/c35; K=$S/r5_cap3m_ppisp/ckpt_last.pt; mkdir -p $I/g8 $I/i8
  if [ -n "${LOCKDIR:-}" ]; then
    until mkdir $LOCKDIR 2>/dev/null; do [ $(date -u +%H%M) -lt 2300 ] || { echo "C35_NO_LOCK by 23:00" > $I/step.txt; exit 3; }; sleep 20; done
    HELD=1; echo "recon $EXP c35" > $LOCKDIR/owner
  fi
  LOG_CTRL=1 SAVE_RAD=1 python $CODE/grut_heldout.py $K $I/score_G > $I/score_G.log 2>&1; grep "^mean" $I/score_G.log || { echo "C35_FAIL G" > $I/step.txt; exit 1; }
  python - $I $S/c34/isaac $S/r5_ppisp_off/cap3m_ppisp/on <<'PY' || { echo "C35_SMOKE_FAIL" > $I/step.txt; exit 1; }
import json, sys
import numpy as np
from PIL import Image
I, P, ON = sys.argv[1:]
enc = lambda x: np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)  # linear to sRGB
dec = lambda y: np.where(y <= 0.04045, y / 12.92, ((y + 0.055) / 1.055) ** 2.4)  # sRGB to linear
q8 = lambda x: np.round(x * 255) / 255
bad = []
try:
    g, ref = json.load(open(f"{I}/score_G/heldout.json"))["views"], json.load(open(f"{ON}/heldout.json"))["views"]
    d = max(abs(a["lpips"] - b["lpips"]) for a, b in zip(g, ref))
    if len(g) != 6 or [a["view"] for a in g] != [b["view"] for b in ref] or d > 0.0005:
        bad.append(f"G does not reproduce card 23 (max LPIPS diff {d:.5f})")
except Exception as e:
    bad.append(f"G scores unreadable: {e}")
for i in range(6):  # Isaac's product is 3DGRUT's radiance decoded as sRGB, written as 8 bits (card 34): its sRGB encode is the radiance
    try:
        r = np.clip(np.load(f"{I}/score_G/rad_{i}.npy").astype(np.float64), 0, 1)
        x = {"g8": enc(q8(dec(r))),  # 3DGRUT's radiance through the same path, without Isaac
             "i8": enc(np.asarray(Image.open(f"{P}/authored_{i}.png").convert("RGB"), np.float64) / 255)}
    except Exception as e:
        bad.append(f"view {i}: {e}"); continue
    raw = np.asarray(Image.open(f"{P}/authored_{i}.png").convert("RGB"))
    keep = raw.max(2) < 250  # pixels Isaac did not clip
    m = float(10 * np.log10(1 / np.mean((x["i8"][keep] - x["g8"][keep]) ** 2)))
    clip_g, clip_i = float((r.max(2) >= 1).mean()), float((raw.max(2) >= 254).mean())
    print(f"view {i}: i8 vs g8 before PPISP {m:.2f} dB on unclipped pixels; clipped share 3DGRUT {clip_g:.4f} Isaac {clip_i:.4f}", flush=True)
    if m < 33:
        bad.append(f"view {i}: i8 vs g8 {m:.2f} dB before PPISP (card 34 measured 35 to 39; wrong transform or view order)")
    if abs(clip_g - clip_i) > 0.01:
        bad.append(f"view {i}: clipped share 3DGRUT {clip_g:.4f} against Isaac {clip_i:.4f}")
    for a, v in x.items():
        if v.shape != (1378, 2069, 3) or not (v.min() >= 0 and v.max() <= 1) or v.mean() * 255 < 5:
            bad.append(f"{a} view {i}: shape {v.shape}, range {v.min():.3f} to {v.max():.3f}, mean {v.mean() * 255:.2f} of 255")
        np.save(f"{I}/{a}/hdr_{i}.npy", v.astype(np.float32))
print("SMOKE", "OK" if not bad else "FAIL " + "; ".join(bad), flush=True)
sys.exit(1 if bad else 0)
PY
  for a in g8 i8; do LOG_CTRL=1 HDR_FROM=$I/$a python $CODE/grut_heldout.py $K $I/score_$a > $I/score_$a.log 2>&1
    grep "^mean" $I/score_$a.log || { echo "C35_FAIL $a" > $I/step.txt; exit 1; }; done
  PNG_FROM=$S/c34/isaac:authored python $CODE/grut_heldout.py $K $I/score_raw > $I/score_raw.log 2>&1  # Isaac's product, no PPISP
  grep "^mean" $I/score_raw.log || { echo "C35_FAIL raw" > $I/step.txt; exit 1; }
  echo "C35_SCORED" > $I/step.txt; unlock; exit 0
fi
if [ "$ARM" = c34_score ]; then  # card 34: the selected tone candidate and the plain control, against the photos; masks from card 23's checkpoint
  I=$S/c34; lock score
  for c in $(cat $I/selected.txt) plain; do
    PNG_FROM=$I/isaac:$c python $CODE/grut_heldout.py $S/r5_cap3m_ppisp/ckpt_last.pt $I/score_$c > $I/score_$c.log 2>&1
    grep "^mean" $I/score_$c.log
  done
  unlock; exit 0
fi
if [ "$ARM" = c31_score ]; then  # card 31: held-out scores of base and the arms that passed, both seeds; reference = in-session base
  I=$S/c31; lock score
  for c in $(python -c "import json;print(' '.join(json.load(open('$I/held_candidates.json'))))"); do
    for a in "isaac_held42 r5_cap3m s42" "isaac_held7 r5_cap3m_s2 s7" "v601 r5_cap3m s42_601"; do
      set -- $a; [ -f $I/$1/${c}_0.png ] || continue
      PNG_FROM=$I/$1:$c python $CODE/grut_heldout.py $S/$2/ckpt_last.pt $I/score_$3_$c > $I/score_$3_$c.log 2>&1
    done
  done
  unlock
  python - $S $I <<'PY'
import json, os, sys
import numpy as np
S, I = sys.argv[1:]
M = lambda p: json.load(open(p))
sel = M(f"{I}/selection.json")
grut = {"s42": M(f"{S}/r5_cap3m/heldout/heldout.json")["views"], "s7": M(f"{S}/r5_cap3m_s2/heldout/heldout.json")["views"]}
def views(p):  # six held-out views, in 3DGRUT's order (card 31 critic: never let zip truncate or misalign)
    v = M(p)["views"]; assert len(v) == 6, p; return v
def pairs(h, ref):
    for s in h:
        assert [x["view"] for x in h[s]] == [x["view"] for x in ref[s]], (s, "view order")
    return [(x, y) for s in h for x, y in zip(h[s], ref[s])]
for s in grut:
    assert len(grut[s]) == 6
def st(x):
    x = np.array(x); return {"mean": float(x.mean()), "se": float(x.std(ddof=1) / np.sqrt(len(x))), "positive": int((x > 0).sum()), "n": len(x)}
p = {s: f"{I}/score_{s}_base/heldout.json" for s in ("s42", "s7")}
if not all(os.path.exists(q) for q in p.values()):
    print("C31_SCORE_MISSING base"); sys.exit(1)
base = {s: views(q) for s, q in p.items()}
c29 = {s: views(f"{S}/c29/score_{s}_base/heldout.json") for s in ("s42", "s7")}
c29_rep = M(f"{S}/c29/c29_summary.json")["repeat_spread_lpips"]["max_abs"]
d = [x["lpips"] - y["lpips"] for x, y in pairs(base, c29)]
out = {"base_gap": st([x["lpips"] - y["lpips"] for x, y in pairs(base, grut)]),
       "base_vs_card29_base": {"mean": float(np.mean(d)), "max_abs": float(max(abs(x) for x in d)), "card29_repeat_max_abs": c29_rep}, "arms": {}}
print("base_vs_card29_base", json.dumps(out["base_vs_card29_base"]), flush=True)
if abs(out["base_vs_card29_base"]["mean"]) > max(c29_rep, 0.001):  # card 29's repeat spread was exactly 0; floor 0.001
    print("C31_BASE_DRIFT: in-session base differs from card 29's base by more than card 29's repeat spread")
    json.dump(out, open(f"{I}/c31_summary.json", "w"), indent=1); sys.exit(1)
for arm, c in sel["arms"].items():
    p = {s: f"{I}/score_{s}_{c}/heldout.json" for s in ("s42", "s7")}
    if not all(os.path.exists(q) for q in p.values()):
        print("C31_SCORE_MISSING", arm, c); json.dump(out, open(f"{I}/c31_summary.json", "w"), indent=1); sys.exit(1)
    h = {s: views(q) for s, q in p.items()}
    r = {"setting": c, "lpips": {s: float(np.mean([v["lpips"] for v in h[s]])) for s in h},
         "gap": st([v["lpips"] - g["lpips"] for v, g in pairs(h, grut)]),
         "minus_base": st([v["lpips"] - b["lpips"] for v, b in pairs(h, base)]),
         "max_psnr_drop_vs_base_db": float(max(b["psnr"] - v["psnr"] for v, b in pairs(h, base)))}
    q = f"{I}/score_s42_601_{c}/heldout.json"
    if os.path.exists(q):
        r["isaac_6_0_1_lpips_s42"] = M(q)["mean"]["lpips"]
    out["arms"][arm] = r
    print(arm, c, "gap", json.dumps(r["gap"]), "minus_base", json.dumps(r["minus_base"]), flush=True)
a = sel["adoption_candidate"]; ar = next((k for k, v in sel["arms"].items() if v == a), None)
if ar is None:
    out["rule"] = "no_arm_passed_its_gate, card_28_setting_stays"
elif not sel["pad_gate"]:
    out["rule_note"] = "pad gate failed: the two-fault hypothesis is refuted for the offset; adoption is DLAA alone"
else:
    d, gp = -out["arms"][ar]["minus_base"]["mean"], out["arms"][ar]["gap"]["mean"]
    ok = d > 0.003 and out["arms"][ar]["max_psnr_drop_vs_base_db"] <= 1.0
    out["rule"] = f"{a} " + ("replaces_card_28_setting" if ok else "does_not_replace") + (", meets_0.01_bar" if ok and gp <= 0.01 else "")
print("base_gap", json.dumps(out["base_gap"])); print("RULE", out["rule"])
json.dump(out, open(f"{I}/c31_summary.json", "w"), indent=1)
PY
  exit 0
fi
if [ "$ARM" = c30_train_rad ]; then  # card 30: 3DGRUT's float radiance of the PPISP Gaussians on card 28's 6 training views
  mkdir -p $S/c30; lock render
  SAVE_RAD=1 SPLIT=train NO_POST=1 python $CODE/grut_heldout.py $S/r5_cap3m_ppisp/ckpt_last.pt $S/c30/grut_train_rad > $S/c30/grut_train_rad.log 2>&1
  SPLIT=train python $CODE/grut_heldout.py $S/r5_cap3m_ppisp/ckpt_last.pt $S/c30/grut_train_pp > $S/c30/grut_train_pp.log 2>&1
  unlock; exit 0
fi
if [ "$ARM" = c30_gate ]; then  # card 30 smoke gate on the 6 training views only: B's calibration and A's checks, written to c30/gate.txt
  I=$S/c30; K=$S/r5_cap3m_ppisp/ckpt_last.pt; lock gate
  python - $I <<'PY' > $I/calib.log 2>&1
import json, sys
import numpy as np
I = sys.argv[1]
g = np.concatenate([np.load(f"{I}/grut_train_rad/rad_{i}.npy").astype(np.float64).ravel() for i in range(6)])
h = np.concatenate([np.load(f"{I}/isaac_train/hdr_{i}.npy").astype(np.float64).ravel() for i in range(6)])
m = (g > 0.02) & (g < 1) & (h > 1e-4) & np.isfinite(h)
clip = float(np.percentile(g, 99.9))
k1 = float(np.median(g[m] / h[m]))  # candidate 1: scale only
gam, lk = np.polyfit(np.log(h[m]), np.log(g[m]), 1)  # candidate 2: scale and power, log-linear least squares
json.dump({"clip": clip, "cands": {"scale": {"scale": k1, "gamma": 1.0}, "scale_power": {"scale": float(np.exp(lk)), "gamma": float(gam)}},
           "isaac_hdr_max": float(h[np.isfinite(h)].max()), "isaac_hdr_nonfinite": int((~np.isfinite(h)).sum())}, open(f"{I}/calib.json", "w"), indent=1)
PY
  for c in scale scale_power; do
    k=$(python -c "import json;print(json.load(open('$I/calib.json'))['cands']['$c']['scale'])"); gm=$(python -c "import json;print(json.load(open('$I/calib.json'))['cands']['$c']['gamma'])")
    cl=$(python -c "import json;print(json.load(open('$I/calib.json'))['clip'])")
    SPLIT=train HDR_FROM=$I/isaac_train HDR_SCALE=$k HDR_GAMMA=$gm HDR_CLIP=$cl python $CODE/grut_heldout.py $K $I/train_B_$c > $I/train_B_$c.log 2>&1
  done
  unlock
  python - $I $CODE <<'PY' > $I/gate.txt 2>&1
import json, os, sys
import numpy as np
from PIL import Image
I, code = sys.argv[1:]; sys.path.insert(0, code)
import compare_eval
from torchmetrics.image import StructuralSimilarityIndexMeasure
from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity
met = {"ssim": StructuralSimilarityIndexMeasure(data_range=1.0).cuda(), "lpips": LearnedPerceptualImagePatchSimilarity(net_type="alex", normalize=True).cuda()}
L = lambda p: np.asarray(Image.open(p).convert("RGB"), np.float64) / 255
pp = [L(f"{I}/grut_train_pp/render_{i}.png") for i in range(6)]  # 3DGRUT's PPISP-on training renders
msk = [np.load(f"{I}/grut_train_rad/rad_{i}.npy").astype(np.float64).max(-1) > 0.005 for i in range(6)]  # pixels the Gaussians cover
psnr = lambda a, b, m: float(-10 * np.log10(((a - b) ** 2)[m].mean()))
info = json.load(open(f"{I}/isaac_train/isaac_c30.json")); out = {}
# B: calibrated Isaac HDR through PPISP against 3DGRUT radiance through PPISP (same PPISP path), covered pixels
bp = {}
for c in ("scale", "scale_power"):
    f = [f"{I}/train_B_{c}/render_{i}.png" for i in range(6)]
    bp[c] = float(np.mean([psnr(L(x), y, m) for x, y, m in zip(f, pp, msk)])) if all(os.path.exists(x) for x in f) else None
ok_b = [c for c in bp if bp[c] is not None]
if not ok_b:
    print("SMOKE_FAIL arm B training renders missing"); sys.exit(0)
bc = max(ok_b, key=bp.get); out["B"] = {"psnr_vs_grut_ppisp": bp, "chosen": bc, "ok": bp[bc] >= 25}
cal = json.load(open(f"{I}/calib.json")); cal["chosen"] = bc; json.dump(cal, open(f"{I}/calib.json", "w"), indent=1)
# A: all six spg views; empty image = shaders unresolved (drop), any other fault = stop
errs = [v["errors"].get("spg") for v in info["views"]]
if any(e and not v.get("spg_empty") for e, v in zip(errs, info["views"])):
    print("SMOKE_FAIL arm A script fault", [v["errors"].get("spg", "")[-200:] for v in info["views"]]); sys.exit(0)
if any(errs):
    out["A"] = {"ok": False, "why": "empty image"}
else:
    s = [L(f"{I}/isaac_train/spg_{i}.png") for i in range(6)]; l = [L(f"{I}/isaac_train/ldr_{i}.png") for i in range(6)]
    def fit(a, b, m):  # per-channel cubic from a to b on covered pixels, then PSNR: alignment regardless of tone
        r = np.empty_like(a)
        for ch in range(3):
            p = np.polyfit(a[..., ch][m], b[..., ch][m], 3); r[..., ch] = np.polyval(p, a[..., ch])
        return psnr(np.clip(r, 0, 1), b, m)
    align = [fit(x, y, m) for x, y, m in zip(l, s, msk)]
    diff = [float(np.abs(x - y)[m].mean()) for x, y, m in zip(s, l, msk)]
    lp = lambda imgs: float(np.mean([compare_eval.scores(x.astype(np.float32), y.astype(np.float32), np.ones(y.shape[:2], bool), met)["lpips"] for x, y in zip(imgs, pp)]))
    ls, ll = lp(s), lp(l)
    ok = min(align) >= 30 and min(diff) >= 0.5 / 255 and ls < ll
    out["A"] = {"align_psnr_after_tone_fit": align, "mean_abs_vs_ldr": diff, "lpips_vs_grut_ppisp_spg": ls, "lpips_vs_grut_ppisp_ldr": ll, "ok": bool(ok)}
json.dump(out, open(f"{I}/gate.json", "w"), indent=1)
print(json.dumps(out))
print("SMOKE_OK", "A_OK" if out["A"]["ok"] else "A_DROP", "B_OK" if out["B"]["ok"] else "B_DROP")
PY
  exit 0
fi
if [ "$ARM" = c30_score ]; then  # card 30: arms that passed the smoke gate, on the held-out views, against REF (declared on the card)
  I=$S/c30; K=$S/r5_cap3m_ppisp/ckpt_last.pt; lock score
  grep -q A_OK $I/gate.txt && PNG_FROM=$I/isaac_held:spg python $CODE/grut_heldout.py $K $I/score_A > $I/score_A.log 2>&1
  if grep -q B_OK $I/gate.txt; then
    eval $(python -c "import json;c=json.load(open('$I/calib.json'));d=c['cands'][c['chosen']];print(f\"k={d['scale']} gm={d['gamma']} cl={c['clip']}\")")
    HDR_FROM=$I/isaac_held HDR_SCALE=$k HDR_GAMMA=$gm HDR_CLIP=$cl python $CODE/grut_heldout.py $K $I/score_B > $I/score_B.log 2>&1
  fi
  unlock
  python - $S $I <<'PY'
import json, os, sys
S, I = sys.argv[1:]
ref = json.load(open(f"{S}/c28/score_held/heldout.json"))["views"]  # card 30 locked before card 29 closed: card 28's 0.2144
rl = sum(r["lpips"] for r in ref) / len(ref); out = {"ref_lpips": rl}
gate = open(f"{I}/gate.txt").read()
for a in ("A", "B"):
    p = f"{I}/score_{a}/heldout.json"
    if f"{a}_OK" not in gate:
        print(a, "dropped at the smoke gate"); continue
    if not os.path.exists(p):
        print("C30_SCORE_MISSING", a); sys.exit(1)
    v = json.load(open(p))["views"]; lp = sum(x["lpips"] for x in v) / len(v); drop = max(r["psnr"] - x["psnr"] for r, x in zip(ref, v))
    ok = lp <= 0.20 and rl - lp > 0.006 and drop <= 1.0
    out[a] = {"lpips": lp, "psnr": sum(x["psnr"] for x in v) / len(v), "per_view_lpips": [x["lpips"] for x in v], "max_psnr_drop_vs_ref": drop, "counts": ok,
              "coverage": sum(x["coverage"] for x in v) / len(v), "ref_coverage": sum(r["coverage"] for r in ref) / len(ref)}
    print(a, round(lp, 4), round(drop, 3), "COUNTS" if ok else "")
out["counting_arm"] = next((a for a in ("A", "B") if out.get(a, {}).get("counts")), None)
print("RESULT counting_arm", out["counting_arm"])
json.dump(out, open(f"{I}/c30_summary.json", "w"), indent=1)
PY
  exit 0
fi
lock train; t=$(date +%s)
case $ARM in
  prior) python $CODE/grut_prior_train.py 0.2 0.1 1000 $D/dslr_calibration_undistorted $COMMON ;;
  cap3m) python train.py $COMMON strategy.add.max_n_gaussians=3000000 ;;
  cap3m_s2) python train.py $COMMON strategy.add.max_n_gaussians=3000000 seed_initialization=7 ;;  # run-to-run noise
  cap3m_prior) python $CODE/grut_prior_train.py 0.2 0.1 1000 $D/dslr_calibration_undistorted $COMMON strategy.add.max_n_gaussians=3000000 ;;
  cap3m_mv) python $CODE/grut_mv_train.py 0.15 9000 $COMMON strategy.add.max_n_gaussians=3000000 ;;
  mv_resume) python $CODE/grut_mv_train.py 0.15 30000 $COMMON strategy.add.max_n_gaussians=3000000 resume=$S/r5_cap3m/ckpt_last.pt n_iterations=30300 checkpoint.iterations=[30300] ;;  # the term on card 07's converged splat
  cap3m_ppisp) python train.py $COMMON strategy.add.max_n_gaussians=3000000 post_processing.method=ppisp n_iterations=35000 checkpoint.iterations=[35000] ;;
  cap3m_35k) python train.py $COMMON strategy.add.max_n_gaussians=3000000 n_iterations=35000 checkpoint.iterations=[35000] ;;  # card 23's step count, no PPISP
  cap3m_ppisp_s2) python train.py $COMMON strategy.add.max_n_gaussians=3000000 post_processing.method=ppisp n_iterations=35000 checkpoint.iterations=[35000] seed_initialization=7 ;;
  mv_smoke) python $CODE/grut_mv_train.py 0.15 600 $COMMON strategy.add.max_n_gaussians=3000000 n_iterations=1200 checkpoint.iterations=[1200] ;;
  prior_smoke) python $CODE/grut_prior_train.py 0.2 0.1 1000 $D/dslr_calibration_undistorted $COMMON strategy.add.max_n_gaussians=3000000 n_iterations=1200 checkpoint.iterations=[1200] ;;
  *) echo "unknown arm $ARM"; exit 1 ;;
esac > $O/train.log 2>&1
echo "TIME train $(( $(date +%s) - t ))" | tee -a $O/timing.txt
grep -a -v "it/s\]" $O/train.log | tail -25
CKPT=$(ls -t $O/runs/$ARM/*/ckpt_last.pt 2>/dev/null | head -1); echo "CKPT $CKPT"
[ -n "$CKPT" ] || { echo "no checkpoint"; exit 1; }
cp $(dirname $CKPT)/prior_check.json $(dirname $CKPT)/mv_check.json $O/ 2>/dev/null; ls $O/runs/$ARM/*/*_check.json 2>/dev/null
[ "$ARM" = prior_smoke ] && { cat $O/prior_check.json 2>/dev/null; [ -s $O/prior_check.json ] && echo SMOKE_OK || echo SMOKE_FAIL; exit 0; }
[ "$ARM" = mv_smoke ] || [ "$ARM" = mv_resume ] && { grep -a "^\[mv" $O/train.log | tail -4; cat $O/mv_check.json 2>/dev/null; [ -s $O/mv_check.json ] && echo SMOKE_OK || echo SMOKE_FAIL; exit 0; }
python $CODE/frame_check.py $CKPT $D/dslr_calibration_undistorted | tail -1 | tee $O/frame.json
python $CODE/splat_vs_collider.py $CKPT $W/fill/collider.ply $O/svc_laser.json $W/fused.ply $D/dslr_scan_eval 2>&1 | tail -4
python $CODE/grut_heldout.py $CKPT $O/heldout $O/heldout_metrics.json 2>&1 | tail -2
unlock
python - $O $ARM $EXP <<'PY'
import json, sys
from pathlib import Path
o, arm, exp = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
h, s, f = (json.loads((o / n).read_text()) for n in ("heldout_metrics.json", "svc_laser.json", "frame.json"))
m = {"run_id": exp, "script": "sim/sunny-scene-recon/chtc/r5.sh (grut_heldout.py, splat_vs_collider.py, frame_check.py)",
     "scene": "delivery_area", "split": "6 held-out views (every 8th) at 2069 px; 38 training views for splat_vs_collider",
     "n_trials": 1, "seeds": [], "arm": arm,
     "lpips_alex": h["lpips_alex"], "psnr": h["psnr"], "ssim": h["ssim"],
     "median_splat_minus_laser_m": round(s["median_splat_minus_laser_m"], 4),
     "splat_within_5cm_laser": round(s["splat_within_5cm_laser"], 4),
     "splat_collider_gt10cm_share": round(s["collider_nearer_10cm"] + s["collider_farther_10cm"] + s["collider_missing"], 4),
     "frame_max_centre_err_m": round(f["max_centre_err_m"], 6)}
for k in ("prior_check", "mv_check"):
    p = o / f"{k}.json"
    if p.exists():
        m[k] = json.loads(p.read_text())
(o / "metrics.json").write_text(json.dumps(m, indent=1)); print(json.dumps(m))
PY
cp $CKPT $O/ckpt_last.pt
cd $S && tar cf r5_$ARM.tar --exclude=runs r5_$ARM && ls -la r5_$ARM.tar
echo R5_DONE
