#!/bin/bash
# X-VLA (2toINF/X-VLA-Libero, Apache-2.0) on LIBERO inside the rtos_openpi image: X-VLA's deploy.py server in its own
# Python 3.10 venv, and policies/xvla_eval.py (X-VLA's own libero_client.py, unchanged) in the image's LIBERO python.
# usage: xvla_job.sh <run_id> <suite> <task_ids comma> <trials per task>      Output: the run folder.
set -u
export PATH=/usr/local/bin:$PATH  # uv lives here in the image; rnd run_smolvla.sh sets it too
RUN=$1; SUITE=$2; TASKS=$3; TRIALS=$4
XVLA_COMMIT=e43cebae92628eb667f4c8b273bffd85e0127c0f   # github 2toinf/X-VLA, 2026-12-08
CKPT_REV=129e71460678b7236cee6fc9707f09d9fa0c3590      # huggingface 2toINF/X-VLA-Libero
T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
export HOME=$PWD HF_HOME=$PWD/hf UV_CACHE_DIR=$PWD/uvc UV_PYTHON_INSTALL_DIR=$PWD/uvpy PYTHONUNBUFFERED=1
mkdir -p $RUN
if [ -d /.singularity.d/libs ]; then  # as libero_job.sh: hide the host's glvnd front ends, keep its NVIDIA libraries
  mkdir -p $HOME/hostlibs
  for f in /.singularity.d/libs/*; do case $(basename $f) in libGL.so*|libGLX.so*|libEGL.so*|libGLdispatch.so*|libOpenGL.so*|libGLES*) ;; *) ln -sf $f $HOME/hostlibs/ ;; esac; done
  export LD_LIBRARY_PATH=$HOME/hostlibs:$(echo ${LD_LIBRARY_PATH:-} | tr ':' '\n' | grep -v '^/.singularity.d/libs$' | paste -sd: -)
fi
/opt/openpi/.venv/bin/python gpumem.py $RUN &
VR=$!
sleep 2; cat $RUN/gpu.txt
echo "$(date -u +%FT%TZ) start on $(hostname), $(cat $RUN/gpu.txt), $(ls $RUN/trials 2>/dev/null | wc -l) trials already done" >> $RUN/attempts.log
stamp "x-vla repo and server venv"
git clone -q https://github.com/2toinf/X-VLA.git xvla && git -C xvla checkout -q $XVLA_COMMIT || exit 20
uv venv -q --python 3.10 xv && uv pip install -q --python xv/bin/python torch==2.7.1 --index-url https://download.pytorch.org/whl/cu128 \
  && uv pip install -q --python xv/bin/python -r xvla/requirements.txt huggingface_hub > pip.log 2>&1 || { tail -20 pip.log; exit 21; }
xv/bin/python -c "import torch; assert torch.cuda.is_available(), 'no cuda'; print(torch.__version__, torch.cuda.get_device_name(0))" || exit 22
xv/bin/python -c "from huggingface_hub import snapshot_download as s; print(s('2toINF/X-VLA-Libero', revision='$CKPT_REV', local_dir='ckpt'))" || exit 23
stamp "start policy server"
(cd xvla && ../xv/bin/python -m deploy --model_path $HOME/ckpt --port 8000 --output_dir $HOME/$RUN/server > $HOME/$RUN/server.log 2>&1) &
SRV=$!
for i in $(seq 1 360); do nc -z localhost 8000 && break; kill -0 $SRV 2>/dev/null || { stamp "server exited"; tail -30 $RUN/server.log; break; }; sleep 5; done
stamp "server up"
# client deps X-VLA's client imports (json_numpy; torch and torchvision only imported) and opencv for harness/contact_sheet.py
# the image's LIBERO venv has no pip, so uv installs into pydeps; the import check fails the job before the eval
LP=/opt/libero-venv/bin/python
$LP -c "import json_numpy" 2>/dev/null || uv pip install -q --python $LP --target pydeps --no-deps json_numpy==2.1.0
$LP -c "import torchvision" 2>/dev/null || uv pip install -q --python $LP --target pydeps --no-deps \
  torch==1.11.0+cpu torchvision==0.12.0+cpu --find-links https://download.pytorch.org/whl/torch_stable.html
$LP -c "import cv2" 2>/dev/null || uv pip install -q --python $LP --target pydeps --no-deps opencv-python-headless==4.10.0.84
PYTHONPATH=$HOME/pydeps $LP -c "import json_numpy, torchvision, cv2" || exit 24
CUDA_VISIBLE_DEVICES=0 MUJOCO_EGL_DEVICE_ID=0 \
  PYTHONPATH=$HOME/pydeps:$HOME/xvla/evaluation/libero:/opt/openpi/packages/openpi-client/src:/opt/openpi/third_party/libero:/opt/openpi/examples/libero \
  /opt/libero-venv/bin/python xvla_eval.py $RUN --suite $SUITE --tasks $TASKS --trials $TRIALS > $RUN/client.log 2>&1
rc=$?; stamp "client exit $rc"; tail -5 $RUN/client.log
cp pip.log $RUN/ 2>/dev/null; xv/bin/python -m pip freeze > $RUN/server_freeze.txt 2>/dev/null
kill $SRV $VR 2>/dev/null
[ -s $RUN/metrics.json ] || rc=3
exit $rc
