#!/bin/bash
# Capture -> splat, collider and checks from one pose solve (11-26 plan Task 1). Stages run in order, each skipped
# when its output exists; the first failing stage stops the run.
#   bash recon.sh CAPTURE NAME [GIVEN_MODEL_DIR]
#     poses       poses.sh                                      CAPTURE/sparse/0, CAPTURE/poses.json
#     patchmatch  PatchMatch 3200 px, fusion, Poisson (pm_da.sh)  OUT/fused.ply, OUT/frames/mesh.ply
#     tsdf        TSDF (VOXEL, default 2 cm) of the geometric depth (da_tsdf.sh), cracks filled from Poisson (fill_cracks.py)  OUT/collider.ply
#     grut        3DGUT MCMC, 30k steps at 1/3 resolution (grut_run.sh)   OUT/grut/.../ckpt_last.pt
#     pack        NuRec --no-transform --no-cameras, collider packed as /World/mesh (grut_post.sh)  OUT/splat.usdz
#     checks      frame_check.py, splat_vs_collider.py (laser if SCAN_DIR), grut_heldout.py, ETH3D evaluator  OUT/checks.json
# Outputs go to CAPTURE/out/NAME. Tools (defaults are the CHTC image's paths): COLMAP, O3D_PY (Open3D 0.19 python),
# GRUT_DIR (a writable 3DGRUT source tree), GRUT_VENV, ETH3D_EVAL; SCAN_DIR (ETH3D dslr_scan_eval) enables laser scores.
set -eu
CAP=$(cd $1 && pwd); NAME=$2; GIVEN=${3:-}
CODE=$(cd "$(dirname "$0")" && pwd)
COLMAP=${COLMAP:-colmap}; O3D_PY=${O3D_PY:-/opt/o3d19/bin/python}; GRUT_DIR=${GRUT_DIR:-/opt/3dgrut}
GRUT_VENV=${GRUT_VENV:-/opt/3dgrut/.venv}; ETH3D_EVAL=${ETH3D_EVAL:-/opt/eth3d/ETH3DMultiViewEvaluation}
SCAN_DIR=${SCAN_DIR:-}; ITERS=${ITERS:-30000}; DS=${DS:-3}; VOXEL=${VOXEL:-0.02}
HOLDOUT=${HOLDOUT:-0}    # 8: PatchMatch and the collider use only training photos (every 8th by name held out, as 3DGRUT and compare_eval split)
STOP_AFTER=${STOP_AFTER:-}  # tsdf: geometry only
GRUT_EXTRA=${GRUT_EXTRA:-}  # extra train.py args, e.g. strategy.add.max_n_gaussians=3000000
O=$CAP/out/$NAME; mkdir -p $O; export COLMAP
clock() { echo "TIME $1 $(( $(date +%s) - $2 ))" | tee -a $O/timing.txt; }
eval_pts() {  # ETH3D F1 at 2 and 5 cm of a point cloud against the laser scan
  [ -n "$SCAN_DIR" ] && [ -x "$ETH3D_EVAL" ] && $ETH3D_EVAL --reconstruction_ply_path $1 \
    --ground_truth_mlp_path $SCAN_DIR/scan_alignment.mlp --tolerances 0.02,0.05 > $2 2>&1 && tail -3 $2 || true
}

echo "== poses"
[ -f $CAP/poses.json ] || bash $CODE/poses.sh $CAP $GIVEN

