#!/bin/bash
# One LIBERO eval job inside rtos_openpi image: pi0.5 policy server plus sim/manip/policies/libero_eval.py.
# usage: libero_job.sh <run_id> <suite> <task_ids comma> <trials per task> <checkpoint name, e.g. pi05_libero>
# Output: out_<run_id>.tar.gz with the run folder, server.log, client.log, vram samples.
set -u
RUN=$1; SUITE=$2; TASKS=$3; TRIALS=$4; CKPT=${5:-pi05_libero}
T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
export HOME=$PWD OPENPI_DATA_HOME=$PWD/openpi_data XLA_PYTHON_CLIENT_PREALLOCATE=false
mkdir -p $RUN
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader > $RUN/gpu.txt; cat $RUN/gpu.txt
(while true; do echo "$(date +%s),$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)" >> $RUN/vram_total.csv
  nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader,nounits | sed "s/^/$(date +%s),/" >> $RUN/vram_apps.csv; sleep 1; done) &
VR=$!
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
PYTHONPATH=/opt/openpi/packages/openpi-client/src:/opt/openpi/third_party/libero:/opt/openpi/examples/libero \
  /opt/libero-venv/bin/python libero_eval.py $RUN --suite $SUITE --tasks $TASKS --trials $TRIALS --checkpoint $CKPT > $RUN/client.log 2>&1
rc=$?; stamp "client exit $rc"; tail -5 $RUN/client.log
kill $SRV $VR 2>/dev/null
tar czf out_$RUN.tar.gz $RUN
exit $rc
