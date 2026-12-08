#!/bin/bash
# MapAnything on the ETH3D delivery_area rig video inside rnd_gs.sif (CHTC GPU job). Usage: run_ma.sh RUN_ID MAX_VIEWS COMMIT
set -x
ID=$1; NV=$2; C=$3; S=$PWD
export HF_HOME=$S/hf PYTHONUNBUFFERED=1 UV_CACHE_DIR=$S/uvc
nvidia-smi --query-gpu=name,memory.total --format=csv
uv venv -q --system-site-packages --python /opt/gs/bin/python $S/mv
uv pip install -q --python $S/mv/bin/python "git+https://github.com/facebookresearch/map-anything.git@3d10cf7a3016fc0f9bb13a071ee66c47b10be0d9" > $S/pip.log 2>&1; tail -3 $S/pip.log
mkdir -p eth3d && cd eth3d && wget -q https://www.eth3d.net/data/delivery_area_rig_undistorted.7z && 7z x -y delivery_area_rig_undistorted.7z > /dev/null && rm *.7z; cd $S
$S/mv/bin/python $S/ma_poses.py $S/eth3d/delivery_area $S/$ID --max_views $NV --commit $C > $S/$ID.log 2>&1; tail -30 $S/$ID.log
mkdir -p $S/$ID && cp $S/$ID.log $S/pip.log $S/$ID/
tar czf $ID.tar.gz $ID; ls -la $ID.tar.gz
