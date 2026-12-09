#!/bin/bash
# SmolVLA (lerobot/smolvla_libero, Apache-2.0) on LIBERO through lerobot-eval 0.7.0 (rnd's recipe, sim/rnd/smolvla_libero),
# wrapped by policies/smolvla_eval.py for a forward timer and RTOS run outputs.
# usage: smolvla_job.sh <run_id> <task_ids as [0,1,...]> <episodes per task>      Output: the run folder.
set -u
export PATH=/usr/local/bin:$PATH  # uv lives here in the image; rnd run_smolvla.sh sets it too
RUN=$1; TIDS=$2; N=$3
T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
export HOME=$PWD HF_HOME=$PWD/hf UV_CACHE_DIR=$PWD/uvc UV_PYTHON_INSTALL_DIR=$PWD/uvpy PYTHONUNBUFFERED=1
# OSMesa as rnd: robosuite's EGL path parses CUDA_VISIBLE_DEVICES as an integer and CHTC sets a GPU UUID
export MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa
mkdir -p $RUN
/opt/openpi/.venv/bin/python gpumem.py $RUN &
VR=$!
sleep 2; cat $RUN/gpu.txt
stamp "lerobot venv"
uv venv -q --python 3.12 lv && uv pip install -q --python lv/bin/python "lerobot[libero,smolvla]==0.7.0" opencv-python-headless > pip.log 2>&1 \
  || { tail -20 pip.log; exit 21; }
# P56: torch 2.15 needs a CUDA 13 driver and falls back to the CPU without one
lv/bin/python -c "import torch; assert torch.cuda.is_available(), 'no cuda'; print(torch.__version__, torch.cuda.get_device_name(0))" || exit 22
stamp "eval"
lv/bin/python smolvla_eval.py $RUN --policy.path=lerobot/smolvla_libero --env.type=libero --env.task=libero_spatial \
  --env.task_ids="$TIDS" --eval.batch_size=1 --eval.n_episodes=$N --env.max_parallel_tasks=1 \
  --rename_map='{"observation.images.image": "observation.images.camera1", "observation.images.image2": "observation.images.camera2"}' \
  --output_dir=$HOME/eval > $RUN/eval.log 2>&1
rc=$?; stamp "eval exit $rc"; tail -5 $RUN/eval.log
cp pip.log eval/eval_info.json $RUN/ 2>/dev/null; uv pip freeze --python lv/bin/python > $RUN/pip_freeze.txt 2>/dev/null
kill $VR 2>/dev/null
[ -s $RUN/metrics.json ] || rc=3
exit $rc
