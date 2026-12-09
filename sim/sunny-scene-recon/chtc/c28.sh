#!/bin/bash
# card 28 on the AWS box, from ~/recon/run: choose Isaac render settings for cap3m.usdz on 6 training views (Isaac render
# against 3DGRUT's render, min mean LPIPS), then score only the chosen setting on the 6 held-out views. ~/LOCK per step at
# 20 s polling; Isaac is the shared ~/IsaacSim with PYTHONNOUSERSITE=1, nothing installed (P49).
cd ~/recon/run; I=c28; L=$I/c28.log; mkdir -p $I; cp c28_candidates.json $I/candidates.json
PY="env PYTHONNOUSERSITE=1 $HOME/IsaacSim/python.sh"
lock() { until mkdir ~/LOCK 2>/dev/null; do sleep 20; done; echo "recon 20261209-28 $1" > ~/LOCK/owner; }
unlock() { rm -f ~/LOCK/owner; rmdir ~/LOCK; }
trap 'grep -qs 20261209-28 ~/LOCK/owner && unlock' EXIT
wait_r5() { p=$(bash aws_run.sh r5.sh "$1" 20261209-28-isaac-tonemap | grep -o "pid [0-9]*" | cut -d" " -f2); while kill -0 $p 2>/dev/null; do sleep 15; done; }
cp code.tgz code_c27.tgz; cp code28.tgz.up code.tgz; cp r5.sh r5_pre28.sh; cp r5.sh.up r5.sh
wait_r5 c28_train; echo "$(date -u) grut_train $(ls $I/grut_train/render_*.png 2>/dev/null | wc -l) renders" >> $L
lock isaac_train; timeout 1800 $PY code/isaac_c28.py usdz/cap3m.usdz $I/grut_train/views.json $I/isaac_train $I/candidates.json > $I/isaac_train.log 2>&1; echo "$(date -u) isaac_train rc $?" >> $L; unlock
n=$(ls $I/isaac_train/*_[0-5].png 2>/dev/null | wc -l)
[ "$n" = 36 ] || { echo "C28_SMOKE_FAIL $n of 36 training renders $(date -u)" >> $L; exit 1; }
wait_r5 c28_select; grep -v "^+" run_r5_c28_select.log | tail -7 >> $L
grep -q CHOSEN run_r5_c28_select.log || { echo "C28_SMOKE_FAIL no selection" >> $L; exit 1; }
lock isaac_held; timeout 1800 $PY code/isaac_c28.py usdz/cap3m.usdz r5_ppisp_off/cap3m_ppisp/on/views.json $I/isaac_held $I/chosen.json > $I/isaac_held.log 2>&1; echo "$(date -u) isaac_held rc $?" >> $L; unlock
wait_r5 c28_score; grep "^mean" run_r5_c28_score.log >> $L; echo "C28_DONE $(date -u)" >> $L
