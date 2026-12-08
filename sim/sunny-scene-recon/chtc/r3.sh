#!/bin/bash
# R3 (11-26 plan Task 1 steps 7 and 8) on one CHTC sm_89 GPU inside rtos_recon.sif: recon.sh on ETH3D delivery_area
# with ETH3D's poses (da_base), then from the same images with no poses (da_sfm: poses.sh solves them, then
# model_aligner moves the solve onto ETH3D's poses for scoring only, as the plan says; scale and gravity are item 3).
# Usage: r3.sh EXP_ID   -> r3.tar (both out/ folders without dense/, poses_err.json)
set -x
EXP=$1; S=$_CONDOR_SCRATCH_DIR; export HOME=$S UV_PYTHON_INSTALL_DIR=/opt/uv-python TORCH_CUDA_ARCH_LIST=8.9 MPLBACKEND=Agg
mkdir -p $S/code $S/eth3d && tar xzf code.tgz -C $S/code
(cd $S/eth3d && for f in delivery_area_dslr_undistorted delivery_area_dslr_scan_eval; do
  wget -q https://www.eth3d.net/data/$f.7z && 7z x -y $f.7z > /dev/null && rm $f.7z; done)
D=$S/eth3d/delivery_area
mkdir -p $S/3dgrut && tar -C /opt/3dgrut --exclude=.venv -cf - . | tar -C $S/3dgrut -xf -  # no rsync in the image
export GRUT_DIR=$S/3dgrut SCAN_DIR=$D/dslr_scan_eval
mkdir -p $S/cap/da $S/cap/da_sfm
cp -r $D/images $S/cap/da/images && cp -r $D/images $S/cap/da_sfm/images
bash $S/code/recon.sh $S/cap/da da_base $D/dslr_calibration_undistorted 2>&1 | tail -60

# solved poses, aligned to ETH3D's camera centres for scoring
C=$S/cap/da_sfm
bash $S/code/poses.sh $C 2>&1 | tail -5
grep -v '^#' $D/dslr_calibration_undistorted/images.txt | awk 'NR % 2 == 1 && NF >= 10' | /opt/o3d19/bin/python -c "
import sys, numpy as np
from scipy.spatial.transform import Rotation
for l in sys.stdin:
    f = l.split(); q = [float(x) for x in f[1:5]]; t = np.array([float(x) for x in f[5:8]])
    R = Rotation.from_quat([q[1], q[2], q[3], q[0]]).as_matrix(); c = -R.T @ t
    print(f[9], *c)" > $S/ref_centres.txt
mkdir -p $C/sparse/aligned
colmap model_aligner --input_path $C/sparse/0 --output_path $C/sparse/aligned --ref_images_path $S/ref_centres.txt \
  --ref_is_gps 0 --alignment_type custom --alignment_max_error 0.1 --transform_path $S/sfm_to_eth3d.txt
colmap model_converter --input_path $C/sparse/aligned --output_path $C/sparse/0 --output_type TXT
grep -v '^#' $C/sparse/0/images.txt | awk 'NR % 2 == 1 && NF >= 10' | /opt/o3d19/bin/python -c "
import sys, json, numpy as np
from scipy.spatial.transform import Rotation
ref = {l.split()[0]: np.array(l.split()[1:], float) for l in open('$S/ref_centres.txt')}
err = []
for l in sys.stdin:
    f = l.split(); q = [float(x) for x in f[1:5]]; t = np.array([float(x) for x in f[5:8]])
    R = Rotation.from_quat([q[1], q[2], q[3], q[0]]).as_matrix(); err.append(np.linalg.norm(-R.T @ t - ref[f[9]]))
out = {'n_compared': len(err), 'median_centre_err_m': float(np.median(err)), 'max_centre_err_m': float(np.max(err))}
json.dump(out, open('$S/poses_err.json', 'w')); print(out)"
bash $S/code/recon.sh $C da_sfm 2>&1 | tail -60

mkdir -p $S/r3 && for n in da/out/da_base da_sfm/out/da_sfm; do
  mkdir -p $S/r3/$n && tar -C $S/cap/$n --exclude=./dense --exclude=./tsdf --exclude=./grut -cf - . | tar -C $S/r3/$n -xf -
  cp $(ls -t $S/cap/$n/grut/*/*/ckpt_last.pt | head -1) $S/r3/$n/ckpt_last.pt
done
cp $S/cap/da/poses.json $S/r3/da/; cp $C/poses.json $S/poses_err.json $S/sfm_to_eth3d.txt $S/r3/da_sfm/ 2>/dev/null
/opt/o3d19/bin/python - $S/r3 $EXP <<'PY'  # flat metrics.json for the card, from the two checks.json and poses_err.json
import json, sys
from pathlib import Path
r, exp = Path(sys.argv[1]), sys.argv[2]
m = {"run_id": exp, "script": "sim/sunny-scene-recon/chtc/r3.sh (recon.sh checks)", "scene": "delivery_area",
     "split": "38 training views for splat_vs_collider; 6 held-out views", "n_trials": 1, "seeds": []}
for tag, d in (("base", r / "da/out/da_base"), ("sfm", r / "da_sfm/out/da_sfm")):
    c = json.loads((d / "checks.json").read_text()); s = c["splat_vs_collider"]
    m.update({f"{tag}_n_images": c["poses"]["n_images"], f"{tag}_n_registered": c["poses"]["n_registered"],
              f"{tag}_frame_max_centre_err_m": c["frame"]["max_centre_err_m"],
              f"{tag}_collider_within_5cm_laser": s.get("collider_within_5cm_laser"),
              f"{tag}_splat_within_5cm_laser": s.get("splat_within_5cm_laser"),
              f"{tag}_median_splat_minus_laser_m": s.get("median_splat_minus_laser_m"),
              f"{tag}_median_collider_minus_laser_m": s.get("median_collider_minus_laser_m"),
              f"{tag}_lpips_alex": c["heldout"]["lpips_alex"], f"{tag}_psnr": c["heldout"]["psnr"],
              f"{tag}_eth3d_f1_collider": c["eth3d_f1_collider"]})
pe = r / "da_sfm/poses_err.json"
if pe.exists():
    e = json.loads(pe.read_text()); m["sfm_median_centre_err_m"] = e["median_centre_err_m"]; m["sfm_max_centre_err_m"] = e["max_centre_err_m"]
(r / "metrics.json").write_text(json.dumps(m, indent=1)); print(json.dumps(m))
PY
cd $S && tar cf r3.tar r3 && ls -la r3.tar
echo R3_DONE
