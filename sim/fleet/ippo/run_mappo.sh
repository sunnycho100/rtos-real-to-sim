#!/bin/bash
# MAPPO vs IPPO (seeds in SEEDS, each arm retried on a Kit start crash) on Isaac Lab's two-agent Shadow Hand handover (Isaac-Shadow-Hand-Over-Direct-v0), skrl, inside the
# ECM Isaac Sim 6.0.1 + Isaac Lab image (ecm-sim-v4.sif, read only). Then one rendered rollout of the MAPPO policy.
# Usage: run_mappo.sh RUN_ID MAX_ITERS TRAIN_TIMEOUT_S "SEEDS" ["ARMS"]   Output: RUN_ID.tar.gz
set -u
ID=$1; IT=$2; TO=$3; SEEDS=${4:-42}; ARMS=${5:-MAPPO IPPO}; J=$PWD
T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
# An exit-7 retry needs the declared output to exist, or HTCondor holds the job before retry_until is read (ECM tip).
trap '[ -e "$J/$ID.tar.gz" ] || tar czf "$J/$ID.tar.gz" -C "$J" "$ID" 2>/dev/null || touch "$J/$ID.tar.gz"' EXIT
export HOME=/tmp/home OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y PYTHONUNBUFFERED=1 && mkdir -p $HOME
for d in cache data logs; do mkdir -p /tmp/isaac-kit-$d; done
mkdir -p $ID
python $J/gpumem.py $J/$ID &  # the image has no nvidia-smi (gpumem.py copied from manip)
VR=$!
# no-deps, so nothing here shadows the image numpy or pillow; moviepy is for gymnasium RecordVideo (card 07 had none)
pip install -q --no-deps --target $J/pylib "skrl==2.1.2" "moviepy==2.2.1" proglog decorator imageio-ffmpeg python-dotenv > $ID/pip.log 2>&1; tail -2 $ID/pip.log
export PYTHONPATH=$J/pylib:/opt/IsaacLab/source/isaaclab_rl:${PYTHONPATH:-}
python -m pip freeze 2>/dev/null > $ID/pip_freeze.txt; sha256sum $ID/pip_freeze.txt | cut -c1-16 > $ID/pip_freeze.sha  # AWS.md rule
. ./vulkan_user.sh
# manip's fix: drop the driver .run's old glvnd front ends so the image's glvnd dispatches to NVIDIA's vendor libraries
rm -f $NVRUN_DIR/libGL.so* $NVRUN_DIR/libGLdispatch.so* $NVRUN_DIR/libOpenGL.so* $NVRUN_DIR/libGLX.so* \
  $NVRUN_DIR/libEGL.so* $NVRUN_DIR/libGLESv1_CM.so* $NVRUN_DIR/libGLESv2.so*
L=/opt/IsaacLab/scripts/reinforcement_learning/skrl
# Some nodes fail vkCreateInstance with the extracted driver (manip, 2026-12-08; card 08's first run on mrudolphgpu4001
# rendered only black frames). Check before training; exit 7 makes HTCondor retry on a machine this job has not used.
vulkaninfo --summary 2>/dev/null | grep -m1 deviceName || { stamp "no Vulkan device on $(hostname)"; kill $VR 2>/dev/null; exit 7; }
cd $J/$ID
for SEED in $SEEDS; do for A in $ARMS; do
  mkdir -p $J/$ID/${A}_$SEED && cd $J/$ID/${A}_$SEED
  for TRY in 1 2 3; do  # Kit can segfault at start (getenv in XOpenDisplay, card 06); retry that, nothing else
    stamp "train $A seed $SEED try $TRY"
    timeout $TO python $L/train.py --task Isaac-Shadow-Hand-Over-Direct-v0 --algorithm $A --headless --seed $SEED \
      --max_iterations $IT > train.log 2>&1; rc=$?
    stamp "train $A seed $SEED exit $rc"; echo "$A $SEED try $TRY exit $rc" >> $J/$ID/attempts.log
    [ $rc -eq 139 ] || break
  done
  cd $J/$ID
done; done
CK=$(ls -t $J/$ID/MAPPO_*/logs/skrl/shadow_hand_over/*/checkpoints/*.pt 2>/dev/null | head -1)
[ -n "$CK" ] || CK=$(ls -t $J/$ID/IPPO_*/logs/skrl/shadow_hand_over/*/checkpoints/*.pt 2>/dev/null | head -1)
ALG=$(echo $CK | grep -q _mappo_ && echo MAPPO || echo IPPO)
mkdir -p $J/$ID/play && cd $J/$ID/play
for TRY in 1 2 3; do
  stamp "play $ALG $CK try $TRY"
  python $J/patch_play.py $L/play.py $J/play_log.py $J/$ID/play_dist.json  # per-step goal distance for the rule-built sheet
  [ -n "$CK" ] && PYTHONPATH=$L:$(dirname $L):$PYTHONPATH timeout 400 python $J/play_log.py --task Isaac-Shadow-Hand-Over-Direct-v0 --algorithm $ALG --headless \
    --enable_cameras --video --video_length 300 --num_envs 1 --checkpoint $CK \
    "env.viewer.eye=[1.5,-0.5,0.9]" "env.viewer.lookat=[0.0,-0.5,0.5]" "env.viewer.origin_type=env" "env.viewer.env_index=0" \
    > play.log 2>&1; rc=$?  # close side view of one env (card 08's default view made each scene ~20 px wide)
  stamp "play exit $rc"; [ $rc -eq 139 ] || break
done
cd $J/$ID
kill $VR 2>/dev/null
grep -q "vkCreateInstance failed" $J/$ID/play/play.log 2>/dev/null && { stamp "play had no Vulkan on $(hostname)"; exit 7; }
python $J/summarize_speed.py $J/$ID $ID > summarize.log 2>&1; cat summarize.log
cd $J && tar czf $ID.tar.gz $ID/metrics.json $ID/*.log $ID/*/*.log $ID/gpu.txt $ID/vram_*.csv $ID/pip_freeze.* $ID/play_dist.json $(find $ID -name "*.mp4") \
  $(find $ID -path "*events.out*") 2>/dev/null; ls -la $ID.tar.gz
