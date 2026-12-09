#!/bin/bash
# card 20: rerun the pack, checks and twin package on the trained checkpoint. The first pack stopped in the NuRec export:
# the 4 courtyard cameras share one image folder, so 3DGRUT names them alike and writes them to one USD prim. Export
# without camera prims (--no-cameras; frame_check, grut_collider and twin_pack read only the volume and meshes), then the
# rest as eth3d_scene.sh runs it with FLOOR_FILL=0, from the code it already unpacked (code_courtyard). Via aws_run.sh.
set -x
EXP=20261208-20-courtyard-cap3m; SCENE=courtyard
S=$_CONDOR_SCRATCH_DIR; export HOME=$S UV_PYTHON_INSTALL_DIR=/opt/uv-python TORCH_CUDA_ARCH_LIST=8.9 MPLBACKEND=Agg
CODE=$S/code_$SCENE; D=$S/eth3d/$SCENE; CAP=$S/cap/$SCENE; O=$CAP/out/v0
export GRUT_DIR=$S/3dgrut SCAN_DIR=$D/dslr_scan_eval HOLDOUT=8
HELD=0
lock() { until mkdir $LOCKDIR 2>/dev/null; do sleep 20; done; HELD=1; echo "recon $EXP $1" > $LOCKDIR/owner; }
unlock() { [ "$HELD" = 1 ] || return 0; rm -f $LOCKDIR/owner; rmdir $LOCKDIR; HELD=0; }
trap unlock EXIT

lock "pack rerun, about 15 min"
CKPT=$(ls -t $O/grut/v0/*/ckpt_last.pt | head -1)
rm -f $O/splat_nurec.usdz $O/splat.usdz $O/checks.json
( . /opt/3dgrut/.venv/bin/activate && export PYTHONPATH=$GRUT_DIR:$O/pyextra && cd $GRUT_DIR && \
  python -m threedgrut.export.scripts.export_usd -c $CKPT -o $O/splat_nurec.usdz --format nurec --no-transform --no-cameras 2>&1 | tail -3 && \
  python $CODE/grut_collider.py $O/splat_nurec.usdz $O/collider.ply $O/collider_usdframe.ply && \
  python -m threedgrut.export.scripts.add_mesh_to_usdz --input_usdz $O/splat_nurec.usdz \
    --output_usdz $O/splat.usdz --mesh_ply $O/collider_usdframe.ply --set_collision --set_invisible )
[ -f $O/splat.usdz ] || { echo PACK_FAIL; exit 1; }
GRUT_EXTRA="strategy.add.max_n_gaussians=3000000" bash $CODE/recon.sh $CAP v0 $D/dslr_calibration_undistorted 2>&1 | tail -40
unlock

. /opt/3dgrut/.venv/bin/activate && export PYTHONPATH=$S/3dgrut:$O/pyextra:$S/pyextra
SCENE=$SCENE GRUT_DESC="3DGRUT bb203b1, 3DGUT MCMC, 3M cap, 30k steps, NuRec export with --no-transform --no-cameras" \
COLLIDER_METHOD="PatchMatch geometric depth (3200 px, training photos only), TSDF 2 cm (Open3D 0.19)" \
  python $CODE/twin_pack.py da $O/collider.ply $D/dslr_calibration_undistorted $D/dslr_scan_eval $O/splat.usdz \
  $O/svc.json $O/frame.json $O/heldout $O/art $O/twin $O/exp/$EXP
cp $O/fill_report*.json $O/eval_*.txt $O/timing.txt $O/svc.json $O/frame.json $O/art/eval/ 2>/dev/null
cp $O/eval_*.txt $O/exp/$EXP/ 2>/dev/null
cd $S && tar cf ${SCENE}_v0.tar -C $CAP/out v0/art v0/twin v0/exp v0/timing.txt && ls -la ${SCENE}_v0.tar && echo SCENE_DONE
