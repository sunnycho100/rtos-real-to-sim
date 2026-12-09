#!/bin/bash
# One LIBERO eval job inside rtos_openpi image: pi0.5 policy server plus sim/manip/policies/libero_eval.py.
# usage: libero_job.sh <run_id> <suite> <task_ids comma> <trials per task> <checkpoint name, e.g. pi05_libero>
# Output: the run folder (trials/, videos/, evidence/, metrics.json, server.log, client.log, vram samples, attempts.log).
# Resumable: on eviction HTCondor sends the run folder back (ON_EXIT_OR_EVICT) and returns it on restart;
# libero_eval.py skips trials already in <run>/trials/.
set -u
RUN=$1; SUITE=$2; TASKS=$3; TRIALS=$4; CKPT=${5:-pi05_libero}
T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
export HOME=$PWD OPENPI_DATA_HOME=$PWD/openpi_data XLA_PYTHON_CLIENT_PREALLOCATE=false
mkdir -p $RUN
# The --nv binding puts the host's glvnd front ends (libGL, libEGL, ... built for a newer glibc) in /.singularity.d/libs,
# ahead of the image's; OpenCV then fails to import (GLIBC_ABI_DT_RELR). Hide those, keep the host's NVIDIA libraries.
if [ -d /.singularity.d/libs ]; then
  mkdir -p $HOME/hostlibs
  for f in /.singularity.d/libs/*; do case $(basename $f) in libGL.so*|libGLX.so*|libEGL.so*|libGLdispatch.so*|libOpenGL.so*|libGLES*) ;; *) ln -sf $f $HOME/hostlibs/ ;; esac; done
  export LD_LIBRARY_PATH=$HOME/hostlibs:$(echo ${LD_LIBRARY_PATH:-} | tr ':' '\n' | grep -v '^/.singularity.d/libs$' | paste -sd: -)
fi
/opt/openpi/.venv/bin/python gpumem.py $RUN &
VR=$!
sleep 2; cat $RUN/gpu.txt
echo "$(date -u +%FT%TZ) start on $(hostname), $(cat $RUN/gpu.txt), $(ls $RUN/trials 2>/dev/null | wc -l) trials already done" >> $RUN/attempts.log
cat $RUN/attempts.log
stamp "download $CKPT over https"
/opt/openpi/.venv/bin/python - "$CKPT" <<'PY' || exit 30
import json, os, sys, urllib.request
name = sys.argv[1]; pre = f"checkpoints/{name}/"
items, tok = [], ""
while True:
    u = f"https://storage.googleapis.com/storage/v1/b/openpi-assets/o?prefix={pre}&fields=items(name,size),nextPageToken" + (f"&pageToken={tok}" if tok else "")
    j = json.load(urllib.request.urlopen(u)); items += j.get("items", []); tok = j.get("nextPageToken")
    if not tok: break
for it in items:
    dst = os.path.join("ckpt", it["name"][len("checkpoints/"):])
    if it["name"].endswith("/"): continue
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    urllib.request.urlretrieve("https://storage.googleapis.com/openpi-assets/" + urllib.request.quote(it["name"]), dst)
    assert os.path.getsize(dst) == int(it["size"]), dst
print(len(items), "files", sum(int(i["size"]) for i in items) / 1e9, "GB")
PY
stamp "start policy server"
cd /opt/openpi && .venv/bin/python scripts/serve_policy.py --env LIBERO policy:checkpoint --policy.config $CKPT --policy.dir $HOME/ckpt/$CKPT > $HOME/$RUN/server.log 2>&1 &
SRV=$!; cd $HOME
for i in $(seq 1 360); do nc -z localhost 8000 && break; kill -0 $SRV 2>/dev/null || { stamp "server exited"; tail -30 $RUN/server.log; break; }; sleep 5; done
stamp "server up"
# robosuite parses CUDA_VISIBLE_DEVICES as integer indices; HTCondor sets it to the GPU UUID. The container shows only
# the assigned GPU, so the client (EGL rendering only, no CUDA) uses device 0. The policy server keeps HTCondor's value.
# opencv for harness/contact_sheet.py (rule-built sheets)
/opt/libero-venv/bin/python -c "import cv2" 2>/dev/null || /opt/libero-venv/bin/python -m pip install -q --target pydeps --no-deps opencv-python-headless==4.10.0.84
CUDA_VISIBLE_DEVICES=0 MUJOCO_EGL_DEVICE_ID=0 PYTHONPATH=$HOME/pydeps:/opt/openpi/packages/openpi-client/src:/opt/openpi/third_party/libero:/opt/openpi/examples/libero \
  /opt/libero-venv/bin/python libero_eval.py $RUN --suite $SUITE --tasks $TASKS --trials $TRIALS --checkpoint $CKPT > $RUN/client.log 2>&1
rc=$?; stamp "client exit $rc"; tail -5 $RUN/client.log
kill $SRV $VR 2>/dev/null
[ -s $RUN/metrics.json ] || rc=3
exit $rc
