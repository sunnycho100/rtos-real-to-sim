#!/bin/bash
# One CHTC job: Isaac Sim fleet trials (run_fleet.py --backend isaac), one process per seed, in ecm-sim-v4.sif
# (Isaac Sim 6.0.1, read only). usage: fleet_job.sh <card id> <scenario name> <seeds a-b> <commit> [run_fleet args...]
# Input fleet_code_<id>.tgz (sim/fleet, demos/fleet.py, manip/load_twin.py; built by submit.sh). Output out_<id>_<seeds>.tgz
set -u
ID=$1; SCEN=$2; SEEDS=$3; export FLEET_COMMIT=$4; shift 4
J=$PWD; T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
export HOME=/tmp/home OMNI_KIT_ACCEPT_EULA=YES ACCEPT_EULA=Y PRIVACY_CONSENT=Y PYTHONUNBUFFERED=1 && mkdir -p $HOME
for d in cache data logs; do mkdir -p /tmp/isaac-kit-$d; done
DRV=$(grep -oE '[0-9]{3}\.[0-9]+(\.[0-9]+)?' /proc/driver/nvidia/version | head -1)
KC=/staging/s/${USER:-$(id -un)}/kitcache_${DRV%%.*}.tar   # ECM's shader cache for this driver family, read only
[ -s $KC ] && tar -xf $KC -C / 2>/dev/null && stamp "restored $KC"
. ./vulkan_user.sh
# manip's fix (sim/manip/chtc/isaac_job.sh): the driver .run brings older glvnd front ends that lack _glapi_tls_Current,
# so the RTX renderer fails to load; keep only NVIDIA's vendor libraries and let the image's glvnd dispatch to them
rm -f $NVRUN_DIR/libGL.so* $NVRUN_DIR/libGLdispatch.so* $NVRUN_DIR/libOpenGL.so* $NVRUN_DIR/libGLX.so* \
  $NVRUN_DIR/libEGL.so* $NVRUN_DIR/libGLESv1_CM.so* $NVRUN_DIR/libGLESv2.so*
tar xzf fleet_code*.tgz  # fleet_code_<id>.tgz (older submits: fleet_code.tgz)
OUT=experiments/fleet/$ID; export FLEET_ARTIFACTS_OUT=$J/art; mkdir -p $OUT/logs art
A=${SEEDS%-*}; B=${SEEDS#*-}; RC=0
for s in $(seq $A $B); do
  stamp "seed $s"
  timeout 1200 python sim/fleet/run_fleet.py $OUT --scenario sim/fleet/scenarios/$SCEN.json --backend isaac --seeds $s "$@" \
    > $OUT/logs/seed_$s.log 2>&1
  rc=$?; [ -s $OUT/raw/seed_$(printf %02d $s).json ] || rc=3  # Kit can exit 0 after a Python traceback
  [ $rc = 0 ] || RC=$rc
  stamp "seed $s exit $rc"; grep -E "isaac_backend|seed .* done|STALL|Error|error" $OUT/logs/seed_$s.log | tail -8
done
tar czf out_${ID}_$SEEDS.tgz experiments art
exit $RC  # a seed with no raw record (no frames, crash) fails the job, so condor_history shows it
