#!/bin/bash
# delivery_area twin v0 on one CHTC sm_89 GPU, inside rtos_recon.sif. The Colab recipes it follows (frozen, copied):
# pm_da.sh (PatchMatch 3200 px on ETH3D's poses, Poisson), da_tsdf.sh (TSDF 2 cm of the geometric depth),
# dafill_fleet.sh (fill_cracks.py), grut_run.sh and grut_post.sh (3DGUT MCMC 30k at 2069 px, NuRec --no-transform,
# collider packed as /World/mesh). Then frame_check.py, splat_vs_collider.py with the laser scan, grut_heldout.py
# and twin_pack.py da. Usage (da_v0.sub): da_v0.sh EXP_ID   -> out.tar (art/, twin/, exp/, logs, ckpt)
set -x
EXP=$1
S=$_CONDOR_SCRATCH_DIR; export HOME=$S UV_PYTHON_INSTALL_DIR=/opt/uv-python TORCH_CUDA_ARCH_LIST=8.9 MPLBACKEND=Agg
CODE=$S/code; D=$S/eth3d/delivery_area; W=$S/work/pm_da; C=$W/tsdf; F=$W/fill; G=$S/grut_da; R=$S/runs
O=$S/out; ART=$O/art; PY=/opt/o3d19/bin/python; EVAL=/opt/eth3d/ETH3DMultiViewEvaluation
mkdir -p $CODE $W $C/sparse/0 $C/images $C/depth $F $O && tar xzf code.tgz -C $CODE
clock() { echo "TIME $1 $(( $(date +%s) - $2 ))" | tee -a $O/timing.txt; }
# Shared-GPU lock (AWS box: LOCKDIR=<host home>/LOCK mounted in); a no-op on CHTC, where the GPU is ours.
HELD=0  # release only a lock we hold, never another division's
lock() { [ -n "${LOCKDIR:-}" ] || return 0; until mkdir $LOCKDIR 2>/dev/null; do sleep 60; done; HELD=1; echo "recon $EXP $1" > $LOCKDIR/owner; }
unlock() { [ "$HELD" = 1 ] || return 0; rm -f $LOCKDIR/owner; rmdir $LOCKDIR; HELD=0; }
trap unlock EXIT
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv | tee $O/gpu.txt

