#!/bin/bash
# CHTC job: Isaac Lab (ecm-sim-v4.sif, v3.0.0-beta2, PhysX) stock Go2 flat-velocity play with its published checkpoint,
# logging every step's base heights (isaaclab_height_beta2.py) and recording a video.  Output: go2lab.tar.gz
set -u
J=$PWD; O=$J/go2lab; mkdir -p $O
trap '[ -e "$J/go2lab.tar.gz" ] || tar czf "$J/go2lab.tar.gz" -C "$J" go2lab 2>/dev/null || touch "$J/go2lab.tar.gz"' EXIT
export HOME=/tmp/home OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y PYTHONUNBUFFERED=1 && mkdir -p $HOME
pip install -q --no-deps --target $J/pylib "moviepy==1.0.3" proglog decorator imageio-ffmpeg > $O/pip.log 2>&1
export PYTHONPATH=$J/pylib:/opt/IsaacLab/source/isaaclab_rl:${PYTHONPATH:-}
. ./vulkan_user.sh
rm -f $NVRUN_DIR/libGL.so* $NVRUN_DIR/libGLdispatch.so* $NVRUN_DIR/libOpenGL.so* $NVRUN_DIR/libGLX.so* \
  $NVRUN_DIR/libEGL.so* $NVRUN_DIR/libGLESv1_CM.so* $NVRUN_DIR/libGLESv2.so*
vulkaninfo --summary 2>/dev/null | grep -m1 deviceName || exit 7
cd $O && timeout 1500 python $J/isaaclab_height_beta2.py $O/isaaclab_z.json /opt/IsaacLab/scripts/reinforcement_learning/rsl_rl/play.py \
  --task Isaac-Velocity-Flat-Unitree-Go2-v0 --use_pretrained_checkpoint --num_envs 16 --headless --video --video_length 500 > $O/play.log 2>&1
echo "play exit $?" | tee -a $O/play.log
cd $J && tar czf go2lab.tar.gz go2lab/isaaclab_z.json go2lab/*.log $(find go2lab -name "*.mp4") 2>/dev/null; ls -la go2lab.tar.gz
