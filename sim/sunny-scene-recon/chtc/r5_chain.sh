#!/bin/bash
# On the AWS box, from ~/recon/run: after the running r5.sh container exits, run card 13's smoke arm, and the full
# cap3m_prior arm only if the smoke wrote SMOKE_OK. Polls once a minute; never touches the box's shutdown timer.
# Usage: nohup bash r5_chain.sh > r5_chain.log 2>&1 &
set -u
cd ~/recon/run
EXP=20261208-13-r5-cap3m-prior
while docker ps --no-trunc --format '{{.Command}}' | grep -q 'r5.sh'; do sleep 60; done
RTOS_COMMIT=${RTOS_COMMIT:-} bash aws_run.sh r5.sh prior_smoke $EXP
sleep 30
while docker ps --no-trunc --format '{{.Command}}' | grep -q 'r5.sh prior_smoke'; do sleep 60; done
if grep -q SMOKE_OK run_r5_prior_smoke.log; then
  RTOS_COMMIT=${RTOS_COMMIT:-} bash aws_run.sh r5.sh cap3m_prior $EXP
else
  echo "smoke failed: see run_r5_prior_smoke.log"
fi
