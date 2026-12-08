#!/bin/bash
# Card 20261208-11: floor_fill.py's raster at 2 cm instead of 5 cm, from BASE vertices (RASTER=vertex, the candidate)
# and from downward rays on the BASE triangles (RASTER=rays, the head-to-head arm), everything else as v0.3 (REACH=blind, STEP_GUARD=signed, plane fill).
# Floors only: the sealed floor_metrics on each arm's collider and the laser check of its fill; no splat repack.
# CPU only, so no GPU lock. On da_v0's scratch, inside the rtos-recon image.
# Usage: fill_v11.sh EXP_ID   -> v11.tar
set -x
EXP=$1; S=$_CONDOR_SCRATCH_DIR; export HOME=$S
CODE=$S/code; D=$S/eth3d/delivery_area; W=$S/work/pm_da; O=$S/v11
mkdir -p $CODE $O && tar xzf code.tgz -C $CODE
cd $S/3dgrut && . /opt/3dgrut/.venv/bin/activate && export PYTHONPATH=$S/3dgrut:$S/pyextra:$CODE
for A in vertex rays; do
  RASTER=$A FILL_CELL=0.02 REACH=blind STEP_GUARD=signed FILL_MODE=plane python $CODE/floor_fill.py $W/tsdf/tsdf_mesh.ply \
    $D/dslr_calibration_undistorted/images.txt $S/out/twin_v0.json $O/collider_$A.ply $O/fill_report_$A.json
  python $CODE/fill_check.py $O/fill_report_${A}_cells.npz $S/out/twin_v0.json $D/dslr_scan_eval $O/fill_check_$A.json $S/v03/fill_report_plane_cells.npz  # scoring only; split by v0.3's fill
  python - $O/collider_$A.ply $S/out/twin_v0.json $O/floor_$A.json <<'PY'
import json, sys, numpy as np, trimesh
sys.path.insert(0, "/scratch/code"); sys.path.insert(0, "/scratch/repo_contracts")
from twin_metrics import floor_metrics, raycasting_scene
from check_twin import floor_errors
m = trimesh.load(sys.argv[1], force="mesh"); t = json.load(open(sys.argv[2])); T = np.asarray(t["frame"]["T_twin_from_recon"])
r = floor_metrics(raycasting_scene(m), t["free_floor"], T)
e = floor_errors(m.vertices @ T[:3, :3].T + T[:3, 3], t["free_floor"])
r["floor_height_p95_m"] = round(float(np.percentile(e, 95)), 4)
r["faces"] = int(len(m.faces))
json.dump(r, open(sys.argv[3], "w")); print(sys.argv[1], json.dumps(r))
PY
  python $CODE/hole_widths.py $O/collider_$A.ply $S/out/twin_v0.json $O/holes_$A.json $O/fill_report_${A}_cells.npz  # diagnostic: holes by width
done
cd $S && tar cf v11.tar v11/*.json v11/*.npz v11/collider_vertex.ply v11/collider_rays.ply && ls -la v11.tar && echo FILL_DONE