echo "== patchmatch"
if [ ! -f $O/frames/mesh.ply ]; then
  t=$(date +%s); MODEL=$CAP/sparse/0
  if [ "$HOLDOUT" -gt 0 ]; then
    grep -v '^#' $CAP/sparse/0/images.txt | awk 'NR % 2 == 1 && NF >= 10 {print $10}' | sort | awk -v k=$HOLDOUT 'NR % k == 1' > $O/heldout_names.txt
    mkdir -p $O/sparse_train && $COLMAP image_deleter --input_path $CAP/sparse/0 --output_path $O/sparse_train --image_names_path $O/heldout_names.txt
    MODEL=$O/sparse_train; echo "held out $(wc -l < $O/heldout_names.txt) photos from PatchMatch"
  fi
  $COLMAP image_undistorter --image_path $CAP/images --input_path $MODEL --output_path $O/dense \
    --output_type COLMAP --max_image_size 3200
  $COLMAP patch_match_stereo --workspace_path $O/dense --workspace_format COLMAP --PatchMatchStereo.geom_consistency true \
    --PatchMatchStereo.max_image_size 3200 --PatchMatchStereo.window_radius 7 --PatchMatchStereo.num_iterations 7 2>&1 | grep -v "^Processing\|^  " | tail -5
  $COLMAP stereo_fusion --workspace_path $O/dense --workspace_format COLMAP --input_type geometric --output_path $O/fused.ply \
    --StereoFusion.min_num_pixels 3 --StereoFusion.max_image_size 3200 2>&1 | tail -3
  $O3D_PY $CODE/eth3d_prep.py $CAP $O sparse/0 | tail -2
  clock patchmatch $t
  eval_pts $O/fused.ply $O/eval_fused.txt
fi

