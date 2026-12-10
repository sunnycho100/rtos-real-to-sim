#!/bin/bash
# Card 41 on CHTC: isaac_c41.py in the shared Isaac Sim 6.0.1 image (ecm-sim-v4.sif), as r2_isaac.sh.
# c41_in.tar (staging) holds cap3m.usdz, collider_v03.ply and twins/delivery_area/v0.3/twin.json. Output: c41_out.tar.gz
set -u
export HOME=/tmp/home OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y && mkdir -p $HOME
for d in cache data logs; do mkdir -p /tmp/isaac-kit-$d; done
tar xf c41_in.tar && rm c41_in.tar
mkdir -p c41_out && (nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null || grep -m1 NVRM /proc/driver/nvidia/version) | tee c41_out/gpu.txt
hostname >> c41_out/gpu.txt
. ./vulkan_user.sh
# lesson P47: keep only NVIDIA's vendor libraries from the driver .run (its glvnd front ends starve the RTX renderer)
rm -f $NVRUN_DIR/libGL.so* $NVRUN_DIR/libGLdispatch.so* $NVRUN_DIR/libOpenGL.so* $NVRUN_DIR/libGLX.so* \
  $NVRUN_DIR/libEGL.so* $NVRUN_DIR/libGLESv1_CM.so* $NVRUN_DIR/libGLESv2.so*
# exit 7 (Vulkan pre-flight, or no camera frame) is retried on another node; the tarball must exist or the job is held
vulkaninfo --summary 2>/dev/null | grep -m1 "deviceName.*NVIDIA" || { echo "vulkan pre-flight failed on $(hostname)" | tee c41_out/preflight.txt; tar czf c41_out.tar.gz c41_out; exit 7; }
python isaac_c41.py twins/delivery_area/v0.3 cap3m.usdz collider_v03.ply c41_states.json c41_out > c41_out/isaac.log 2>&1; rc=$?
grep -E "isaac_c41|Traceback|Error" c41_out/isaac.log | grep -v glinterop | tail -20
[ -s c41_out/c41_isaac.json ] || { [ $rc = 7 ] || rc=3; }  # Kit can exit 0 after a traceback; 4 is a smoke failure (card)
tar czf c41_out.tar.gz c41_out
exit $rc
