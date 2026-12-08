#!/bin/bash
# Inside the interactive build job: build rtos_openpi.sif, smoke-test both venvs, move it to staging as rtos_openpi_<V>.sif.
set -e
V=${1:-v1}
mkdir -p atmp acache && export APPTAINER_TMPDIR=$PWD/atmp APPTAINER_CACHEDIR=$PWD/acache
t0=$(date +%s)
apptainer build rtos_openpi.sif openpi.def > build.out 2>&1 || { tail -60 build.out; exit 1; }
echo "[build] $(( $(date +%s) - t0 ))s"; ls -la rtos_openpi.sif
apptainer exec rtos_openpi.sif /opt/openpi/.venv/bin/python -c "import openpi, jax; print('[build] server ok', jax.__version__)"
apptainer exec --env PYTHONPATH=/opt/openpi/packages/openpi-client/src:/opt/openpi/third_party/libero rtos_openpi.sif \
  /opt/libero-venv/bin/python -c "from libero.libero import benchmark; import robosuite, openpi_client; print('[build] client ok', robosuite.__version__)"
mkdir -p /staging/s/$(id -un)/rtos && mv rtos_openpi.sif /staging/s/$(id -un)/rtos/rtos_openpi_$V.sif && ls -la /staging/s/$(id -un)/rtos/
