#!/bin/bash
# card 31 on the AWS box, from ~/recon/run: DLAA and the even-width render, one variable each, against card 28's base.
# Starts after card 30's launcher exits. ~/LOCK per step at 20 s polling, released between steps so manip's trials
# interleave. Isaac: ~/IsaacSim, plus one 6.0.1 render (manip's venv, read only) of the adoption candidate. PYTHONNOUSERSITE=1 (P49).
cd ~/recon/run; I=c31; L=$I/c31.log; mkdir -p $I; cp c31_candidates.json $I/candidates.json
HV=r5_ppisp_off/cap3m_ppisp/on/views.json; TV=c28/grut_train/views.json
while pgrep -f "bash c30.sh" > /dev/null; do sleep 30; done
lock() { until mkdir ~/LOCK 2>/dev/null; do sleep 20; done; echo "recon 20261209-31 $1" > ~/LOCK/owner; }
unlock() { rm -f ~/LOCK/owner; rmdir ~/LOCK; }
trap 'grep -qs 20261209-31 ~/LOCK/owner && unlock' EXIT
wait_r5() { p=$(bash aws_run.sh r5.sh "$1" 20261209-31-isaac-dlaa-even-width | grep -o "pid [0-9]*" | cut -d" " -f2); while kill -0 $p 2>/dev/null; do sleep 15; done; }
isaac() {  # PYTHON USDZ VIEWS OUT CANDS NAME [TIMEOUT]
  lock "isaac $6"; env PYTHONNOUSERSITE=1 OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y timeout ${7:-1800} $1 $I/code/isaac_c28.py $2 $3 $4 $5 > $4.log 2>&1
  rc=$?; echo "$(date -u) isaac $6 rc $rc" >> $L; unlock; }  # rc captured first: $(date) resets $? (card 31 critic)
fail() { echo "C31_SMOKE_FAIL $1 $(date -u)" >> $L; exit 1; }
renders() {  # GLOB COUNT: that many PNGs of 2069 x 1378, none black
  env PYTHONNOUSERSITE=1 $HOME/IsaacSim/python.sh - "$1" "$2" >> $L 2>&1 <<'PY'
import sys, glob
import numpy as np
from PIL import Image
f = sorted(glob.glob(sys.argv[1])); ok = len(f) == int(sys.argv[2]) and all(Image.open(x).size == (2069, 1378) and np.asarray(Image.open(x)).mean() > 2 for x in f)
print("renders", sys.argv[1], len(f), "ok" if ok else "BAD"); sys.exit(0 if ok else 1)
PY
}
for f in c29/score_s42_base/heldout.json c29/score_s7_base/heldout.json c29/c29_summary.json c29/cap3m_s2.usdz; do [ -s $f ] || fail "card 29 output missing: $f"; done
cp code.tgz code_pre31.tgz; cp code31.tgz.up code.tgz; cp r5.sh r5_pre31.sh; cp r5.sh.up31 r5.sh
mkdir -p $I/code; tar xzf code31.tgz.up -C $I/code ./isaac_c28.py ./isaac_heldout.py ./shift_map.py ./diagnose.py || fail "code31 tarball contents"
isaac $HOME/IsaacSim/python.sh usdz/cap3m.usdz $TV $I/isaac_train $I/candidates.json train
grep -E "isaac train rc [^0]" $L && fail "Isaac training session exited non-zero"
renders "$I/isaac_train/*_[0-5].png" 24 || fail "training renders"
wait_r5 c31_select; grep -v "^+" run_r5_c31_select.log | grep -E "^(base|dlaa|pad|dlaa_pad) |GATES" >> $L
grep -q "^GATES" run_r5_c31_select.log || fail "no selection"
# no arm passed its gate: nothing on held-out views
if grep -q '"arms": {}' $I/selection.json; then echo "C31_DONE no arm passed its gate $(date -u)" >> $L; exit 0; fi
n=$(python3 -c "import json;print(len(json.load(open('$I/held_candidates.json'))))")
isaac $HOME/IsaacSim/python.sh usdz/cap3m.usdz $HV $I/isaac_held42 $I/held_candidates.json held42
isaac $HOME/IsaacSim/python.sh c29/cap3m_s2.usdz $HV $I/isaac_held7 $I/held_candidates.json held7
grep -E "isaac (held42|held7) rc [^0]" $L && fail "an Isaac held-out session exited non-zero"
renders "$I/isaac_held42/*_[0-5].png" $((6 * n)) && renders "$I/isaac_held7/*_[0-5].png" $((6 * n)) || fail "held-out renders"
python3 -c "import json;s=json.load(open('$I/selection.json'));c=json.load(open('$I/held_candidates.json'));a=s['adoption_candidate'];json.dump({a:c[a]},open('$I/adopt.json','w'))"
isaac $HOME/manip/venv/bin/python usdz/cap3m.usdz $HV $I/v601 $I/adopt.json v601 600  # reported only, not rc-gated
wait_r5 c31_score; grep -v "^+" run_r5_c31_score.log | grep -E "gap|RULE|MISSING|base_vs_card29|DRIFT" >> $L
grep -q "^RULE" run_r5_c31_score.log || fail "score"
echo "C31_DONE $(date -u)" >> $L
