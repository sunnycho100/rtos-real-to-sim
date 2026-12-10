#!/bin/bash
# card 30 on the AWS box, from ~/recon/run: PPISP's auto-exposure on the Isaac camera with card 27's faults fixed. Waits for
# card 29's launcher to finish (both swap code.tgz and r5.sh), then ~/LOCK per step at 20 s. Isaac: ~/IsaacSim,
# PYTHONNOUSERSITE=1, nothing installed (P49).
cd ~/recon/run; until [ -s c29/c29.log ] && ! pgrep -f "bash c29.sh" > /dev/null; do sleep 30; done  # card 29 started and exited
I=c30; L=$I/c30.log; mkdir -p $I; HV=r5_ppisp_off/cap3m_ppisp/on/views.json
PY="env PYTHONNOUSERSITE=1 $HOME/IsaacSim/python.sh"
lock() { until mkdir ~/LOCK 2>/dev/null; do sleep 20; done; echo "recon 20261209-30 $1" > ~/LOCK/owner; }
unlock() { rm -f ~/LOCK/owner; rmdir ~/LOCK; }
trap 'grep -qs 20261209-30 ~/LOCK/owner && unlock' EXIT
wait_r5() { p=$(bash aws_run.sh r5.sh "$1" 20261209-30-isaac-ppisp-fixed | grep -o "pid [0-9]*" | cut -d" " -f2); while kill -0 $p 2>/dev/null; do sleep 15; done; }
isaac() { lock "isaac $3"; timeout 1800 $PY $I/code/isaac_c30.py c27/ppisp_spg.usdz $1 $2 > $2.log 2>&1; echo "$(date -u) isaac $3 rc $?" >> $L; unlock; }
fail() { echo "C30_SMOKE_FAIL $1 $(date -u)" >> $L; exit 1; }
cp code.tgz code_c29.tgz; cp code30.tgz.up code.tgz; cp r5.sh r5_pre30.sh; cp r5.sh.up30 r5.sh
mkdir -p $I/code; tar xzf code30.tgz.up -C $I/code ./isaac_c30.py ./isaac_heldout.py
wait_r5 c30_train_rad; ls $I/grut_train_rad/rad_5.npy $I/grut_train_pp/render_5.png > /dev/null 2>&1 || fail "3DGRUT training renders"
isaac $I/grut_train_rad/views.json $I/isaac_train train
grep -q "isaac train rc 0" $L || fail "Isaac training session exit code"
wait_r5 c30_gate; cat $I/calib.log >> $L 2>/dev/null
tail -1 $I/gate.txt >> $L; grep -q "^SMOKE_OK" $I/gate.txt || fail "$(tail -1 $I/gate.txt)"
grep -qE "A_OK|B_OK" $I/gate.txt || { echo "C30_DONE no arm passed the smoke gate $(date -u)" >> $L; exit 0; }
isaac $HV $I/isaac_held held
grep -q "isaac held rc 0" $L || fail "Isaac held-out session exit code"
grep -q A_OK $I/gate.txt && { ls $I/isaac_held/spg_{0..5}.png > /dev/null 2>&1 || fail "held-out spg renders"; }
grep -q B_OK $I/gate.txt && { ls $I/isaac_held/hdr_{0..5}.npy > /dev/null 2>&1 || fail "held-out HdrColor"; }
wait_r5 c30_score; grep -v "^+" run_r5_c30_score.log | tail -4 >> $L
grep -q "^RESULT" run_r5_c30_score.log && echo "C30_DONE $(date -u)" >> $L || echo "C30_SCORE_FAIL $(date -u)" >> $L
