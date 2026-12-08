#!/bin/bash
# MuJoCo trials on a CHTC CPU node (no GPU): software rendering through OSMesa in the rtos_openpi image.
# usage: mujoco_job.sh <run_id> <script, e.g. run_lift.py> <script args...>
# Input code_<run_id>.tar.gz: sim/manip (task files, predicates, controllers, runners) as a repo-shaped tree.
# Output: out_<run_id>.tar.gz with experiments/manip/<run_id>/ and evidence/<run_id>/ (videos, trajectories).
set -u
RUN=$1; SCRIPT=$2; shift 2
export HOME=$PWD MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa RTOS_ARTIFACTS=$PWD/art UV_CACHE_DIR=$PWD/uvcache
tar -xzf code_$RUN.tar.gz && rm code_$RUN.tar.gz
export RTOS_COMMIT=$(cat COMMIT) RTOS_DIRTY=$(cat DIRTY)
# the image ships cpython 3.11 in read-only /opt/uv-python, so nothing is downloaded or written there
uv venv -q --python 3.11 venv && VIRTUAL_ENV=$PWD/venv uv pip install -q mujoco==3.14.0 numpy pillow opencv-python-headless python-dotenv || exit 20
venv/bin/python sim/manip/$SCRIPT experiments/manip/$RUN "$@" > run.log 2>&1
rc=$?; tail -25 run.log
cp run.log experiments/manip/$RUN/run.log
tar czf out_$RUN.tar.gz experiments/manip/$RUN art/evidence/$RUN
[ -s experiments/manip/$RUN/metrics.json ] || rc=3
exit $rc
