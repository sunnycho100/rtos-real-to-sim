#!/bin/bash
# Run a recon job script (da_v0.sh, r3.sh, tnt.sh) on the shared AWS L40S in the rtos-recon docker image (Dockerfile),
# the way CHTC runs it: a scratch folder holding code.tgz and the script, as this user, with the shared GPU lock
# ~/LOCK passed in (the scripts take it only around GPU stages). Usage, on the box: bash aws_run.sh SCRIPT ARGS...
# from ~/recon/run; writes run_<script>_<first arg>.log there and leaves the script's tar in the same folder.
set -u
S=$1; shift
cd ~/recon/run
nohup nice -n 10 docker run --rm --gpus all --shm-size=16g --user $(id -u):$(id -g) -v ~/recon/run:/scratch -v $HOME:/hosthome \
  -e _CONDOR_SCRATCH_DIR=/scratch -e LOCKDIR=/hosthome/LOCK -e RTOS_COMMIT=${RTOS_COMMIT:-} -e FLOOR_FILL=${FLOOR_FILL:-1} -e STAGE=${STAGE:-} -w /scratch \
  rtos-recon bash /scratch/$S "$@" > run_${S%.sh}${1:+_$1}.log 2>&1 < /dev/null &  # one log per script and first argument
echo "started $S pid $!"
