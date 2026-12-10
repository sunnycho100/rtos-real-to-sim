#!/bin/bash
# card 34 on the AWS box, from ~/recon/run: Isaac renders card 27's exported PPISP validation product as exported, with
# a positive control (PPISPAuto's CRF gammas doubled on view 0) and a plain control (same Gaussians, own camera, no graph).
# Starts when the lead's hold_fleet4.sh touches ~/recon/run/c34.go (after manip's card; fleet 35 and R&D held until this
# exits); refuses to start, or to render, after 21:30 UTC (box stop 22:00). ~/LOCK per step at 20 s polling.
# Isaac 6.1 at ~/IsaacSim, PYTHONNOUSERSITE=1 (P49). Uploads beside it: isaac_c34.py, isaac_heldout.py, r5.sh.up34.
cd ~/recon/run; I=c34; L=$I/c34.log; mkdir -p $I/code
HV=r5_ppisp_off/cap3m_ppisp/on; OFF=r5_ppisp_off/cap3m_ppisp/off; C31=c31/score_s42_dlaa_pad/heldout.json
late() { [ $(date -u +%H%M) -gt 2130 ]; }
lock() { until mkdir ~/LOCK 2>/dev/null; do sleep 20; done; echo "recon 20261209-34 $1" > ~/LOCK/owner; }
unlock() { rm -f ~/LOCK/owner; rmdir ~/LOCK; }
trap 'grep -qs "20261209-34 isaac" ~/LOCK/owner && unlock' EXIT  # not r5.sh's "...-34-isaac-ppisp-spg-native score"
fail() { echo "C34_SMOKE_FAIL $1 $(date -u)" >> $L; exit 1; }
PY() { env PYTHONNOUSERSITE=1 $HOME/IsaacSim/python.sh - "$@" >> $L 2>&1; }
echo "C34_WAITING $(date -u)" >> $L
until [ -f c34.go ]; do sleep 30; done
late && { echo "C34_STOPPED too late for the 22:00 stop $(date -u)" >> $L; exit 0; }
for f in c27/ppisp_spg.usdz $HV/views.json $OFF/views.json $C31 r5_cap3m_ppisp/ckpt_last.pt isaac_c34.py isaac_heldout.py r5.sh.up34; do
  [ -s $f ] || fail "input missing: $f"; done
for i in 0 1 2 3 4 5; do [ -s $HV/render_$i.png ] && [ -s $OFF/render_$i.png ] || fail "3DGRUT reference render $i missing"; done
m=$(unzip -l c27/ppisp_spg.usdz | awk 'NF==4{print $4}')
for f in ppisp_usd_spg_auto.usda ppisp_usd_spg_auto.cu ppisp_usd_spg_auto.cu.lua ppisp_controller_0.cu ppisp_controller_0.cu.lua; do
  grep -qx "$f" <<< "$m" || fail "USDZ member missing: $f"; done
rm -rf $I/isaac $I/score_* $I/selected.txt $I/selection.json $I/c34_summary.json  # nothing stale from an aborted attempt
cp isaac_c34.py isaac_heldout.py $I/code/; cp r5.sh r5_pre34.sh; cp r5.sh.up34 r5.sh.tmp && mv r5.sh.tmp r5.sh
lock isaac
late && { unlock; echo "C34_STOPPED lock came after 21:30 $(date -u)" >> $L; exit 0; }
echo "C34_START $(date -u)" >> $L
env PYTHONNOUSERSITE=1 OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y timeout 1500 $HOME/IsaacSim/python.sh $I/code/isaac_c34.py \
  c27/ppisp_spg.usdz $HV/views.json $I/isaac > $I/isaac.log 2>&1
rc=$?; echo "$(date -u) isaac rc $rc" >> $L; unlock
grep -iE "spg|nvrtc|ppisp|shader" $I/isaac.log | grep -v "^\[isaac_c34\]" | head -60 > $I/kit_spg_lines.txt
[ -s $I/isaac/isaac_c34.json ] || fail "isaac rc $rc, no isaac_c34.json"
grep -q Traceback $I/isaac.log && echo "isaac.log has a Traceback (per-view errors are in isaac_c34.json)" >> $L
# smoke on all 6 views; the tone candidate by mean PSNR against 3DGRUT's own PPISP renders (never the photos)
PY $I $HV $OFF <<'PY' || fail "smoke (see the SMOKE line)"
import json, sys
import numpy as np
from PIL import Image
I, ON, OFF = sys.argv[1:]
info = json.load(open(f"{I}/isaac/isaac_c34.json")); V = info["views"]
im = lambda p: np.asarray(Image.open(p), np.float64)[..., :3]
psnr = lambda a, b: float(10 * np.log10(255 ** 2 / np.mean((a - b) ** 2)))
bad = []
if len(V) != 6: bad.append(f"{len(V)} views")
if not (info["camera"] == info["camera_after_bind"] == info["camera_at_end"]): bad.append("product camera changed")
if not (info["product"] == info["viewport_render_product"] == info["viewport_render_product_at_end"]): bad.append("viewport not bound to the product")
tps = info["time_codes_per_second"]
for v in V:
    i = v["index"]
    if v["pose_dt_m"] > 0.001 or v["pose_dr_deg"] > 0.01: bad.append(f"view {i} pose {v['pose_dt_m']:.4f} m {v['pose_dr_deg']:.4f} deg")
    if max(abs(v[k]) for k in ("fx_err_px", "fy_err_px", "cx_err_px", "cy_err_px")) > 0.5: bad.append(f"view {i} intrinsics")
    ts = [v["timeline_before"]] + [v[k] for k in v if k.endswith("_timeline_after")]
    if any(abs(t - i / tps) > 1e-6 for t in ts): bad.append(f"view {i} timeline {ts}")
    if "plain" in v["errors"]: bad.append(f"view {i} plain control failed")