echo "== tsdf"
if [ ! -f $O/collider.ply ]; then
  t=$(date +%s); C=$O/tsdf; mkdir -p $C/sparse/0 $C/images $C/depth
  $COLMAP model_converter --input_path $O/dense/sparse --output_path $C/sparse/0 --output_type TXT
  (cd $CODE && O=$O C=$C $O3D_PY - <<'PY'
import os, numpy as np
from pathlib import Path
from PIL import Image
from colmap_depth import read_array
O, C = Path(os.environ["O"]), Path(os.environ["C"])
out, n = [], 0
for l in (C / "sparse/0/images.txt").read_text().splitlines():  # flat PNG names for tsdf_mesh.py (da_tsdf.sh)
    f = l.split()
    if l.startswith("#") or len(f) < 10 or not f[-1].lower().endswith((".jpg", ".jpeg", ".png")):
        out.append(l); continue
    name = f[-1]; flat = Path(name).stem + ".png"
    z = np.nan_to_num(read_array(O / f"dense/stereo/depth_maps/{name}.geometric.bin")).clip(0, 60)
    rgb = Image.open(O / f"dense/images/{name}").convert("RGB")
    assert rgb.size == z.shape[::-1], (rgb.size, z.shape)
    rgb.save(C / "images" / flat); Image.fromarray((z * 1000).round().astype(np.uint16)).save(C / "depth" / flat)
    out.append(" ".join(f[:-1] + [flat])); n += 1
(C / "sparse/0/images.txt").write_text("\n".join(out) + "\n"); (C / "test.txt").write_text("")
print(n, "views")
PY
  )
  (cd $CODE && $O3D_PY tsdf_mesh.py $C $C/tsdf_mesh.ply $VOXEL)
  $O3D_PY $CODE/fill_cracks.py $C/tsdf_mesh.ply $O/frames/mesh.ply $O/collider.ply
  (cd $CODE && $O3D_PY -c "
import numpy as np, score_robot as sr
p = sr.load_points('$O/collider.ply', 0.01).astype(np.float32)
f = open('$O/collider_points.ply', 'wb'); f.write(f'ply\nformat binary_little_endian 1.0\nelement vertex {len(p)}\nproperty float x\nproperty float y\nproperty float z\nend_header\n'.encode()); f.write(p.tobytes())")
  clock tsdf $t
  eval_pts $O/collider_points.ply $O/eval_collider.txt
fi

[ "$STOP_AFTER" = tsdf ] && { echo RECON_DONE; exit 0; }
set +u; . $GRUT_VENV/bin/activate; set -u
cd $GRUT_DIR
# the writable GRUT_DIR must win over the venv's editable install (kernels JIT-compile into the tree), and the CHTC
# and AWS image's venv lacks open3d (frame_check, splat_vs_collider, grut_collider): both from scratch, ahead on the path
python -c "import open3d" 2>/dev/null || uv pip install -q --target $O/pyextra --python $GRUT_VENV/bin/python open3d==0.19.0 trimesh rtree
export PYTHONPATH=$GRUT_DIR:$O/pyextra${PYTHONPATH:+:$PYTHONPATH}
echo "== grut"
CKPT=$(ls -t $O/grut/$NAME/*/ckpt_last.pt 2>/dev/null | head -1 || true)
if [ -z "$CKPT" ]; then
  t=$(date +%s)
  if [ ! -d $CAP/images_$DS ]; then
    CAP=$CAP DS=$DS python - <<'PY'
import os
from pathlib import Path
from PIL import Image
cap, ds = Path(os.environ["CAP"]), int(os.environ["DS"])
for p in sorted((cap / "images").rglob("*")):
    if p.suffix.lower() in (".jpg", ".jpeg", ".png"):
        q = cap / f"images_{ds}" / p.relative_to(cap / "images"); q.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(p); im.resize((round(im.width / ds), round(im.height / ds)), Image.LANCZOS).save(q, quality=95)
PY
  fi
  python train.py --config-name apps/colmap_3dgut_mcmc.yaml path=$CAP out_dir=$O/grut experiment_name=$NAME \
    dataset.downsample_factor=$DS dataset.load_exif=false n_iterations=$ITERS num_workers=8 \
    "checkpoint.iterations=[$ITERS]" export_usd.enabled=false $GRUT_EXTRA 2>&1 | grep -a -v "it/s\]" | tail -15
  clock grut $t
  CKPT=$(ls -t $O/grut/$NAME/*/ckpt_last.pt | head -1)
fi
echo "CKPT $CKPT"

echo "== pack"
if [ ! -f $O/splat.usdz ]; then
  # --no-cameras: COLMAP cameras sharing one image folder get one name and one USD prim, and the export throws (card 20)
  python -m threedgrut.export.scripts.export_usd -c $CKPT -o $O/splat_nurec.usdz --format nurec --no-transform --no-cameras 2>&1 | tail -3
  python $CODE/grut_collider.py $O/splat_nurec.usdz $O/collider.ply $O/collider_usdframe.ply
  python -m threedgrut.export.scripts.add_mesh_to_usdz --input_usdz $O/splat_nurec.usdz \
    --output_usdz $O/splat.usdz --mesh_ply $O/collider_usdframe.ply --set_collision --set_invisible
fi

echo "== checks"
if [ ! -f $O/checks.json ]; then
  python $CODE/frame_check.py $CKPT $CAP/sparse/0 $O/splat.usdz | tail -1 | tee $O/frame.json  # its JSON is the last line
  python $CODE/splat_vs_collider.py $CKPT $O/collider.ply $O/svc.json $O/fused.ply $SCAN_DIR 2>&1 | tail -3
  python $CODE/grut_heldout.py $CKPT $O/heldout $O/heldout_metrics.json 2>&1 | tail -2
  python - $O <<'PY'
import json, sys
from pathlib import Path
o = Path(sys.argv[1])
def f1(p):
    p = o / p
    if not p.exists(): return None
    line = next((l for l in p.read_text().splitlines() if l.startswith("F1-scores")), None)
    return [float(x) for x in line.split(":")[1].split()] if line else None
cap = o.parent.parent
out = {"poses": json.loads((cap / "poses.json").read_text()), "frame": json.loads((o / "frame.json").read_text()),
       "splat_vs_collider": json.loads((o / "svc.json").read_text()),
       "heldout": json.loads((o / "heldout_metrics.json").read_text()),
       "eth3d_f1_fused": f1("eval_fused.txt"), "eth3d_f1_collider": f1("eval_collider.txt")}
(o / "checks.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out)[:600])
PY
fi
echo RECON_DONE
