#!/bin/bash
# rnd 2DGS run on ETH3D delivery_area inside rnd_gs.sif (CHTC GPU job). Usage: run.sh RUN_ID STEPS [TRAINER FLAGS...]
# Downloads the scene, trains gsplat 2DGS at 1/3 resolution on ETH3D poses (test_every=8), fuses median depth into a
# 1 cm TSDF, scores geometry with the ETH3D evaluator and appearance with the sealed compare_eval scores().
# Output: RUN_ID.tar.gz (metrics.json, evidence/, logs, eval txt).
set -x
ID=$1; N=$2; shift 2; K=$((N-1)); S=$PWD
export HF_HOME=$S/hf PYTHONUNBUFFERED=1
nvidia-smi --query-gpu=name,memory.total --format=csv
mkdir -p eth3d && cd eth3d
for f in delivery_area_dslr_undistorted.7z delivery_area_dslr_scan_eval.7z; do wget -q https://www.eth3d.net/data/$f && 7z x -y $f > /dev/null && rm $f; done
D=$S/eth3d/delivery_area; G=$S/gs_da; W=$S/$ID
mkdir -p $G/sparse $W $G/images_3_png/dslr_images_undistorted
ln -s $D/dslr_calibration_undistorted $G/sparse/0; ln -s $D/images $G/images
cp -r $GSPLAT_EXAMPLES $S/ex && python $S/patch_trainer.py $S/ex
cd $S/ex
t=$(date +%s)
python simple_trainer_2dgs_prior.py --data_dir $G --data_factor 3 --result_dir $W --no-normalize_world_space \
  --disable_viewer --max_steps $N --eval_steps $N --save_steps $N "$@" > $W/train.log 2>&1
echo $(( $(date +%s) - t )) > $W/train_seconds.txt
grep -v "it/s\]" $W/train.log | tail -20
python $S/depth_fuse.py $S/ex $W/ckpts/ckpt_$K.pt $G $W 0.01 > $W/fuse.log 2>&1; tail -5 $W/fuse.log
$ETH3D_EVAL --reconstruction_ply_path $W/mesh_points.ply --ground_truth_mlp_path $D/dslr_scan_eval/scan_alignment.mlp \
  --tolerances 0.02,0.05 > $W/eval_mesh_points.txt 2>&1; tail -4 $W/eval_mesh_points.txt
python $S/score.py $W $ID $S > $W/score.log 2>&1; cat $W/score.log
cd $S && tar czf $ID.tar.gz $ID/metrics.json $ID/evidence $ID/*.log $ID/eval_mesh_points.txt $ID/depth_selfcheck.json \
  $ID/train_seconds.txt $ID/cfg.json $ID/stats $ID/prior_check.json 2>/dev/null; ls -la $ID.tar.gz
