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
