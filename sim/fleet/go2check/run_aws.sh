#!/bin/bash
# On the shared AWS box: both Go2 height probes under ~/LOCK (released after), outputs in ~/fleet/go2check/.
set -u
O=~/fleet/go2check; mkdir -p $O; cd $O
until mkdir ~/LOCK 2>/dev/null; do sleep 30; done; echo fleet go2check > ~/LOCK/owner
trap 'rm -rf ~/LOCK' EXIT
EX=~/IsaacSim/standalone_examples/api/isaacsim.robot.policy.examples
cp $EX/command_path.py $O/  # the example's helper, imported from the script's own folder
python3 stock_isaacsim.py $EX/go2_standalone.py $O/go2_height.py $O/isaacsim_z.json
PYTHONNOUSERSITE=1 timeout 900 ~/IsaacSim/python.sh $O/go2_height.py --test > $O/isaacsim.log 2>&1; echo "isaacsim exit $?"
(cd ~/fleet/IsaacLab && PYTHONUSERBASE=$HOME/fleet/userbase timeout 1500 ~/IsaacSim/python.sh $O/isaaclab_height.py $O/isaaclab_z.json \
  --rl_library rsl_rl --task Isaac-Velocity-Flat-UnitreeGo2 --checkpoint pretrained --num_envs 16 --video --video_length 500 physics=physx > $O/isaaclab.log 2>&1); echo "isaaclab exit $?"
find ~/fleet/IsaacLab/logs -path "*UnitreeGo2*" -name "*.mp4" -newer $O/isaacsim.log 2>/dev/null | head -3
echo GO2CHECK_DONE
