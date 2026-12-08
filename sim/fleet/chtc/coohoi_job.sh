#!/bin/bash
# CooHOI pair carry (coohoi_lab, Isaac Lab in ecm-sim-v4.sif) on CHTC. usage: coohoi_job.sh <run id> <play.py args...>
# Input coohoi_code.tgz (sim/sunny-isaac-sim/coohoi_lab). Clones CooHOI at 3183d99 for TwoAgent.pth (no license file:
# internal only) and fetches Isaac Lab's Humanoid28 asset for the override layer. Output out_<run id>.tgz
set -u
ID=$1; shift
J=$PWD; T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
export HOME=/tmp/home OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y PYTHONUNBUFFERED=1 && mkdir -p $HOME
for d in cache data logs; do mkdir -p /tmp/isaac-kit-$d; done
DRV=$(grep -oE '[0-9]{3}\.[0-9]+(\.[0-9]+)?' /proc/driver/nvidia/version | head -1)
KC=/staging/s/${USER:-$(id -un)}/kitcache_${DRV%%.*}.tar; [ -s $KC ] && tar -xf $KC -C / 2>/dev/null && stamp "restored $KC"
. ./vulkan_user.sh
rm -f $NVRUN_DIR/libGL.so* $NVRUN_DIR/libGLdispatch.so* $NVRUN_DIR/libOpenGL.so* $NVRUN_DIR/libGLX.so* \
  $NVRUN_DIR/libEGL.so* $NVRUN_DIR/libGLESv1_CM.so* $NVRUN_DIR/libGLESv2.so*  # manip's glvnd fix, see fleet_job.sh
tar xzf coohoi_code.tgz && mkdir -p out/$ID
git clone -q https://github.com/Winston-Gu/CooHOI.git CooHOI && git -C CooHOI checkout -q 3183d99 && ls -la CooHOI/coohoi/data/models
for V in 6.0 5.1 6.2; do
  A=https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/$V/Isaac/IsaacLab/Robots/Classic/Humanoid28
  mkdir -p h28/Props && curl -fsSo h28/humanoid_28.usd $A/humanoid_28.usd && curl -fsSo h28/Props/instanceable_meshes.usd $A/Props/instanceable_meshes.usd && { stamp "Humanoid28 from $V"; break; }
done
L=$J/sim/sunny-isaac-sim/coohoi_lab
sed -i "s#/home/ubuntu/h28#$J/h28#" $L/humanoid28_pelvis_root.usda
export COOHOI=$J/CooHOI COOHOI_HUMANOID_USD=$L/humanoid28_pelvis_root.usda
cd $L
stamp "play $*"
timeout 3000 python play.py "$@" > $J/out/$ID/play.log 2>&1; stamp "play exit $?"
grep -E "^\[play\]|Error|error" $J/out/$ID/play.log | tail -40
cd $J
if [ -d out/$ID/frames ] && ls out/$ID/frames | head -1 > /dev/null; then
  ffmpeg -loglevel error -y -framerate 30 -i out/$ID/frames/frame_%05d.png -vf scale=960:-2 -c:v libx264 -pix_fmt yuv420p -crf 26 out/$ID/video.mp4 && rm -rf out/$ID/frames
fi
tar czf out_$ID.tgz out
