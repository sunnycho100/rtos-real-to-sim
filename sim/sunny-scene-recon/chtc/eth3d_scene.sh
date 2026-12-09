#!/bin/bash
# A full twin of one ETH3D high-res training scene with the frozen recipe (card 20261208-19): recon.sh with every 8th
# photo held out of PatchMatch (HOLDOUT=8), TSDF 2 cm, the collider's floor filled by floor_fill.py with card 11's
# settings (2 cm vertex raster, REACH=blind, STEP_GUARD=signed, plane), 3DGRUT 3DGUT MCMC with the 3M cap (cards 07
# and 12), NuRec pack, checks against the laser, twin_pack.py da. Inside the rtos-recon image on the AWS box (aws_run.sh),
# GPU lock around the GPU stages only. Usage: [STAGE=geometry] [FLOOR_FILL=0] eth3d_scene.sh EXP_ID SCENE   -> <SCENE>_v0.tar
set -x
EXP=$1; SCENE=$2
S=$_CONDOR_SCRATCH_DIR; export HOME=$S UV_PYTHON_INSTALL_DIR=/opt/uv-python TORCH_CUDA_ARCH_LIST=8.9 MPLBACKEND=Agg
CODE=$S/code_$SCENE; D=$S/eth3d/$SCENE; CAP=$S/cap/$SCENE; O=$CAP/out/v0; PY=/opt/o3d19/bin/python
mkdir -p $CODE $CAP && tar xzf code.tgz -C $CODE
HELD=0
lock() { [ -n "${LOCKDIR:-}" ] || return 0; until mkdir $LOCKDIR 2>/dev/null; do sleep 60; done; HELD=1; echo "recon $EXP $1" > $LOCKDIR/owner; }
unlock() { [ "$HELD" = 1 ] || return 0; rm -f $LOCKDIR/owner; rmdir $LOCKDIR; HELD=0; }
trap unlock EXIT

[ -d $D/dslr_scan_eval ] || { mkdir -p $S/eth3d && (cd $S/eth3d && for f in ${SCENE}_dslr_undistorted ${SCENE}_dslr_scan_eval; do
  wget -q https://www.eth3d.net/data/$f.7z && 7z x -y $f.7z > /dev/null && rm $f.7z; done); }
[ -d $CAP/images ] || cp -r $D/images $CAP/images
ls $D $CAP/images | head

# 1. geometry (training photos only), then the frozen floor fill
export GRUT_DIR=$S/3dgrut SCAN_DIR=$D/dslr_scan_eval HOLDOUT=8
[ -d $S/3dgrut ] || { mkdir -p $S/3dgrut && tar -C /opt/3dgrut --exclude=.venv -cf - . | tar -C $S/3dgrut -xf -; }
if [ ! -f $O/collider_poisson.ply ]; then
  lock geometry
  STOP_AFTER=tsdf bash $CODE/recon.sh $CAP v0 $D/dslr_calibration_undistorted 2>&1 | tail -40
  unlock
  mv $O/collider.ply $O/collider_poisson.ply
fi
if [ "${FLOOR_FILL:-1}" = 1 ]; then
( . /opt/3dgrut/.venv/bin/activate && export PYTHONPATH=$S/pyextra:$CODE && cd $CODE && \
  python twin_pack.py level $O/tsdf/tsdf_mesh.ply $D/dslr_calibration_undistorted $O/T.json && \
  RASTER=vertex FILL_CELL=0.02 REACH=blind STEP_GUARD=signed FILL_MODE=plane python floor_fill.py $O/tsdf/tsdf_mesh.ply \
    $D/dslr_calibration_undistorted/images.txt $O/T.json $O/collider.ply $O/fill_report.json )
else
  cp $O/tsdf/tsdf_mesh.ply $O/collider.ply; rm -f $O/fill_report.json  # measured floor only (FLOOR_FILL=0: card 19's fallback)
fi
(cd $CODE && $PY -c "
import numpy as np, score_robot as sr
p = sr.load_points('$O/collider.ply', 0.01).astype(np.float32)
f = open('$O/collider_points.ply', 'wb'); f.write(f'ply\nformat binary_little_endian 1.0\nelement vertex {len(p)}\nproperty float x\nproperty float y\nproperty float z\nend_header\n'.encode()); f.write(p.tobytes())")
/opt/eth3d/ETH3DMultiViewEvaluation --reconstruction_ply_path $O/collider_points.ply --ground_truth_mlp_path $D/dslr_scan_eval/scan_alignment.mlp \
  --tolerances 0.02,0.05 > $O/eval_collider.txt 2>&1; tail -3 $O/eval_collider.txt
( . /opt/3dgrut/.venv/bin/activate && export PYTHONPATH=$S/pyextra:$CODE && cd $CODE && \
  python twin_pack.py floor $O/collider.ply $D/dslr_calibration_undistorted $D/dslr_scan_eval $O/floor.json )  # floor bars, before the splat
[ "${STAGE:-}" = geometry ] && { echo GEOMETRY_DONE; exit 0; }  # CPU only once PatchMatch is done: run without the GPU lock

# 2. splat (3M cap), pack with the filled collider, checks
lock grut
GRUT_EXTRA="strategy.add.max_n_gaussians=3000000" bash $CODE/recon.sh $CAP v0 $D/dslr_calibration_undistorted 2>&1 | tail -40
unlock

# 3. twin package
FILL=floor_fill.py; [ -f $O/fill_report.json ] && export FILL_REPORT=$O/fill_report.json || FILL=""
. /opt/3dgrut/.venv/bin/activate && export PYTHONPATH=$S/3dgrut:$O/pyextra:$S/pyextra
SCENE=$SCENE GRUT_DESC="3DGRUT bb203b1, 3DGUT MCMC, 3M cap, 30k steps, NuRec export with --no-transform --no-cameras" \
COLLIDER_METHOD="PatchMatch geometric depth (3200 px, training photos only), TSDF 2 cm (Open3D 0.19)${FILL:+, floor filled from the measured floor (floor_fill.py, 2 cm vertex raster, REACH=blind, STEP_GUARD=signed, plane)}" \
  python $CODE/twin_pack.py da $O/collider.ply $D/dslr_calibration_undistorted $D/dslr_scan_eval $O/splat.usdz \
  $O/svc.json $O/frame.json $O/heldout $O/art $O/twin $O/exp/$EXP
cp $O/fill_report*.json $O/eval_*.txt $O/timing.txt $O/svc.json $O/frame.json $O/art/eval/ 2>/dev/null
cp $O/fill_report.json $O/eval_*.txt $O/exp/$EXP/ 2>/dev/null
cd $S && tar cf ${SCENE}_v0.tar -C $CAP/out v0/art v0/twin v0/exp ${FILL:+v0/fill_report.json} v0/timing.txt && ls -la ${SCENE}_v0.tar && echo SCENE_DONE
