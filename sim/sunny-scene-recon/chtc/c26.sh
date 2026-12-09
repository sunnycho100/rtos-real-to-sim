#!/bin/bash
# card 26: next GPU slot on ~/LOCK (r5.sh polls; launch now). Scoring only, gated.
cd ~/recon/run; L=c26.log
cp code.tgz code_c25.tgz; cp code26.tgz.up code.tgz; cp r5.sh r5_pre26.sh; cp r5.sh.up r5.sh
p=$(bash aws_run.sh r5.sh ppisp_static 20261209-26-ppisp-static-postprocess | grep -o "pid [0-9]*" | cut -d" " -f2)
echo "$(date -u) ppisp_static pid $p" >> $L; while kill -0 $p 2>/dev/null; do sleep 30; done
grep -E "gate_max_abs_diff|GATE_|PASS|FAIL|gain,gamma" run_r5_ppisp_static.log | grep -v "^+" >> $L
grep -q GATE_FAIL run_r5_ppisp_static.log && echo "C26_GATE_FAIL $(date -u)" >> $L || echo "C26_DONE $(date -u)" >> $L
