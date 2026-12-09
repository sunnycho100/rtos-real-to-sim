#!/bin/bash
# IPPO training on the shared AWS L40S under ~/LOCK (fleet's frozen ~/fleet/userbase: skrl 2.1.2), for when CHTC has
# no free GPU. Logs the pip freeze sha256 like the CHTC job.
#   bash sim/fleet/marl/aws_train.sh start <run id> <timesteps> <num envs> <seed> [train.py args]
#   bash sim/fleet/marl/aws_train.sh fetch <run id> <local dir>
set -eu
AWS="bash $(dirname "$0")/../../sunny-isaac-sim/isaac_aws.sh ssh"
case $1 in
start)
  ID=$2; TS=$3; NE=$4; S=$5; shift 5
  tar czf - sim/fleet/marl/*.py sim/fleet/marl/ippo_cfg.yaml | $AWS "mkdir -p ~/fleet/marl/$ID && tar xzf - -C ~/fleet/marl/$ID 2>/dev/null"
  $AWS "cd ~/fleet/marl/$ID && (setsid nohup bash -c 'export PYTHONUSERBASE=\$HOME/fleet/userbase PYTHONUNBUFFERED=1; ~/IsaacSim/python.sh -m pip freeze 2>/dev/null | sha256sum | cut -c1-16 > pip_freeze.sha; until mkdir ~/LOCK 2>/dev/null; do sleep 30; done; echo fleet marl $ID > ~/LOCK/owner; timeout 2400 ~/IsaacSim/python.sh sim/fleet/marl/train.py train out/seed_$S --timesteps $TS --num-envs $NE --seed $S --device cuda $* > train.log 2>&1; echo exit \$? > done; rm -rf ~/LOCK' > /dev/null 2>&1 < /dev/null &); echo started" ;;
fetch)
  ID=$2; mkdir -p "$3"; $AWS "cd ~/fleet/marl/$ID && tar czf - out *.sha *.log done" | tar xzf - -C "$3" ;;
esac
