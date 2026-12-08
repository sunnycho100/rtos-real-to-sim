#!/bin/bash
# CooHOI pair-carry trials (F4) on the shared AWS Isaac Sim 6.1 box with Isaac Lab v3.0.0, one seed per process.
#   bash sim/fleet/aws_coohoi.sh start <card id> <seeds a-b> [play.py args, e.g. --scene X --origin X Y Z]
#   bash sim/fleet/aws_coohoi.sh fetch <card id>       pull into the card and $RTOS_ARTIFACTS, score, build sheets
# Python packages: the frozen copy ~/fleet/userbase (+ ~/fleet/IsaacLab) of the rnd install, never the live one; each
# seed logs its pip freeze sha256. ~/LOCK is taken per seed for the GPU part only. Never touches the box's shutdown timer.
set -eu
AWS="bash $(dirname "$0")/../sunny-isaac-sim/isaac_aws.sh ssh"
CMD=$1; ID=$2
case $CMD in
start)
  SEEDS=$3; shift 3; C=$(git rev-parse --short HEAD)
  tar czf - sim/fleet/*.py sim/sunny-isaac-sim/coohoi_lab sim/sunny-isaac-sim/demos/fleet.py | $AWS "mkdir -p ~/fleet/$ID && tar xzf - -C ~/fleet/$ID 2>/dev/null"
  cat > /tmp/coohoi_run.sh <<X
set -u
cd ~/fleet/$ID
L=\$PWD/sim/sunny-isaac-sim/coohoi_lab
sed -i "s#/home/ubuntu/h28#\$HOME/fleet/coohoi/h28#" \$L/humanoid28_pelvis_root.usda
export COOHOI=\$HOME/fleet/coohoi/CooHOI COOHOI_HUMANOID_USD=\$L/humanoid28_pelvis_root.usda OMNI_KIT_ACCEPT_EULA=YES \\
  PYTHONUSERBASE=\$HOME/fleet/userbase PYTHONUNBUFFERED=1 FLEET_ARTIFACTS_OUT=\$PWD/art FLEET_COMMIT=$C \\
  FLEET_BACKEND="Isaac Sim 6.1 + Isaac Lab v3.0.0 (AWS L40S), CooHOI TwoAgent.pth at 3183d99"
export FLEET_ENV_SHA=\$(~/IsaacSim/python.sh -m pip freeze 2>/dev/null | sha256sum | cut -c1-64)
for s in \$(seq ${SEEDS%-*} ${SEEDS#*-}); do
  until mkdir ~/LOCK 2>/dev/null; do sleep 30; done; echo fleet $ID seed \$s > ~/LOCK/owner
  echo seed \$s \$(date -u +%T) UTC env \$FLEET_ENV_SHA
  (cd \$L && timeout 1500 ~/IsaacSim/python.sh play.py --mode pair --episodes 1 --num_envs 1 --effort unlimited --seed \$s \\
     --frames \$HOME/fleet/$ID/frames_\$s --out \$HOME/fleet/$ID/play_\$s.json $* > \$HOME/fleet/$ID/seed_\$s.log 2>&1); echo exit \$?
  rm -rf ~/LOCK; sleep 90  # give a waiting division the lock before taking it back
  grep -E "^\[play\] episode|Traceback|Error:" seed_\$s.log | tail -3
  ~/IsaacSim/python.sh sim/fleet/coohoi_pack.py experiments/fleet/$ID \$s frames_\$s play_\$s.json > /dev/null 2> pack_\$s.err \\
    && rm -rf frames_\$s || { echo "pack failed for seed \$s"; tail -3 pack_\$s.err; }
done
echo COOHOI_DONE
X
  $AWS "cat > ~/fleet/$ID/run.sh" < /tmp/coohoi_run.sh
  $AWS "cd ~/fleet/$ID && (setsid nohup bash run.sh > run.log 2>&1 < /dev/null &); echo started" ;;
fetch)
  A=${RTOS_ARTIFACTS:-$HOME/rtos-artifacts}; T=$(mktemp -d)
  $AWS "cd ~/fleet/$ID && tar czf - experiments art *.log" | tar xzf - -C $T
  mkdir -p "experiments/fleet/$ID" "$A/evidence/$ID/logs"
  cp -R $T/experiments/fleet/$ID/. experiments/fleet/$ID/
  cp $T/art/$ID/* "$A/evidence/$ID/"; cp $T/*.log "$A/evidence/$ID/logs/"
  python3 sim/fleet/score_coohoi.py experiments/fleet/$ID
  bash sim/fleet/sheets_on_mini.sh $ID ;;
esac
