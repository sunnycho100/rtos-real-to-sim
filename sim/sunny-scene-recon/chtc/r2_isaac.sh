#!/bin/bash
# R2 Isaac half: render splat.usdz at the held-out cameras in the shared Isaac Sim 6.0.1 image (ecm-sim-v4.sif, as
# manip's isaac_job.sh does), with the user-space Vulkan driver from vulkan_user.sh. Usage: r2_isaac.sh RUN -> isaac_RUN.tar.gz
set -u
RUN=$1
export HOME=/tmp/home OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y && mkdir -p $HOME
for d in cache data logs; do mkdir -p /tmp/isaac-kit-$d; done
mkdir -p isaac_$RUN && (nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null || grep -m1 NVRM /proc/driver/nvidia/version) | tee isaac_$RUN/gpu.txt
. ./vulkan_user.sh
# Keep only NVIDIA's vendor libraries from the driver .run: its old glvnd front ends shadow the image's and the RTX
# renderer gets no frames (lesson P47, as sim/manip/chtc/isaac_job.sh does).
rm -f $NVRUN_DIR/libGL.so* $NVRUN_DIR/libGLdispatch.so* $NVRUN_DIR/libOpenGL.so* $NVRUN_DIR/libGLX.so* \
  $NVRUN_DIR/libEGL.so* $NVRUN_DIR/libGLESv1_CM.so* $NVRUN_DIR/libGLESv2.so*
# pre-flight: some nodes cannot create a Vulkan instance at all; exit 7 and r2_isaac.sub retries on another node
vulkaninfo --summary 2>/dev/null | grep -m1 "deviceName.*NVIDIA" || { echo "vulkan pre-flight failed on $(hostname)"; exit 7; }
python isaac_heldout.py splat.usdz views.json isaac_$RUN 32 > isaac_$RUN/isaac.log 2>&1; rc=$?
grep -E "isaac_heldout|Error|error" isaac_$RUN/isaac.log | tail -20
# no render json, or a black frame: this node's RTX gave no image (retry elsewhere, at most 3 times)
python -c "import json, sys; v = json.load(open(sys.argv[1]))['views']; sys.exit(0 if v and all(sum(x['mean_rgb']) > 0 for x in v) else 1)" \
  isaac_$RUN/isaac_render.json 2>/dev/null || rc=7
tar czf isaac_$RUN.tar.gz isaac_$RUN
exit $rc
