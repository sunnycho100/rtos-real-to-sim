#!/bin/bash
# D3 2DGS runs on the shared AWS L40S in a CUDA devel container (sim/rnd/gs2d/post.sh, kernels for sm_89 only).
#   bash d3_docker.sh build                 -> image rnd_gs:sm89 (CPU only, no lock)            ends D3_IMAGE_READY
#   bash d3_docker.sh prep                  -> ETH3D delivery_area, MoGe-2 and AlexNet weights in ~/rnd/data (no lock)
#   STEPS=100 bash d3_docker.sh run ID F..  -> ~/rnd/ID.tar.gz; holds ~/LOCK only while the container runs
# Smoke first (RTOS rule): STEPS=100 with the card's exact flags must write a checkpoint and a held-out render.
set -x
cd ~/rnd
DATA="-v $HOME/rnd/data/eth3d:/w/eth3d -v $HOME/rnd/data/hf:/w/hf -v $HOME/rnd/data/torch:/root/.cache/torch"
# run.sh works in its cwd (/w/run) and expects ./eth3d and ./hf there
RDATA="-v $HOME/rnd/data/eth3d:/w/run/eth3d -v $HOME/rnd/data/hf:/w/run/hf -v $HOME/rnd/data/torch:/root/.cache/torch"
[ -n "${PRIOR_MODEL:-}" ] && RDATA="$RDATA -v $HOME/rnd/data/$PRIOR_MODEL:/w/run/$PRIOR_MODEL"
case $1 in
build)
  docker rm -f rndgs_build 2>/dev/null
  sed 's/TORCH_CUDA_ARCH_LIST="[^"]*"/TORCH_CUDA_ARCH_LIST="8.9"/; s/MAX_JOBS=12/MAX_JOBS=8/; s/make -j12/make -j8/' post.sh > post_sm89.sh
  docker run --name rndgs_build -v ~/rnd:/rnd nvidia/cuda:12.8.1-devel-ubuntu24.04 bash /rnd/post_sm89.sh > build_d3.log 2>&1
  rc=$?; grep -n "RND_GS_OK\|PATCHED" build_d3.log; tail -5 build_d3.log
  [ $rc -eq 0 ] && docker commit rndgs_build rnd_gs:sm89 && docker rm rndgs_build && echo D3_IMAGE_READY ;;
prep)
  mkdir -p data/eth3d data/hf data/torch
  docker run --rm $DATA -e HF_HOME=/w/hf rnd_gs:sm89 bash -c 'export PATH=/opt/gs/bin:$PATH; cd /w/eth3d
    [ -d delivery_area/images ] || for f in delivery_area_dslr_undistorted.7z delivery_area_dslr_scan_eval.7z; do
      wget -q https://www.eth3d.net/data/$f && 7z x -y $f > /dev/null && rm $f; done
    python -c "from moge.model.v2 import MoGeModel; MoGeModel.from_pretrained(\"Ruicheng/moge-2-vitl-normal\")"
    python -c "import torchvision; torchvision.models.alexnet(weights=\"DEFAULT\")"
    ls delivery_area; echo D3_PREP_DONE' ;;
sceneprep)  # card 19: another ETH3D DSLR scene into ~/rnd/data/eth3d (no GPU, no lock): sceneprep NAME
  docker run --rm $DATA rnd_gs:sm89 bash -c "cd /w/eth3d; [ -d $2/images ] || for f in $2_dslr_undistorted.7z $2_dslr_scan_eval.7z; do
      wget -q https://www.eth3d.net/data/\$f && 7z x -y \$f > /dev/null && rm \$f; done; ls $2; echo SCENE_PREP_DONE" ;;
da3prep)  # DA3 Metric-Large depth for every delivery_area image, on CPU (no GPU, no lock); own venv (numpy<2)
  mkdir -p data/da3 data/da3venv && cp da3_prior.py data/
  docker run --rm -v $HOME/rnd/data:/d -e HF_HOME=/d/hf -e UV_CACHE_DIR=/d/uvc rnd_gs:sm89 bash -c 'export PATH=/usr/local/bin:$PATH
    [ -x /d/da3venv/bin/python ] || { uv venv -q --python 3.12 /d/da3venv && uv pip install -q --python /d/da3venv/bin/python torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cpu && uv pip install -q --python /d/da3venv/bin/python "git+https://github.com/ByteDance-Seed/Depth-Anything-3.git@3d835ec1a5802d64a8b8b15f817a1ab54809bfe4"; }
    uv pip install -q --python /d/da3venv/bin/python addict  # imported by depth_anything_3, not declared
    nice /d/da3venv/bin/python /d/da3_prior.py /d/eth3d/delivery_area/images /d/da3 2>&1 | tail -3' ;;
