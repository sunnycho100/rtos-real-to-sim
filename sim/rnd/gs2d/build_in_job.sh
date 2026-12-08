#!/bin/bash
# Inside the interactive CHTC build job: build rnd_gs.sif, smoke-test it, move it to staging.
set -e
mkdir -p atmp acache && export APPTAINER_TMPDIR=$PWD/atmp APPTAINER_CACHEDIR=$PWD/acache
t0=$(date +%s)
apptainer build rnd_gs.sif rnd_gs.def > build.log 2>&1 || { tail -60 build.log; exit 1; }
echo "[build] $(( $(date +%s) - t0 ))s"; grep -n "RND_GS_OK\|PATCHED" build.log
apptainer exec rnd_gs.sif python -c "import gsplat, moge, open3d; print('[build] ok', gsplat.__version__)"
mv rnd_gs.sif /staging/s/$(id -un)/rtos/rnd_gs.sif && ls -la /staging/s/$(id -un)/rtos/
