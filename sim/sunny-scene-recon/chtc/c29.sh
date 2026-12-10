#!/bin/bash
# card 29 on the AWS box, from ~/recon/run: what is left of the Isaac-to-3DGRUT gap (noise, AA, gain). ~/LOCK per step at
# 20 s polling, released between steps so manip's trials interleave. Isaac: ~/IsaacSim, plus one render with manip's 6.0.1
# venv (read only). PYTHONNOUSERSITE=1, nothing installed (P49).
cd ~/recon/run; I=c29; L=$I/c29.log; mkdir -p $I; cp c29_candidates.json $I/candidates.json
HV=r5_ppisp_off/cap3m_ppisp/on/views.json; TV=c28/grut_train/views.json
lock() { until mkdir ~/LOCK 2>/dev/null; do sleep 20; done; echo "recon 20261209-29 $1" > ~/LOCK/owner; }
unlock() { rm -f ~/LOCK/owner; rmdir ~/LOCK; }
trap 'grep -qs 20261209-29 ~/LOCK/owner && unlock' EXIT
wait_r5() { p=$(bash aws_run.sh r5.sh "$1" 20261209-29-isaac-gap-causes | grep -o "pid [0-9]*" | cut -d" " -f2); while kill -0 $p 2>/dev/null; do sleep 15; done; }
isaac() {  # PYTHON USDZ VIEWS OUT CANDS NAME
  lock "isaac $6"; env PYTHONNOUSERSITE=1 OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y timeout 1800 $1 $I/code/isaac_c28.py $2 $3 $4 $5 > $4.log 2>&1
  echo "$(date -u) isaac $6 rc $?" >> $L; unlock; }
fail() { echo "C29_SMOKE_FAIL $1 $(date -u)" >> $L; exit 1; }
renders() {  # GLOB COUNT: that many PNGs, none black
  env PYTHONNOUSERSITE=1 $HOME/IsaacSim/python.sh - "$1" "$2" >> $L 2>&1 <<'PY'
import sys, glob
import numpy as np
from PIL import Image
f = sorted(glob.glob(sys.argv[1])); ok = len(f) == int(sys.argv[2]) and all(np.asarray(Image.open(x)).mean() > 2 for x in f)
print("renders", sys.argv[1], len(f), "ok" if ok else "BAD"); sys.exit(0 if ok else 1)
PY
}
cp code.tgz code_c28.tgz; cp code29.tgz.up code.tgz; cp r5.sh r5_pre29.sh; cp r5.sh.up r5.sh
mkdir -p $I/code; tar xzf code29.tgz.up -C $I/code ./isaac_c28.py ./isaac_heldout.py
wait_r5 c29_export; grep "export rc" run_r5_c29_export.log >> $L; [ -s $I/cap3m_s2.usdz ] || fail "seed-7 export"
isaac $HOME/IsaacSim/python.sh usdz/cap3m.usdz $TV $I/isaac_train $I/candidates.json train
renders "$I/isaac_train/*_[0-5].png" 18 || fail "training renders"
wait_r5 c29_select; grep -v "^+" run_r5_c29_select.log | grep -E "lpips_vs_grut|chosen|SELECTED" >> $L
grep -q SELECTED run_r5_c29_select.log || fail "no selection"
isaac $HOME/IsaacSim/python.sh usdz/cap3m.usdz $HV $I/isaac_held42 $I/held_candidates.json held42
isaac $HOME/IsaacSim/python.sh $I/cap3m_s2.usdz $HV $I/isaac_held7 $I/held_candidates.json held7
renders "$I/isaac_held42/base_[0-5].png" 6 && renders "$I/isaac_held7/base_[0-5].png" 6 || fail "held-out base renders"
grep -E "isaac (train|held42|held7) rc [^0]" $L && fail "an Isaac session exited non-zero"
python3 -c "import json;s=json.load(open('$I/selection.json'));c=json.load(open('$I/held_candidates.json'));json.dump({s['chosen']:c[s['chosen']]},open('$I/chosen.json','w'))"
isaac $HOME/manip/venv/bin/python usdz/cap3m.usdz $HV $I/v601 $I/chosen.json v601
wait_r5 c29_score; grep -v "^+" run_r5_c29_score.log | tail -4 >> $L
grep -q "^RULE" run_r5_c29_score.log && echo "C29_DONE $(date -u)" >> $L || echo "C29_SCORE_FAIL $(date -u)" >> $L
