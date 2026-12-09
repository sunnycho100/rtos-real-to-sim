#!/bin/bash
# card 27 on the AWS box, from ~/recon/run: bash c27.sh smoke | arms. ~/LOCK is taken per step at 20 s polling and
# released between steps, so other divisions' runs interleave. Isaac Sim is the shared ~/IsaacSim, nothing installed
# (P49: PYTHONNOUSERSITE=1); its build goes into every isaac_c27.json.
cd ~/recon/run; I=c27; VIEWS=r5_ppisp_off/cap3m_ppisp/on/views.json; L=$I/c27.log; mkdir -p $I
PY="env PYTHONNOUSERSITE=1 $HOME/IsaacSim/python.sh"
lock() { until mkdir ~/LOCK 2>/dev/null; do sleep 20; done; echo "recon 20261209-27 $1" > ~/LOCK/owner; }
unlock() { rm -f ~/LOCK/owner; rmdir ~/LOCK; }
trap 'grep -qs 20261209-27 ~/LOCK/owner && unlock' EXIT
isaac() { lock "isaac $3"; timeout 1800 $PY code/isaac_c27.py "$1" $VIEWS "$2" $4 > "$2.log" 2>&1; echo "$(date -u) isaac $3 rc $?" >> $L; unlock; }
wait_r5() { p=$(bash aws_run.sh r5.sh "$1" 20261209-27-isaac-camera-exposure | grep -o "pid [0-9]*" | cut -d" " -f2); while kill -0 $p 2>/dev/null; do sleep 15; done; }
if [ "$1" = smoke ]; then
  cp code.tgz code_c26.tgz; cp code27.tgz.up code.tgz; cp r5.sh r5_pre27.sh; cp r5.sh.up r5.sh
  wait_r5 c27_export; grep "export rc" run_r5_c27_export.log >> $L
  isaac $I/ppisp_spg.usdz $I/smoke_p smoke_p 0
  isaac usdz/cap3m.usdz $I/smoke_r smoke_r 0
  $PY - $I > $I/gate.txt 2>&1 <<'PYG'
import json, os, sys
import numpy as np
from PIL import Image
I = sys.argv[1]
im = lambda d, n: np.asarray(Image.open(f"{I}/{d}/{n}"), np.float32)[..., :3] / 255 if os.path.exists(f"{I}/{d}/{n}") else None
fail, a_ok = [], True
r = im("smoke_r", "ldr_0.png")
if r is None or r.mean() < 0.01: fail.append("cap3m.usdz LdrColor missing or black")
p, ae, spg = im("smoke_p", "ldr_0.png"), im("smoke_p", "ae_0.png"), im("smoke_p", "spg_0.png")
h = np.load(f"{I}/smoke_p/hdr_0.npy").astype(np.float32) if os.path.exists(f"{I}/smoke_p/hdr_0.npy") else None
if p is None or h is None or not np.isfinite(h).all() or h.mean() <= 0: fail.append("PPISP export LdrColor or HdrColor missing, black or not finite")
if p is not None and (ae is None or np.abs(ae - p).mean() < 0.5 / 255): fail.append("RTX auto-exposure missing or without effect")
if spg is None or p is None or h is None or np.abs(spg - p).mean() < 0.5 / 255 or np.abs(spg - h.clip(0, 1)).mean() < 0.01: a_ok = False
info = json.load(open(f"{I}/smoke_p/isaac_c27.json")) if os.path.exists(f"{I}/smoke_p/isaac_c27.json") else {}
print("isaac_sim", info.get("isaac_sim"), "spg_rps", info.get("spg_render_products"), "errors", [v["errors"] for v in info.get("views", [])])
print("means", {k: None if x is None else round(float(x.mean()), 4) for k, x in (("r", r), ("p", p), ("ae", ae), ("spg", spg), ("hdr", h))})
print("SMOKE_FAIL " + "; ".join(fail) if fail else "SMOKE_OK", "ARM_A_OK" if a_ok else "ARM_A_DROPPED")
PYG
  tail -1 $I/gate.txt >> $L; echo "C27_SMOKE_END $(date -u)" >> $L
fi
if [ "$1" = arms ]; then
  grep -q "^SMOKE_OK" $I/gate.txt || { echo "no SMOKE_OK in gate.txt, stop (P60)" >> $L; exit 1; }
  isaac $I/ppisp_spg.usdz $I/isaac_p arm_ppisp
  isaac usdz/cap3m.usdz $I/isaac_r arm_R
  grep -q ARM_A_DROPPED $I/gate.txt && rm -f $I/isaac_p/spg_*.png
  wait_r5 c27_score; grep -v "^+" run_r5_c27_score.log | tail -8 >> $L; echo "C27_DONE $(date -u)" >> $L
fi
