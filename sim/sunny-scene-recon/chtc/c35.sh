#!/bin/bash
# card 35 on the AWS box, from ~/recon/run: PPISP applied by 3DGRUT's own torch code (controller, exposure prior None as
# card 23 was scored) to the sRGB encode of Isaac's output saved by card 34, against 3DGRUT's radiance at float (G, card 23
# as recorded) and through the same 8-bit path (g8), with Isaac's product unprocessed as the no-PPISP control (raw).
# No Isaac session. One r5.sh step (arm c35) under ~/LOCK, which gives up on the lock at 23:00 UTC (box stop 23:30; then
# the lead's fallback is a CHTC job). Upload beside it: r5.sh.up35 and grut_heldout.py.up35.
cd ~/recon/run; I=c35; L=$I/c35.log; mkdir -p $I
ON=r5_ppisp_off/cap3m_ppisp/on; C31=c31/score_s42_dlaa_pad/heldout.json
fail() { echo "C35_FAIL $1 $(date -u)" >> $L; restore; exit 1; }
restore() { [ -s r5_pre35.sh ] && cp r5_pre35.sh r5.sh; }
PY() { env PYTHONNOUSERSITE=1 $HOME/IsaacSim/python.sh - "$@" >> $L 2>&1; }  # numpy and PIL on the CPU, nothing installed (P49)
echo "C35_START $(date -u)" >> $L
for f in $ON/heldout.json $C31 r5_cap3m_ppisp/ckpt_last.pt r5.sh.up35 grut_heldout.py.up35; do [ -s $f ] || fail "input missing: $f"; done
for i in 0 1 2 3 4 5; do [ -s c34/isaac/authored_$i.png ] || fail "input missing: c34/isaac/authored_$i.png"; done
rm -rf $I/score_* $I/g8 $I/i8 $I/step.txt $I/c35_summary.json  # nothing stale from an aborted attempt
cp r5.sh r5_pre35.sh; cp r5.sh.up35 r5.sh.tmp && mv r5.sh.tmp r5.sh
mkdir -p code35 && tar xzf code.tgz -C code35 && cp grut_heldout.py.up35 code35/grut_heldout.py && tar czf code.tgz.tmp -C code35 . \
  && cp code.tgz code_pre35.tgz && mv code.tgz.tmp code.tgz || fail "code.tgz update"
p=$(bash aws_run.sh r5.sh c35 20261209-35-isaac-linear-ppisp | grep -o "pid [0-9]*" | cut -d" " -f2)
[ -n "$p" ] || fail "aws_run.sh gave no pid"
while kill -0 $p 2>/dev/null; do sleep 15; done  # P67: wait on the pid
cp code_pre35.tgz code.tgz; restore
st=$(cat $I/step.txt 2>/dev/null); grep -E "^(SMOKE|view )" run_r5_c35.log >> $L
[ "$st" = C35_NO_LOCK ] && { echo "C35_STOPPED no lock by 23:00 UTC $(date -u)" >> $L; exit 0; }
[ "$st" = C35_SCORED ] || fail "step ended with '${st:-nothing}' (see run_r5_c35.log)"
# the rule (card.json decision_rule) and the attribution, written to c35_summary.json
PY $I $C31 <<'PY' || fail "summary (see the log)"
import json, sys
import numpy as np
from PIL import Image
I, C31 = sys.argv[1:]
H = lambda p: json.load(open(p))
im = lambda p: np.asarray(Image.open(p).convert("RGB"), np.float64)
psnr = lambda a, b: float(10 * np.log10(255**2 / np.mean((a - b) ** 2)))
s = {a: H(f"{I}/score_{a}/heldout.json") for a in ("G", "g8", "i8", "raw")}
c31 = H(C31)["views"]
for a in s:
    if [v["view"] for v in s[a]["views"]] != [v["view"] for v in c31]:
        raise SystemExit(f"view order of {a} differs from card 31")
i8 = s["i8"]["views"]
drop = [round(c["psnr"] - v["psnr"], 3) for v, c in zip(i8, c31)]
G = [im(f"{I}/score_G/render_{i}.png") for i in range(6)]
to_G = {a: [round(psnr(im(f"{I}/score_{a}/render_{i}.png"), G[i]), 2) for i in range(6)] for a in ("g8", "i8", "raw")}
toward = [round(x - y, 2) for x, y in zip(to_G["i8"], to_G["raw"])]
lp = {a: round(s[a]["mean"]["lpips"], 4) for a in s}
out = {"lpips": lp, "psnr": {a: round(s[a]["mean"]["psnr"], 3) for a in s},
       "i8_minus_card31_lpips": round(lp["i8"] - 0.2055, 4), "i8_minus_raw_lpips": round(lp["i8"] - lp["raw"], 4),
       "i8_minus_g8_lpips": round(lp["i8"] - lp["g8"], 4), "g8_minus_g_lpips": round(lp["g8"] - lp["G"], 4),
       "i8_minus_grut_ppisp_0.1648": round(lp["i8"] - 0.1648, 4),
       "psnr_drop_vs_card31_db": drop, "max_psnr_drop_vs_card31_db": max(drop),
       "psnr_to_G_render_db": to_G, "i8_minus_raw_psnr_to_G_db": toward, "views_toward_G": sum(t > 0 for t in toward),
       "controller": {a: [v.get("ctrl") for v in s[a]["views"]] for a in ("G", "g8", "i8")},
       "input_mean_alpha_le_0.5": {a: [v.get("input_mean_alpha_le_0.5") for v in s[a]["views"]] for a in ("G", "g8", "i8")}}
out["counts"] = bool(lp["i8"] <= 0.2055 - 0.006 and max(drop) <= 1.0 and out["views_toward_G"] >= 5)
out["ppisp_credited"] = bool(out["counts"] and lp["i8"] <= lp["raw"] - 0.006)
json.dump(out, open(f"{I}/c35_summary.json", "w"), indent=1)
print("RULE", json.dumps({k: v for k, v in out.items() if k not in ("controller", "input_mean_alpha_le_0.5")}))
PY
echo "C35_DONE $(date -u)" >> $L
