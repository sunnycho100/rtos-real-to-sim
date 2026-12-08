#!/bin/bash
# rnd card 20261208-06 on the shared AWS L40S: MAPPO then IPPO on the Shadow Hand handover (Isaac Lab v3.0.0, skrl),
# the same iteration budget and wall cap per arm, then one rendered MAPPO rollout. Takes ~/LOCK for the GPU.
# Usage: bash run_mappo_aws.sh RUN_ID TASK MAX_ITERS TRAIN_TIMEOUT_S     Output: ~/rnd/RUN_ID.tar.gz
set -u
export PYTHONUSERBASE=~/rnd/userbase  # Isaac Lab lives here, not in the shared ~/.local (P49)
ID=$1; TASK=$2; IT=$3; TO=$4
R=~/rnd/$ID; mkdir -p $R; cd ~/rnd/IsaacLab
T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
until mkdir ~/LOCK 2>/dev/null; do sleep 30; done; echo "rnd $ID $(date)" > ~/LOCK/owner
trap 'rmdir_lock' EXIT; rmdir_lock() { rm -f ~/LOCK/owner; rmdir ~/LOCK 2>/dev/null; }
export OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PYTHONUNBUFFERED=1
echo "aws g6e.2xlarge, $(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader)" > $R/gpu.txt
(while true; do echo "$(date +%s),$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)" >> $R/vram_total.csv; sleep 1; done) &
VR=$!
L=scripts/reinforcement_learning/skrl
./_isaac_sim/python.sh -m pip freeze 2>/dev/null > $R/pip_freeze.txt; sha256sum $R/pip_freeze.txt | cut -c1-16 > $R/pip_freeze.sha
for A in MAPPO IPPO; do
  stamp "train $A"
  timeout $TO ./isaaclab.sh -p $L/train.py --task $TASK --algorithm $A --headless --seed 42 --max_iterations $IT > $R/train_$A.log 2>&1
  stamp "train $A exit $?"
done
CK=$(ls -t logs/skrl/shadow_hand_over/*_mappo_torch/checkpoints/*.pt 2>/dev/null | head -1)
stamp "play $CK"
[ -n "$CK" ] && timeout 400 ./isaaclab.sh -p $L/play.py --task $TASK --algorithm MAPPO --headless --enable_cameras \
  --video --video_length 300 --num_envs 4 --checkpoint $CK > $R/play.log 2>&1
stamp "play exit $?"
kill $VR
mkdir -p $R/logs && cp -r logs/skrl $R/logs/
./isaaclab.sh -p ~/rnd/summarize.py $R $ID > $R/summarize.log 2>&1; cat $R/summarize.log
cd ~/rnd && tar czf $ID.tar.gz $ID && ls -la $ID.tar.gz
