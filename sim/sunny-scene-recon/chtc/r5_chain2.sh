#!/bin/bash
# On the AWS box, from ~/recon/run: after card 13's chain (r5_chain.sh) and every r5.sh container are done, run card
# 17's mv_smoke arm, and the full cap3m_mv arm only if the smoke wrote SMOKE_OK. Polls once a minute; never touches the
# box's shutdown timer. Usage: nohup bash r5_chain2.sh > r5_chain2.log 2>&1 &
set -u
cd ~/recon/run
EXP=20261208-17-r5-cap3m-mv
busy() { pgrep -f "bash r5_chain.sh" > /dev/null || docker ps --no-trunc --format '{{.Command}}' | grep -q 'r5.sh'; }
while busy; do sleep 60; done
RTOS_COMMIT=${RTOS_COMMIT:-} bash aws_run.sh r5.sh mv_smoke $EXP
sleep 30
while docker ps --no-trunc --format '{{.Command}}' | grep -q 'r5.sh mv_smoke'; do sleep 60; done
grep -E 'SMOKE_(OK|FAIL)' run_r5_mv_smoke.log