pc = V[0].get("posctl_mean_abs_diff")
print("posctl_mean_abs_diff", pc, "authored tone op read back", V[0].get("authored_settings_read_back"))
if pc is None or pc < 2.0: bad.append(f"positive control {pc}: the graph does not reach the image")
ok, rep = {}, {}
for c in ("authored", "card31"):
    if any(c in v["errors"] for v in V): rep[c] = "errors"; continue
    x = [im(f"{I}/isaac/{c}_{i}.png") for i in range(6)]
    if any(not np.isfinite(a).all() or a.mean() <= 2 for a in x): rep[c] = "black"; continue
    vs_plain = float(np.mean([np.abs(a - im(f"{I}/isaac/plain_{i}.png")).mean() for i, a in enumerate(x)]))
    on0, off0 = psnr(x[0], im(f"{ON}/render_0.png")), psnr(x[0], im(f"{OFF}/render_0.png"))
    rep[c] = {"mean_abs_diff_vs_plain": round(vs_plain, 3), "view0_psnr_vs_grut_ppisp": round(on0, 2), "view0_psnr_vs_grut_isp_off": round(off0, 2)}
    if vs_plain >= 0.5 and on0 >= 25 and on0 > off0:
        ok[c] = float(np.mean([psnr(a, im(f"{ON}/render_{i}.png")) for i, a in enumerate(x)]))
if not ok and not bad: bad.append("graph reaches the image but no candidate matches 3DGRUT's PPISP render (input scale, cards 28 and 30)")
print("SMOKE", "OK" if not bad else "FAIL " + "; ".join(bad), json.dumps(rep), json.dumps(ok))
if bad: sys.exit(1)
sel = max(ok, key=ok.get); open(f"{I}/selected.txt", "w").write(sel)
json.dump({"selected": sel, "mean_psnr_vs_grut_ppisp": ok, "candidates": rep, "posctl_mean_abs_diff": pc}, open(f"{I}/selection.json", "w"), indent=1)
PY
p=$(bash aws_run.sh r5.sh c34_score 20261209-34-isaac-ppisp-spg-native | grep -o "pid [0-9]*" | cut -d" " -f2); while kill -0 $p 2>/dev/null; do sleep 15; done
c=$(cat $I/selected.txt); [ -s $I/score_$c/heldout.json ] && [ -s $I/score_plain/heldout.json ] || fail "score"
PY $I/score_$c/heldout.json $I/score_plain/heldout.json $C31 $I $c $HV $OFF <<'PY'
import json, sys
import numpy as np
from PIL import Image
a, pl, b = (json.load(open(p))["views"] for p in sys.argv[1:4])
I, c, ON, OFF = sys.argv[4:]
assert [x["view"] for x in a] == [x["view"] for x in b] == [x["view"] for x in pl] and len(a) == 6, "view order"
im = lambda p: np.asarray(Image.open(p), np.float64)[..., :3]
psnr = lambda x, y: float(10 * np.log10(255 ** 2 / np.mean((x - y) ** 2)))
closer = [psnr(im(f"{I}/isaac/{c}_{i}.png"), im(f"{ON}/render_{i}.png")) - psnr(im(f"{I}/isaac/{c}_{i}.png"), im(f"{OFF}/render_{i}.png")) for i in range(6)]
la, lp, lb = (sum(x["lpips"] for x in v) / 6 for v in (a, pl, b))
drop = max(y["psnr"] - x["psnr"] for x, y in zip(a, b))
counts = la <= lb - 0.006 and drop <= 1.0
graph = la <= lp - 0.006 and sum(x > 0 for x in closer) >= 5
s = {"selected": c, "lpips": round(la, 4), "psnr": round(sum(x["psnr"] for x in a) / 6, 3),
     "plain_lpips": round(lp, 4), "plain_psnr": round(sum(x["psnr"] for x in pl) / 6, 3), "minus_plain": round(la - lp, 4),
     "card31_s42_lpips": round(lb, 4), "minus_card31": round(la - lb, 4), "plain_minus_card31": round(lp - lb, 4),
     "max_psnr_drop_vs_card31_db": round(drop, 3), "gap_to_grut_ppisp_0.1648": round(la - 0.1648, 4),
     "psnr_on_minus_off_db": [round(x, 2) for x in closer], "views_closer_to_isp_on": sum(x > 0 for x in closer),
     "counts": counts, "graph_credited": graph}
json.dump(s, open(f"{I}/c34_summary.json", "w"), indent=1); print("RULE", json.dumps(s))
PY
echo "C34_DONE $(date -u)" >> $L