fusefilter)  # card 13: CPU only (no GPU, no lock): filter saved depth maps, fuse, ETH3D-evaluate each arm, score
  ID=$2; V=$3; mkdir -p ff_$ID && cp fuse_filter.py ff_$ID/
  docker run --rm --cpus 4 -e OMP_NUM_THREADS=4 -v ~/rnd/ff_$ID:/w/ff -v ~/rnd/$V:/w/views:ro -v $HOME/rnd/data/eth3d:/w/eth3d:ro rnd_gs:sm89 bash -c "
    export PATH=/opt/gs/bin:/usr/local/bin:\$PATH; cd /w/ff; python fuse_filter.py selftest || exit 1
    for a in plain mv grazing; do nice python fuse_filter.py fuse \$a /w/views /w/ff > fuse_\$a.log 2>&1 || exit 1
      /opt/eth3d/ETH3DMultiViewEvaluation --reconstruction_ply_path \$a/mesh_points.ply \
        --ground_truth_mlp_path /w/eth3d/delivery_area/dslr_scan_eval/scan_alignment.mlp --tolerances 0.02,0.05 > \$a/eval.txt 2>&1
      tail -1 \$a/eval.txt; done
    python fuse_filter.py score /w/ff $ID > score.log 2>&1; tail -4 score.log; echo FF_DONE" > ff_$ID.log 2>&1
  tail -6 ff_$ID.log ;;
splatlaser)  # splat-to-laser offset of finished runs (recon's metric), GPU renders under ~/LOCK: splatlaser ID [ID...]
  shift; cp splat_laser.py recon_colab/ 2>/dev/null || { mkdir -p recon_colab && cp splat_laser.py recon_colab/; }
  until mkdir ~/LOCK 2>/dev/null; do sleep 30; done; echo "rnd splatlaser $(date)" > ~/LOCK/owner
  for ID in "$@"; do
    docker run --rm --device nvidia.com/gpu=all -v ~/rnd/work_$ID:/w/run $RDATA -v ~/rnd/recon_colab:/w/rc:ro -w /w/run rnd_gs:sm89 bash -c "
      export PATH=/opt/gs/bin:/usr/local/bin:\$PATH PYTHONPATH=/w/run/pylib; python /w/rc/splat_laser.py test && \
      python /w/rc/splat_laser.py /w/run/ex /w/run/$ID/ckpts/ckpt_6999.pt /w/run/gs_da /w/run/eth3d/delivery_area/dslr_scan_eval /w/rc /w/run/$ID/splat_laser.json" > splatlaser_$ID.log 2>&1
    tail -16 splatlaser_$ID.log
  done
  rm -f ~/LOCK/owner; rmdir ~/LOCK ;;
run)
  ID=$2; shift 2
  mkdir -p work_$ID && cp run.sh patch_trainer.py mv_geo.py depth_fuse.py score.py compare_eval.py da3_prior.py work_$ID/
  until mkdir ~/LOCK 2>/dev/null; do sleep 5; done; echo "rnd $ID $(date)" > ~/LOCK/owner
  docker run --rm --device nvidia.com/gpu=all --shm-size 16g -e RND_COMMIT=${RND_COMMIT:-} -e SCENE=${SCENE:-delivery_area} -e PRIOR_MODEL=${PRIOR_MODEL:-} -v ~/rnd/work_$ID:/w/run $RDATA -w /w/run \
    rnd_gs:sm89 bash run.sh $ID ${STEPS:-7000} "$@" > run_$ID.log 2>&1
  rm -f ~/LOCK/owner; rmdir ~/LOCK
  echo "aws g6e.2xlarge" > work_$ID/$ID/instance.txt; cp work_$ID/$ID.tar.gz . 2>/dev/null
  ls work_$ID/$ID/ckpts work_$ID/$ID/heldout 2>&1 | head; tail -30 run_$ID.log ;;
esac
