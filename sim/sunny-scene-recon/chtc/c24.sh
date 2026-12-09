#!/bin/bash
# card 20261208-24: a second courtyard cap-3M seed (seed_initialization 7, card 20 ran the default 42), everything else as
# card 20's grut stage (recon.sh: 3DGUT MCMC, 3M cap, 30k steps, 1/3 resolution), scored with card 20's code
# (code_courtyard: grut_heldout.py, sealed splat_vs_collider.py) on the same 5 held-out views and collider. Via aws_run.sh;
# GPU lock around training and scoring. Writes cap/courtyard/out/v0/s2/{heldout_metrics.json,svc.json,ckpt}.
set -x
EXP=20261208-24-courtyard-cap3m-seed2; SCENE=courtyard
S=$_CONDOR_SCRATCH_DIR; export HOME=$S UV_PYTHON_INSTALL_DIR=/opt/uv-python TORCH_CUDA_ARCH_LIST=8.9 MPLBACKEND=Agg
CODE=$S/code_$SCENE; D=$S/eth3d/$SCENE; CAP=$S/cap/$SCENE; O=$CAP/out/v0; W=$O/s2; mkdir -p $W
HELD=0
lock() { until mkdir $LOCKDIR 2>/dev/null; do sleep 20; done; HELD=1; echo "recon $EXP $1" > $LOCKDIR/owner; }
unlock() { [ "$HELD" = 1 ] || return 0; rm -f $LOCKDIR/owner; rmdir $LOCKDIR; HELD=0; }
trap unlock EXIT
. /opt/3dgrut/.venv/bin/activate; export PYTHONPATH=$S/3dgrut:$O/pyextra; cd $S/3dgrut
lock "seed 2 train and score, about 40 min"
t=$(date +%s)
python train.py --config-name apps/colmap_3dgut_mcmc.yaml path=$CAP out_dir=$W/grut experiment_name=v0 \
  dataset.downsample_factor=3 dataset.load_exif=false n_iterations=30000 num_workers=8 \
  "checkpoint.iterations=[30000]" export_usd.enabled=false strategy.add.max_n_gaussians=3000000 seed_initialization=7 \
  2>&1 | grep -a -v "it/s\]" | tail -15
echo "TIME grut $(( $(date +%s) - t ))"
CKPT=$(ls -t $W/grut/v0/*/ckpt_last.pt | head -1); echo "CKPT $CKPT"
python $CODE/grut_heldout.py $CKPT $W/heldout $W/heldout_metrics.json 2>&1 | tail -8   # every view, not only the last
python $CODE/splat_vs_collider.py $CKPT $O/collider.ply $W/svc.json $O/fused.ply $D/dslr_scan_eval 2>&1 | tail -3
unlock
cat $W/heldout_metrics.json && echo C24_DONE
