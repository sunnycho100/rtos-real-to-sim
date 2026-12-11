#!/bin/bash
# Card 42 on CHTC: isaac_c42.py in the shared Isaac Sim 6.0.1 image (ecm-sim-v4.sif), as r2_isaac.sh.
# c41_in.tar (staging) holds cap3m.usdz, collider_v03.ply and twins/delivery_area/v0.3/twin.json. Output: c42_out.tar.gz
set -u
export HOME=/tmp/home OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y && mkdir -p $HOME
for d in cache data logs; do mkdir -p /tmp/isaac-kit-$d; done
tar xf c41_in.tar && rm c41_in.tar
mkdir -p c42_out && (nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null || grep -m1 NVRM /proc/driver/nvidia/version) | tee c42_out/gpu.txt
hostname >> c42_out/gpu.txt
. ./vulkan_user.sh
# lesson P47: keep only NVIDIA's vendor libraries from the driver .run (its glvnd front ends starve the RTX renderer)
rm -f $NVRUN_DIR/libGL.so* $NVRUN_DIR/libGLdispatch.so* $NVRUN_DIR/libOpenGL.so* $NVRUN_DIR/libGLX.so* \
  $NVRUN_DIR/libEGL.so* $NVRUN_DIR/libGLESv1_CM.so* $NVRUN_DIR/libGLESv2.so*
# exit 7 (Vulkan pre-flight, or no camera frame) is retried on another node; the tarball must exist or the job is held
vulkaninfo --summary 2>/dev/null | grep -m1 "deviceName.*NVIDIA" || { echo "vulkan pre-flight failed on $(hostname)" | tee c42_out/preflight.txt; tar czf c42_out.tar.gz c42_out; exit 7; }
python isaac_c42.py twins/delivery_area/v0.3 cap3m.usdz collider_v03.ply views.json plans 0-2 c42_out > c42_out/isaac.log 2>&1; rc=$?
grep -E "isaac_c42|Traceback|Error" c42_out/isaac.log | grep -v glinterop | tail -20
# Kit's app.close() ends the process with 0, so the outcome comes from the log and the json, not from python's exit code
if grep -q "RTX camera never produced a frame" c42_out/isaac.log; then rc=7
elif [ ! -s c42_out/c42_isaac.json ]; then rc=3
elif python -c "import json,sys; sys.exit(0 if json.load(open('c42_out/c42_isaac.json')).get('smoke_ok') else 1)"; then rc=0
else rc=4; fi
tar czf c42_out.tar.gz c42_out
exit $rc
