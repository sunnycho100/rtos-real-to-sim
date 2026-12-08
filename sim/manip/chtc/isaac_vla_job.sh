#!/bin/bash
# pi0.5 (openpi policy server, rtos_openpi image) driving the Isaac Sim T1 Franka (ecm-sim-v4 image) on one GPU.
# Vanilla universe: each image runs under apptainer from staging, so both processes share the GPU and localhost.
# usage: isaac_vla_job.sh <run_id> <seeds a-b> <checkpoint> [isaac_t1.py options]      Output: the run folder.
set -u
RUN=$1; SEEDS=$2; CKPT=$3; shift 3
U=$(id -un)  # $USER is empty inside jobs
OPENPI=/staging/${U:0:1}/$U/rtos/rtos_openpi_v1.sif; ISAAC=/staging/${U:0:1}/$U/ecm-sim-v4.sif
J=$PWD; mkdir -p $RUN home pydeps openpi_data
T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
echo "$(date -u +%FT%TZ) start on $(hostname), $(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader), $(ls $RUN/trials 2>/dev/null | wc -l) seeds already done" | tee -a $RUN/attempts.log
AX="apptainer exec --nv -B $J --pwd $J"
export HOME=$J/home OPENPI_DATA_HOME=$J/openpi_data XLA_PYTHON_CLIENT_PREALLOCATE=false
# openpi side: hide the host glvnd front ends that --nv binds (newer glibc; cv2 fails), as in libero_job.sh
HL='mkdir -p $HOME/hostlibs; for f in /.singularity.d/libs/*; do case ${f##*/} in libGL.so*|libGLX.so*|libEGL.so*|libGLdispatch.so*|libOpenGL.so*|libGLES*) ;; *) ln -sf $f $HOME/hostlibs/ ;; esac; done; export LD_LIBRARY_PATH=$HOME/hostlibs'
$AX $OPENPI /opt/openpi/.venv/bin/python gpumem.py $RUN &  # no PID namespace under apptainer: sees both processes
VR=$!
stamp "fetch $CKPT"
$AX $OPENPI /opt/openpi/.venv/bin/python fetch_ckpt.py $CKPT ckpt || exit 30
stamp "start policy server"
$AX $OPENPI bash -c \
  "$HL; cd /opt/openpi && .venv/bin/python scripts/serve_policy.py --env LIBERO policy:checkpoint --policy.config $CKPT --policy.dir $J/ckpt/$CKPT" \
  > $RUN/server.log 2>&1 &
SRV=$!
$AX $OPENPI cp -r /opt/openpi/packages/openpi-client/src/openpi_client pydeps/
# --no-deps: the image pins websockets 12.0 and typing_extensions (enough for openpi_client) and its numpy; only add
# msgpack for openpi_client and opencv for harness/contact_sheet.py (4.10 wheels work with numpy 1 and 2)
$AX $ISAAC python -m pip install -q --target pydeps --no-deps msgpack opencv-python-headless==4.10.0.84 || exit 31
for i in $(seq 1 360); do (echo > /dev/tcp/127.0.0.1/8000) 2>/dev/null && break; kill -0 $SRV 2>/dev/null || { stamp "server exited"; tail -20 $RUN/server.log; exit 32; }; sleep 5; done
stamp "server up"
$AX --env OMNI_KIT_ACCEPT_EULA=YES,ACCEPT_EULA=Y,PRIVACY_CONSENT=Y,PYTHONPATH=$J/pydeps $ISAAC bash -c '
  for d in cache data logs; do mkdir -p /tmp/isaac-kit-$d; done
  . ./vulkan_user.sh
  rm -f $NVRUN_DIR/libGL.so* $NVRUN_DIR/libGLdispatch.so* $NVRUN_DIR/libOpenGL.so* $NVRUN_DIR/libGLX.so* $NVRUN_DIR/libEGL.so* $NVRUN_DIR/libGLESv1_CM.so* $NVRUN_DIR/libGLESv2.so*
  vulkaninfo --summary 2>/dev/null | grep -q "deviceName.*NVIDIA" || exit 7
  exec python isaac_t1.py "$0" --seeds "$1" --task pick_place_cube.json --cameras delivery_area.json --predicates . --policy 127.0.0.1:8000 "${@:2}"
' $RUN $SEEDS "$@" > $RUN/isaac.log 2>&1
rc=$?; [ $rc -ne 7 ] && { [ -s $RUN/metrics.json ] || rc=3; }
grep -q "never produced a frame" $RUN/isaac.log && rc=7  # this node's Vulkan failed; isaac_vla.sub retries elsewhere
[ $rc -eq 7 ] && echo "$(date -u +%FT%TZ) vulkan pre-flight failed on $(hostname)" >> $RUN/attempts.log
stamp "isaac exit $rc"; grep -E "^seed|succeeded|Traceback|never produced" $RUN/isaac.log | tail -10
kill $SRV $VR 2>/dev/null
exit $rc
