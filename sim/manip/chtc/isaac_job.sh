#!/bin/bash
# One Isaac Sim T1 job inside an Isaac Sim 6.0.1 image (ecm-sim-v4.sif, read only): isaac_t1.py over a seed range.
# usage: isaac_job.sh <run_id> <seeds a-b> [isaac_t1.py options]     Output: the run folder.
# Resumable: on eviction HTCondor sends the run folder back (ON_EXIT_OR_EVICT) and returns it on restart;
# isaac_t1.py skips seeds already in <run>/trials/.
set -u
RUN=$1; SEEDS=$2; shift 2
T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
J=$PWD
export HOME=/tmp/home OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y && mkdir -p $HOME
for d in cache data logs; do mkdir -p /tmp/isaac-kit-$d; done
mkdir -p $RUN
# a twin tar holds twins/<scene>/<version>/twin.json and art/twins/... binaries (load_twin.py reads RTOS_ARTIFACTS)
for t in twin_*.tar; do [ -f "$t" ] && tar xf "$t" && rm "$t"; done
export RTOS_ARTIFACTS=$J/art
. ./vulkan_user.sh
# The driver .run carries its own glvnd front ends (libGL, libGLdispatch, libOpenGL, libGLX, libEGL, libGLES*). They are
# older than the image's and lack _glapi_tls_Current, so libusd_hdx and then the RTX renderer fail to load. Keep only
# NVIDIA's vendor libraries (libGLX_nvidia, libEGL_nvidia, libnvidia-*), so the image's glvnd dispatches to them.
rm -f $NVRUN_DIR/libGL.so* $NVRUN_DIR/libGLdispatch.so* $NVRUN_DIR/libOpenGL.so* $NVRUN_DIR/libGLX.so* \
  $NVRUN_DIR/libEGL.so* $NVRUN_DIR/libGLESv1_CM.so* $NVRUN_DIR/libGLESv2.so*
# pre-flight: some nodes cannot create a Vulkan instance at all; find out in seconds, not after a full Isaac start
if ! vulkaninfo --summary 2>/dev/null | grep -q "deviceName.*NVIDIA"; then
  echo "$(date -u +%FT%TZ) vulkan pre-flight failed on $(hostname)" | tee -a $RUN/attempts.log; exit 7
fi
# opencv for harness/contact_sheet.py; --no-deps keeps the image's numpy (4.10 wheels work with numpy 1 and 2)
python -c "import cv2" 2>/dev/null || python -m pip install -q --target pydeps --no-deps opencv-python-headless==4.10.0.84 || exit 31
# T2 (isaac_t2.sub sends isaac_t2.py instead of isaac_t1.py): MuJoCo is its kinematic solver; pure-python deps, no-deps
if [ -f isaac_t2.py ]; then
  S="isaac_t2.py --task lift_box.json"
  python -c "import mujoco" 2>/dev/null || python -m pip install -q --target pydeps --no-deps mujoco==3.14.0 absl-py etils glfw pyopengl || exit 31
elif [ -f isaac_factory.py ]; then  # factory.sub: the Smart Factory plan executor
  S="isaac_factory.py"
else
  S="isaac_t1.py --task pick_place_cube.json --cameras delivery_area.json"
fi
export PYTHONPATH=$J/pydeps
python gpumem.py $RUN &  # the container has no nvidia-smi
VR=$!
sleep 2; cat $RUN/gpu.txt
echo "$(date -u +%FT%TZ) start on $(hostname), $(cat $RUN/gpu.txt), $(ls $RUN/trials 2>/dev/null | wc -l) seeds already done" >> $RUN/attempts.log
cat $RUN/attempts.log
stamp "start ${S%% *}"
python $S $RUN --seeds $SEEDS --predicates . "$@" > $RUN/isaac.log 2>&1
rc=$?; [ -s $RUN/metrics.json ] || rc=3  # Kit can exit 0 after a Python traceback
# exit 7: this node's Vulkan failed before any seed ran (some L40S nodes do, on drivers 570 and 590); isaac.sub retries elsewhere
grep -q "never produced a frame" $RUN/isaac.log && rc=7
stamp "isaac exit $rc"; grep -E "^seed|succeeded|Traceback|Error:|rtx" $RUN/isaac.log | grep -v glinterop | tail -30
kill $VR 2>/dev/null
exit $rc
