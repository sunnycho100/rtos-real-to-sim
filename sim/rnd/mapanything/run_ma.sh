#!/bin/bash
# MapAnything on the ETH3D delivery_area rig video, CHTC GPU job. Needs only uv and curl in the image (runs in manip's
# rtos_openpi_v1.sif while rnd_gs.sif rebuilds). Usage: run_ma.sh RUN_ID MAX_VIEWS COMMIT
set -x
ID=$1; NV=$2; C=$3; EXTRA=${4:-}; S=$PWD
export HF_HOME=$S/hf PYTHONUNBUFFERED=1 UV_CACHE_DIR=$S/uvc UV_PYTHON_INSTALL_DIR=$S/uvpy PATH=/usr/local/bin:$PATH
nvidia-smi --query-gpu=name,memory.total --format=csv 2>/dev/null
uv venv -q --python 3.12 $S/mv
uv pip install -q --python $S/mv/bin/python torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu128 > $S/pip.log 2>&1
uv pip install -q --python $S/mv/bin/python "git+https://github.com/facebookresearch/map-anything.git@3d10cf7a3016fc0f9bb13a071ee66c47b10be0d9" \
  scipy matplotlib py7zr >> $S/pip.log 2>&1; tail -3 $S/pip.log
mkdir -p eth3d && cd eth3d && curl -sL -O https://www.eth3d.net/data/delivery_area_rig_undistorted.7z \
  && $S/mv/bin/python -m py7zr x delivery_area_rig_undistorted.7z . && rm *.7z; ls; cd $S
$S/mv/bin/python $S/ma_poses.py $S/eth3d/delivery_area $S/$ID --max_views $NV --commit $C $EXTRA > $S/$ID.log 2>&1; tail -30 $S/$ID.log
mkdir -p $S/$ID && cp $S/$ID.log $S/pip.log $S/$ID/
uv pip freeze --python $S/mv/bin/python 2>/dev/null > $S/$ID/pip_freeze.txt; sha256sum $S/$ID/pip_freeze.txt | cut -c1-16 > $S/$ID/pip_freeze.sha
tar czf $ID.tar.gz $ID; ls -la $ID.tar.gz
