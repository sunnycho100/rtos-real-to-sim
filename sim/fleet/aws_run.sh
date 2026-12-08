#!/bin/bash
# Fleet trials on the shared AWS Isaac Sim instance (RTOS launches it; one GPU job at a time under ~/LOCK, which the
# remote loop takes before each seed and releases after it, so manip and rnd jobs interleave). Each seed runs with
# PYTHONNOUSERSITE=1 (a shared ~/.local must not shadow Isaac Sim's packages) and logs its pip freeze sha256.
#   bash sim/fleet/aws_run.sh start <card id> <scenario name> <seeds a-b> [run_fleet args...]   ship code, run seeds in the background
#   bash sim/fleet/aws_run.sh status <card id>                                                  last log lines; prints FLEET_DONE when finished
#   bash sim/fleet/aws_run.sh fetch <card id> <scenario name>                                   pull into the card and $RTOS_ARTIFACTS, score
set -eu
AWS="bash $(dirname "$0")/../sunny-isaac-sim/isaac_aws.sh ssh"
CMD=$1; ID=$2
case $CMD in
start)
  SCEN=$3; SEEDS=$4; shift 4; C=$(git rev-parse --short HEAD)
  tar czf - sim/fleet/*.py sim/fleet/scenarios sim/sunny-isaac-sim/demos/fleet.py sim/manip/load_twin.py | \
    $AWS "mkdir -p ~/fleet/$ID && tar xzf - -C ~/fleet/$ID"
  $AWS "cd ~/fleet/$ID && cat > run.sh <<X
export PYTHONNOUSERSITE=1 OMNI_KIT_ACCEPT_EULA=YES PYTHONUNBUFFERED=1 FLEET_ARTIFACTS_OUT=\$HOME/fleet/$ID/art FLEET_COMMIT=$C
for s in \\\$(seq ${SEEDS%-*} ${SEEDS#*-}); do
  until mkdir ~/LOCK 2>/dev/null; do sleep 30; done; echo fleet $ID seed \\\$s > ~/LOCK/owner
  export FLEET_ENV_SHA=\\\$(~/IsaacSim/python.sh -m pip freeze 2>/dev/null | sha256sum | cut -c1-64)
  echo seed \\\$s \\\$(date -u +%T) UTC env \\\$FLEET_ENV_SHA
  timeout 1200 ~/IsaacSim/python.sh sim/fleet/run_fleet.py experiments/fleet/$ID --scenario sim/fleet/scenarios/$SCEN.json \
    --backend isaac --seeds \\\$s $* > seed_\\\$s.log 2>&1; echo exit \\\$?
  rm -rf ~/LOCK; sleep 90  # give a waiting division the lock before taking it back
  grep -E 'isaac_backend|seed .* done|STALL|Error' seed_\\\$s.log | tail -5
done
echo FLEET_DONE
X
setsid nohup bash run.sh > run.log 2>&1 < /dev/null & echo started" ;;
status) $AWS "tail -12 ~/fleet/$ID/run.log; nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader" ;;
fetch)
  SCEN=$3; A=${RTOS_ARTIFACTS:-$HOME/rtos-artifacts}; T=$(mktemp -d)
  $AWS "cd ~/fleet/$ID && tar czf - experiments art *.log" | tar xzf - -C $T
  mkdir -p "experiments/fleet/$ID" "$A/evidence/$ID"
  cp -R $T/experiments/fleet/$ID/. experiments/fleet/$ID/
  cp $T/art/$ID/* "$A/evidence/$ID/"; mkdir -p "$A/evidence/$ID/logs"; cp $T/*.log "$A/evidence/$ID/logs/"
  mv experiments/fleet/$ID/logs/* "$A/evidence/$ID/logs/" 2>/dev/null; rmdir experiments/fleet/$ID/logs 2>/dev/null  # Kit logs stay out of git
  python3 sim/fleet/score_fleet.py experiments/fleet/$ID --scenario sim/fleet/scenarios/$SCEN.json
  bash sim/fleet/sheets_on_mini.sh $ID ;;
esac
