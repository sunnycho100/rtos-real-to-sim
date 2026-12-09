#!/bin/bash
# rnd 2DGS run on ETH3D delivery_area inside rnd_gs.sif (CHTC GPU job). Usage: run.sh RUN_ID STEPS [TRAINER FLAGS...]
# Downloads the scene, trains gsplat 2DGS at 1/3 resolution on ETH3D poses (test_every=8), fuses median depth into a
# 1 cm TSDF, scores geometry with the ETH3D evaluator and appearance with the sealed compare_eval scores().
# Output: RUN_ID.tar.gz (metrics.json, evidence/, logs, eval txt).
set -x
export PATH=/opt/gs/bin:/usr/local/bin:$PATH ETH3D_EVAL=/opt/eth3d/ETH3DMultiViewEvaluation GSPLAT_EXAMPLES=/opt/gsplat/examples UV_PYTHON_INSTALL_DIR=/opt/uv-python  # the image has no %environment (sandbox build)
ID=$1; N=$2; shift 2; K=$((N-1)); S=$PWD; SCENE=${SCENE:-delivery_area}  # card 19: another ETH3D DSLR scene
export HF_HOME=$S/hf PYTHONUNBUFFERED=1
nvidia-smi --query-gpu=name,memory.total --format=csv
mkdir -p eth3d && cd eth3d  # skipped when the data is already there (d3_docker.sh prep mounts it)
[ -d $SCENE/images ] || for f in ${SCENE}_dslr_undistorted.7z ${SCENE}_dslr_scan_eval.7z; do wget -q https://www.eth3d.net/data/$f && 7z x -y $f > /dev/null && rm $f; done
cd $S
D=$S/eth3d/$SCENE; G=$S/gs_da; W=$S/$ID
mkdir -p $G/sparse $W $G/images_3_png/dslr_images_undistorted
ln -s $D/dslr_calibration_undistorted $G/sparse/0; ln -s $D/images $G/images
# the Parser insists on images_3; pointing it at the JPEGs makes it resize the originals into images_3_png (frozen gs2d_run.sh did the same)
ln -s $D/images $G/images_3
# gsplat 512d366 wants the official COLMAP bindings (pycolmap>=3.10); images built before this fix carry the old
# rmbrualla fork, which fails on numpy 2 (np.uint64(-1)). The official wheel is self-contained.
uv pip install -q --no-deps --target $S/pylib "pycolmap>=3.10.0" && export PYTHONPATH=$S/pylib:${PYTHONPATH:-}
python -c "import pycolmap; print('pycolmap', pycolmap.__version__)"
cp -r $GSPLAT_EXAMPLES $S/ex && python $S/patch_trainer.py $S/ex
uv pip freeze --python /opt/gs/bin/python 2>/dev/null > $W/pip_freeze.txt; sha256sum $W/pip_freeze.txt | cut -c1-16 > $W/pip_freeze.sha
# Optional second prior (card 12): DA3 Metric-Large depth precomputed in its own venv (it pins numpy<2), read via --prior_dir
EXTRA=()
if [ "${PRIOR_MODEL:-}" = da3 ] && ls $S/da3/*.npz > /dev/null 2>&1; then
  EXTRA=(--prior_dir $S/da3)  # precomputed outside the job (d3_docker.sh da3prep)
elif [ "${PRIOR_MODEL:-}" = da3 ]; then
  uv venv -q --python 3.12 $S/da3v && uv pip install -q --python $S/da3v/bin/python torch==2.9.1 torchvision==0.24.1 \
    --index-url https://download.pytorch.org/whl/cu128 > $W/da3_pip.log 2>&1
  uv pip install -q --python $S/da3v/bin/python "git+https://github.com/ByteDance-Seed/Depth-Anything-3.git@3d835ec1a5802d64a8b8b15f817a1ab54809bfe4" addict >> $W/da3_pip.log 2>&1
  $S/da3v/bin/python $S/da3_prior.py $D/images $S/da3 > $W/da3_prior.log 2>&1; tail -2 $W/da3_prior.log
  EXTRA=(--prior_dir $S/da3)
fi
cd $S/ex
t=$(date +%s)
python simple_trainer_2dgs_prior.py --data_dir $G --data_factor 3 --result_dir $W --no-normalize_world_space \
  --disable_viewer --max_steps $N --eval_steps $N --save_steps $N "$@" "${EXTRA[@]}" > $W/train.log 2>&1
echo $(( $(date +%s) - t )) > $W/train_seconds.txt
grep -v "it/s\]" $W/train.log | tail -20
python $S/depth_fuse.py $S/ex $W/ckpts/ckpt_$K.pt $G $W 0.01 > $W/fuse.log 2>&1; tail -5 $W/fuse.log
$ETH3D_EVAL --reconstruction_ply_path $W/mesh_points.ply --ground_truth_mlp_path $D/dslr_scan_eval/scan_alignment.mlp \
  --tolerances 0.02,0.05 > $W/eval_mesh_points.txt 2>&1; tail -4 $W/eval_mesh_points.txt
python $S/score.py $W $ID $S > $W/score.log 2>&1; cat $W/score.log
cd $S && tar czf $ID.tar.gz $ID/metrics.json $ID/evidence $ID/*.log $ID/eval_mesh_points.txt $ID/depth_selfcheck.json \
  $ID/train_seconds.txt $ID/cfg.json $ID/stats $ID/prior_check.json $ID/pip_freeze.* $ID/da3_*.log 2>/dev/null; ls -la $ID.tar.gz
