#!/bin/bash
# R2 Isaac half: render splat.usdz at the held-out cameras in the shared Isaac Sim 6.0.1 image (ecm-sim-v4.sif, as
# manip's isaac_job.sh does), with the user-space Vulkan driver from vulkan_user.sh. Usage: r2_isaac.sh RUN -> isaac_RUN.tar.gz
set -u
RUN=$1
export HOME=/tmp/home OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y && mkdir -p $HOME
for d in cache data logs; do mkdir -p /tmp/isaac-kit-$d; done
mkdir -p isaac_$RUN && nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader | tee isaac_$RUN/gpu.txt
. ./vulkan_user.sh
vulkaninfo --summary 2>/dev/null | grep -m1 deviceName
python isaac_heldout.py splat.usdz views.json isaac_$RUN 32 > isaac_$RUN/isaac.log 2>&1; rc=$?
grep -E "isaac_heldout|Error|error" isaac_$RUN/isaac.log | tail -20
tar czf isaac_$RUN.tar.gz isaac_$RUN
exit $rc
