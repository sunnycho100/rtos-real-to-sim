#!/bin/bash
# card 25: right after card 24 on the GPU. Scoring-only arm (with its gate), then the 35k cap-3M arm (r5.sh arms).
cd ~/recon/run; L=c25.log
cp code.tgz code_c23.tgz; cp code25.tgz.up code.tgz; cp r5.sh r5_pre25.sh; cp r5.sh.up r5.sh
run() { p=$(bash aws_run.sh r5.sh $1 20261208-25-ppisp-isp-or-gaussians | grep -o "pid [0-9]*" | cut -d" " -f2); echo "$(date -u) $1 pid $p" >> $L; while kill -0 $p 2>/dev/null; do sleep 30; done; }
run ppisp_off; grep -E "gate_max_abs_diff|GATE_" run_r5_ppisp_off.log >> $L
grep -q GATE_FAIL run_r5_ppisp_off.log && { echo "C25_GATE_FAIL $(date -u)" >> $L; exit 0; }
[ $(grep -c GATE_OK run_r5_ppisp_off.log) = 2 ] || { echo "C25_GATE_FAIL $(date -u) (no gate line)" >> $L; exit 0; }
run cap3m_35k; echo "C25_DONE $(date -u)" >> $L
