#!/bin/bash
# SmolVLA (lerobot/smolvla_libero, Apache-2.0) on LIBERO through lerobot-eval, inside rnd_gs.sif on a CHTC GPU.
# Usage: run_smolvla.sh RUN_ID TASK_IDS N_EPISODES   e.g. run_smolvla.sh <id> "[0,1]" 10
set -x
export PATH=/usr/local/bin:$PATH
ID=$1; TIDS=$2; N=$3; S=$PWD
export HF_HOME=$S/hf UV_CACHE_DIR=$S/uvc UV_PYTHON_INSTALL_DIR=$S/uvpy PYTHONUNBUFFERED=1
# OSMesa (CPU rendering): robosuite's EGL path parses CUDA_VISIBLE_DEVICES as an integer, and CHTC sets it to a GPU UUID
# (try 3 crashed there); remapping to an index could pick a GPU this job was not given. Recorded in versions.txt.
export MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa
mkdir -p $S/$ID && nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader | tee $S/$ID/gpu.txt
uv venv -q --python 3.12 $S/lv && uv pip install -q --python $S/lv/bin/python "lerobot[libero,smolvla]==0.7.0" > $S/pip.log 2>&1; tail -3 $S/pip.log
# peak GPU memory of the whole job (policy plus MuJoCo EGL), sampled every second
( while true; do nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits; sleep 1; done ) > $S/vram.txt &
SAMPLER=$!
t=$(date +%s)
$S/lv/bin/lerobot-eval --policy.path=lerobot/smolvla_libero --env.type=libero --env.task=libero_spatial \
  --env.task_ids="$TIDS" --eval.batch_size=1 --eval.n_episodes=$N --env.max_parallel_tasks=1 \
  --rename_map='{"observation.images.image": "observation.images.camera1", "observation.images.image2": "observation.images.camera2"}' \
  --output_dir=$S/$ID/eval > $S/eval.log 2>&1
echo $(( $(date +%s) - t )) > $S/eval_seconds.txt
kill $SAMPLER
tail -20 $S/eval.log
mkdir -p $S/$ID && cp $S/eval.log $S/pip.log $S/vram.txt $S/eval_seconds.txt $S/$ID/
{ echo "MUJOCO_GL=$MUJOCO_GL"; uv pip list --python $S/lv/bin/python 2>/dev/null | grep -i -E "^lerobot|^torch |^mujoco|^hf-libero|^robosuite" ; } > $S/$ID/versions.txt
uv pip freeze --python $S/lv/bin/python 2>/dev/null > $S/$ID/pip_freeze.txt; sha256sum $S/$ID/pip_freeze.txt | cut -c1-16 > $S/$ID/pip_freeze.sha
tar czf $ID.tar.gz $ID; ls -la $ID.tar.gz
