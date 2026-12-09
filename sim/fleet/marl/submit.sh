#!/bin/bash
# From the fleet worktree: ship a frozen copy of the marl code to ~/rtos-fleet/marl on CHTC and submit the training job.
#   bash sim/fleet/marl/submit.sh <card id> [TS] [NE] [SEEDS] [EXTRA train.py args]
set -eu
ID=$1; TS=${2:-100000}; NE=${3:-2048}; SEEDS=${4:-42 43 44}; EXTRA=${5:-}
tar czf /tmp/marl_code_$ID.tgz sim/fleet/marl/delivery_env.py sim/fleet/marl/reach_env.py sim/fleet/marl/train.py sim/fleet/marl/ippo_cfg.yaml
ssh chtc 'mkdir -p ~/rtos-fleet/marl/out'
scp -q /tmp/marl_code_$ID.tgz sim/fleet/marl/train_job.sh sim/fleet/marl/train.sub sim/fleet/ippo/gpumem.py chtc:rtos-fleet/marl/
ssh chtc "cd ~/rtos-fleet/marl && chmod +x train_job.sh && condor_submit train.sub ID=$ID TS=$TS NE=$NE TO=2400 SEEDS='$SEEDS' EXTRA='$EXTRA'"
