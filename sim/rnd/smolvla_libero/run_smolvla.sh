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
mkdir -p $S/$ID
uv venv -q --python 3.12 $S/lv && uv pip install -q --python $S/lv/bin/python "lerobot[libero,smolvla]==0.7.0" nvidia-ml-py > $S/pip.log 2>&1; tail -3 $S/pip.log
# run 1 fell back to CPU: torch 2.15 ships CUDA 13.2 and the node's driver was 12.8 (job_smolvla.sub now asks for 13.x);
# the image has no nvidia-smi, so GPU name and memory come from NVML; stop here rather than benchmark on the CPU again
$S/lv/bin/python -c "import torch,pynvml as n; assert torch.cuda.is_available(); n.nvmlInit(); h=n.nvmlDeviceGetHandleByIndex(0); print(n.nvmlDeviceGetName(h), n.nvmlDeviceGetMemoryInfo(h).total//2**20, n.nvmlSystemGetDriverVersion(), sep=', ')" | tee $S/$ID/gpu.txt
[ -s $S/$ID/gpu.txt ] || { echo NO_CUDA; exit 1; }
# peak GPU memory of the whole job (MiB used on this GPU), sampled every second
$S/lv/bin/python -c "
import time,pynvml as n; n.nvmlInit(); h=n.nvmlDeviceGetHandleByIndex(0)
while True: print(n.nvmlDeviceGetMemoryInfo(h).used//2**20, flush=True); time.sleep(1)" > $S/vram.txt &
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
