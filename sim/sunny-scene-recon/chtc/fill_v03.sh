#!/bin/bash
# delivery_area v0.3 (REACH=blind, STEP_GUARD=signed, card 20261208-10; v0.2 card 09, v0.1 card 08): v0's splat and TSDF, the collider's Poisson crack fill replaced by floor_fill.py (capture area
# and small cracks filled with planes fitted to the measured floor). Re-packs the collider into the NuRec USDZ,
# re-scores the splat and collider against the laser, packs the twin. On da_v0's scratch, inside the rtos-recon image.
# Usage: fill_v03.sh EXP_ID   -> v03.tar (art/, twin/, exp/, fill_report.json)
set -x
EXP=$1; S=$_CONDOR_SCRATCH_DIR; export HOME=$S
CODE=$S/code; D=$S/eth3d/delivery_area; W=$S/work/pm_da; O=$S/v03; ART=$O/art
mkdir -p $CODE $O && tar xzf code.tgz -C $CODE
HELD=0
lock() { [ -n "${LOCKDIR:-}" ] || return 0; until mkdir $LOCKDIR 2>/dev/null; do sleep 60; done; HELD=1; echo "recon $EXP $1" > $LOCKDIR/owner; }
unlock() { [ "$HELD" = 1 ] || return 0; rm -f $LOCKDIR/owner; rmdir $LOCKDIR; HELD=0; }
trap unlock EXIT
cd $S/3dgrut && . /opt/3dgrut/.venv/bin/activate && export PYTHONPATH=$S/3dgrut:$S/pyextra
CKPT=$(ls -t $S/runs/da_v0/*/ckpt_last.pt | head -1); echo "CKPT $CKPT"
for M in plane; do  # plane only: it tied flat in card 08 and follows a tilted floor
  REACH=blind STEP_GUARD=signed FILL_MODE=$M python $CODE/floor_fill.py $W/tsdf/tsdf_mesh.ply $D/dslr_calibration_undistorted/images.txt $S/out/twin_v0.json \
    $O/collider_$M.ply $O/fill_report_$M.json
  python $CODE/fill_check.py $O/fill_report_${M}_cells.npz $S/out/twin_v0.json $D/dslr_scan_eval $O/fill_check_$M.json $S/v01/fill_report_plane_cells.npz  # scoring only; split by card 08's fill
  python - $O/collider_$M.ply $S/out/twin_v0.json $O/floor_$M.json <<'PY'
import json, sys, numpy as np, trimesh
sys.path.insert(0, "/scratch/code"); sys.path.insert(0, "/scratch/repo_contracts")
from twin_metrics import floor_metrics, raycasting_scene
from check_twin import floor_errors
m = trimesh.load(sys.argv[1], force="mesh"); t = json.load(open(sys.argv[2])); T = np.asarray(t["frame"]["T_twin_from_recon"])
r = floor_metrics(raycasting_scene(m), t["free_floor"], T)
e = floor_errors(m.vertices @ T[:3, :3].T + T[:3, 3], t["free_floor"])
r["floor_height_p95_m"] = round(float(np.percentile(e, 95)), 4)
json.dump(r, open(sys.argv[3], "w")); print(sys.argv[1], json.dumps(r))
PY
done
lock svc
for M in plane; do
  python $CODE/splat_vs_collider.py $CKPT $O/collider_$M.ply $O/svc_$M.json $W/fused.ply $D/dslr_scan_eval 2>&1 | tail -1
done
unlock
M=$(python - $O <<'PY'
import json, sys
o = sys.argv[1]
def key(m):  # passes the physics floor bars first, then collider-to-laser agreement
    f, s = json.load(open(f"{o}/floor_{m}.json")), json.load(open(f"{o}/svc_{m}.json"))
    ok = f["collider_floor_holes"] <= 0.05 and f["floor_max_crack_m"] <= 0.03 and f["floor_height_p95_m"] <= 0.02
    return (ok, s["collider_within_5cm_laser"], -f["collider_floor_holes"])
print("plane")
PY
)
echo "PICK $M"; cp $O/collider_$M.ply $O/collider.ply; cp $O/fill_report_$M.json $O/fill_report.json; cp $O/fill_check_$M.json $O/fill_check.json
lock pack
python -m threedgrut.export.scripts.export_usd -c $CKPT -o $O/splat_nurec.usdz --format nurec --no-transform 2>&1 | tail -3
python $CODE/grut_collider.py $O/splat_nurec.usdz $O/collider.ply $O/collider_usdframe.ply
python -m threedgrut.export.scripts.add_mesh_to_usdz --input_usdz $O/splat_nurec.usdz --output_usdz $O/splat.usdz \
  --mesh_ply $O/collider_usdframe.ply --set_collision --set_invisible
python $CODE/frame_check.py $CKPT $D/dslr_calibration_undistorted $O/splat.usdz | tail -1 | tee $O/frame.json
cp $O/svc_$M.json $O/svc_laser.json
unlock
TWIN_VERSION=v0.3 FILL_REPORT=$O/fill_report.json COLLIDER_METHOD="PatchMatch geometric depth (3200 px), TSDF 2 cm (Open3D 0.19), capture area and cracks filled from the measured floor (floor_fill.py, REACH=blind, STEP_GUARD=signed, mode $M)" \
  python $CODE/twin_pack.py da $O/collider.ply $D/dslr_calibration_undistorted $D/dslr_scan_eval $O/splat.usdz \
  $O/svc_laser.json $O/frame.json $S/out/heldout $ART $O/twin $O/exp/$EXP
cp $O/fill_report*.json $O/fill_check*.json $O/floor_*.json $O/svc_*.json $ART/eval/; cp $O/fill_report*.json $O/fill_check*.json $O/floor_*.json $O/svc_*.json $O/exp/$EXP/ 2>/dev/null
rm -f $O/splat_nurec.usdz $O/splat.usdz $O/collider_usdframe.ply $O/collider_plane.ply $O/collider_flat.ply
cd $S && tar cf v03.tar v03 && ls -la v03.tar && echo FILL_DONE