t=$(date +%s)
[ -d $D/dslr_scan_eval ] || { mkdir -p $S/eth3d && (cd $S/eth3d && for f in delivery_area_dslr_undistorted delivery_area_dslr_scan_eval; do
  wget -q https://www.eth3d.net/data/$f.7z && 7z x -y $f.7z > /dev/null && rm $f.7z; done); }
ls $D; clock data $t

# 1. PatchMatch (pm_da.sh)
if [ ! -f $W/fused.ply ]; then  # each stage is skipped when its output exists, so a killed run resumes
lock patchmatch; t=$(date +%s)
colmap image_undistorter --image_path $D/images --input_path $D/dslr_calibration_undistorted \
  --output_path $W/dense --output_type COLMAP --max_image_size 3200
colmap patch_match_stereo --workspace_path $W/dense --workspace_format COLMAP --PatchMatchStereo.geom_consistency true \
  --PatchMatchStereo.max_image_size 3200 --PatchMatchStereo.window_radius 7 --PatchMatchStereo.num_iterations 7 2>&1 | grep -v "^Processing\|^  " | tail -20
colmap stereo_fusion --workspace_path $W/dense --workspace_format COLMAP --input_type geometric --output_path $W/fused.ply \
  --StereoFusion.min_num_pixels 3 --StereoFusion.max_image_size 3200 2>&1 | tail -5
clock patchmatch $t; unlock
fi
[ -f $W/frames/mesh.ply ] || { t=$(date +%s); $PY $CODE/eth3d_prep.py $D $W 2>&1 | tail -3; clock poisson $t; }
for name in fused mesh_points; do
  $EVAL --reconstruction_ply_path $W/$name.ply --ground_truth_mlp_path $D/dslr_scan_eval/scan_alignment.mlp \
    --tolerances 0.02,0.05 > $O/eval_$name.txt 2>&1; tail -4 $O/eval_$name.txt
done

# 2. TSDF (da_tsdf.sh)
colmap model_converter --input_path $W/dense/sparse --output_path $C/sparse/0 --output_type TXT
(cd $CODE && W=$W C=$C $PY - <<'PY'
import os, numpy as np
from pathlib import Path
from PIL import Image
from colmap_depth import read_array
W, C = Path(os.environ["W"]), Path(os.environ["C"])
txt = (C / "sparse/0/images.txt").read_text().splitlines()
out, n = [], 0
for l in txt:
    f = l.split()
    if l.startswith("#") or len(f) < 10 or not f[-1].lower().endswith(".jpg"):
        out.append(l); continue
    name = f[-1]; flat = Path(name).stem + ".png"
    z = np.nan_to_num(read_array(W / f"dense/stereo/depth_maps/{name}.geometric.bin")).clip(0, 60)
    rgb = Image.open(W / f"dense/images/{name}").convert("RGB")
    assert rgb.size == z.shape[::-1], (rgb.size, z.shape)
    rgb.save(C / "images" / flat); Image.fromarray((z * 1000).round().astype(np.uint16)).save(C / "depth" / flat)
    out.append(" ".join(f[:-1] + [flat])); n += 1
(C / "sparse/0/images.txt").write_text("\n".join(out) + "\n"); (C / "test.txt").write_text("")
print(n, "views")
PY
)
[ -f $C/tsdf_mesh.ply ] || { t=$(date +%s); (cd $CODE && $PY tsdf_mesh.py $C $C/tsdf_mesh.ply 0.02); clock tsdf $t; }

# 3. Cracks filled from Poisson (dafill_fleet.sh; with --no-transform the USD frame is the COLMAP frame)
$PY $CODE/fill_cracks.py $C/tsdf_mesh.ply $W/frames/mesh.ply $F/collider.ply
(cd $CODE && $PY -c "
import numpy as np, score_robot as sr
p = sr.load_points('$F/collider.ply', 0.01).astype(np.float32)
f = open('$F/mesh_points.ply', 'wb'); f.write(f'ply\nformat binary_little_endian 1.0\nelement vertex {len(p)}\nproperty float x\nproperty float y\nproperty float z\nend_header\n'.encode()); f.write(p.tobytes())")
$EVAL --reconstruction_ply_path $F/mesh_points.ply --ground_truth_mlp_path $D/dslr_scan_eval/scan_alignment.mlp \
  --tolerances 0.02,0.05 > $O/eval_collider.txt 2>&1; tail -4 $O/eval_collider.txt

# 4. 3DGRUT (grut_run.sh). The source is copied to scratch so its JIT builds can write; the venv stays in /opt.
mkdir -p $S/3dgrut && tar -C /opt/3dgrut --exclude=.venv -cf - . | tar -C $S/3dgrut -xf - && cd $S/3dgrut && . /opt/3dgrut/.venv/bin/activate  # no rsync in the image
# The writable source copy must win over the read-only editable install (its kernels JIT-compile into the tree), and
# the venv lacks open3d (grut_collider, frame_check, splat_vs_collider, twin_pack): add both from scratch.
uv pip install -q --target $S/pyextra --python /opt/3dgrut/.venv/bin/python open3d==0.19.0 trimesh rtree
export PYTHONPATH=$S/3dgrut:$S/pyextra
mkdir -p $G/sparse/0 $G/images_3/dslr_images_undistorted && cp $D/dslr_calibration_undistorted/*.txt $G/sparse/0/
python - <<PY
from pathlib import Path
from PIL import Image
src, dst = Path("$D/images/dslr_images_undistorted"), Path("$G/images_3/dslr_images_undistorted")
for p in sorted(src.glob("*.JPG")):
    im = Image.open(p)
    im.resize((round(im.width / 3), round(im.height / 3)), Image.LANCZOS).save(dst / p.name, quality=95)
print("resized", len(list(dst.glob("*.JPG"))))
PY
CKPT=$(ls -t $R/da_v0/*/ckpt_last.pt 2>/dev/null | head -1)
lock grut; t=$(date +%s)
[ -n "$CKPT" ] || python train.py --config-name apps/colmap_3dgut_mcmc.yaml path=$G out_dir=$R experiment_name=da_v0 \
  dataset.downsample_factor=3 dataset.load_exif=false n_iterations=30000 num_workers=8 \
  "checkpoint.iterations=[30000]" export_usd.enabled=false 2>&1 | grep -a -v "it/s\]" | tail -40
clock train $t
nvidia-smi --query-gpu=memory.used --format=csv
CKPT=$(ls -t $R/da_v0/*/ckpt_last.pt | head -1); echo "CKPT $CKPT"
[ -n "$CKPT" ] || { echo "no checkpoint"; exit 1; }

# 5. NuRec USDZ in the dataset frame, collider packed (grut_post.sh)
t=$(date +%s)
python -m threedgrut.export.scripts.export_usd -c $CKPT -o $O/splat_nurec.usdz --format nurec --no-transform 2>&1 | tail -8
python $CODE/grut_collider.py $O/splat_nurec.usdz $F/collider.ply $F/mesh_usdframe.ply
python -m threedgrut.export.scripts.add_mesh_to_usdz --input_usdz $O/splat_nurec.usdz \
  --output_usdz $O/splat.usdz --mesh_ply $F/mesh_usdframe.ply --set_collision --set_invisible
clock pack $t

# 6. Checks
python $CODE/frame_check.py $CKPT $D/dslr_calibration_undistorted $O/splat.usdz | tail -1 | tee $O/frame.json  # its JSON is the last line
t=$(date +%s)
python $CODE/splat_vs_collider.py $CKPT $F/collider.ply $O/svc_laser.json $W/fused.ply $D/dslr_scan_eval 2>&1 | tail -20
clock svc $t
python $CODE/grut_heldout.py $CKPT $O/heldout $O/heldout_metrics.json 2>&1 | tail -8

# 7. Twin package (twin_pack.py runs in the 3dgrut venv: it imports splat_vs_collider for the laser loader)
python $CODE/twin_pack.py da $F/collider.ply $D/dslr_calibration_undistorted $D/dslr_scan_eval $O/splat.usdz \
  $O/svc_laser.json $O/frame.json $O/heldout $ART $O/twin $O/exp/$EXP
cp $CKPT $O/ckpt_last.pt; cp $O/eval_*.txt $O/timing.txt $O/gpu.txt $O/frame.json $O/svc_laser.json $ART/eval/ 2>/dev/null
rm -f $O/splat_nurec.usdz $O/splat.usdz
cd $S && tar cf out.tar -C $S out && ls -la out.tar
unlock; echo DA_V0_DONE
