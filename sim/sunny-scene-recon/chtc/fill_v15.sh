#!/bin/bash
# Card 20261208-15: the MoGe-2 floor as a declared guess on card 11's fill (prior_floor.py fill: controls, local and
# global arms; no laser), then the laser score of each arm's prior cells (prior_score.py) and, for information only,
# the sealed floor metrics of card 11's collider with the prior floor added. CPU only. MoGe depth per training photo
# comes from prior_floor.py moge (Mac mini CPU), copied to $S/moge_da. Usage: fill_v15.sh EXP_ID -> v15.tar
set -x
EXP=$1; S=$_CONDOR_SCRATCH_DIR; export HOME=$S
CODE=$S/code; D=$S/eth3d/delivery_area; W=$S/work/pm_da; O=$S/v15
mkdir -p $CODE $O && tar xzf code.tgz -C $CODE
cd $S/3dgrut && . /opt/3dgrut/.venv/bin/activate && export PYTHONPATH=$S/3dgrut:$S/pyextra:$CODE
RASTER=vertex FILL_CELL=0.02 REACH=blind STEP_GUARD=signed FILL_MODE=plane python $CODE/prior_floor.py fill $W/tsdf/tsdf_mesh.ply \
  $D/dslr_calibration_undistorted/images.txt $S/out/twin_v0.json $S/moge_da $W/dense/stereo/depth_maps $O
for A in local global; do
  python $CODE/prior_score.py $O/prior_cells_$A.npz $S/out/twin_v0.json $D/dslr_scan_eval $O/prior_score_$A.json
  [ -f $O/prior_floor_$A.ply ] && python - $S/v11/collider_vertex.ply $O/prior_floor_$A.ply $S/out/twin_v0.json $O/floor_with_prior_$A.json <<'PY'
import json, sys, numpy as np, trimesh
sys.path.insert(0, "/scratch/code")
from twin_metrics import floor_metrics, raycasting_scene
m = trimesh.util.concatenate([trimesh.load(sys.argv[1], force="mesh"), trimesh.load(sys.argv[2], force="mesh")])
t = json.load(open(sys.argv[3])); T = np.asarray(t["frame"]["T_twin_from_recon"])
r = floor_metrics(raycasting_scene(m), t["free_floor"], T); r["note"] = "informational: collider plus prior floor"
json.dump(r, open(sys.argv[4], "w")); print(sys.argv[2], json.dumps(r))
PY
done
cd $S && tar cf v15.tar v15 && ls -la v15.tar && echo FILL_DONE
