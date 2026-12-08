#!/bin/bash
# R2 scoring half, inside rtos_recon.sif: heldout_gap.py on the native held-out renders and the Isaac renders.
# Usage: r2_score.sh RUN -> gap_RUN.tar.gz
set -x
RUN=$1; export HOME=$_CONDOR_SCRATCH_DIR UV_PYTHON_INSTALL_DIR=/opt/uv-python
mkdir -p code && tar xzf code.tgz -C code && tar xzf isaac_$RUN.tar.gz && tar xzf heldout.tar.gz
. /opt/3dgrut/.venv/bin/activate
python code/heldout_gap.py heldout isaac_$RUN gap_$RUN gap_$RUN/metrics.json
cp isaac_$RUN/isaac_render.json isaac_$RUN/*.png gap_$RUN/ 2>/dev/null
tar czf gap_$RUN.tar.gz gap_$RUN
