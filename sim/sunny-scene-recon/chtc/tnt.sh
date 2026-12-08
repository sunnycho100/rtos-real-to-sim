#!/bin/bash
# Tanks and Temples training scene, geometry only, scored the way 2DGS, GOF and PGSR score it: GOF's COLMAP run of
# the scene (TNT_GOF.zip, its regenerated <scene>_COLMAP_SfM.log) as poses, recon.sh to the TSDF collider with every
# 8th photo held out of PatchMatch, then the official python_toolbox/evaluation/run.py (Open3D 0.10, Python 3.8) on
# the collider and on the fused PatchMatch points. Inside rtos_recon.sif. Usage: tnt.sh SCENE EXP_ID VOXEL -> tnt_SCENE.tar
set -x
SCENE=$1; EXP=$2; VOXEL=$3
S=$_CONDOR_SCRATCH_DIR; export HOME=$S UV_PYTHON_INSTALL_DIR=$S/uvpy
mkdir -p $S/code $S/gt/$SCENE $S/cap && tar xzf code.tgz -C $S/code
gd() { curl -fsSL -C - -o "$2" "https://drive.usercontent.google.com/download?id=$1&export=download&confirm=t"; }
case $SCENE in  # official ground truth per scene (IDs from tanksandtemples.org/download, read 2026-12-08): log trans json ply
  Meetingroom) IDS="1iJT9LC4raXaL1oE13-DnacImVl1QLdz0 1ZQ9g0g0VWrdmihj6PnU-KS3rYZxIf7zH 1Rsc5BPURtVvWhQIfZGQWh6M6QDfl76GW 0B-ePgl6HF260Ty1QRGt3bmRMcVE&resourcekey=0-3eY6JXVmtYvS2CFF6klcIA" ;;
  Barn)        IDS="19baFLY8jrnPoRp2FX2pkuKZA3gcR6mn9 1c3F2ZF46BFXzw7b4Kjc0eD5SoW4PhhXg 1ZMeO6gbenmfsb6kxWi-ZM1flOy9wd1-s 0B-ePgl6HF260UEVoYTVFX0V1MXM&resourcekey=0-4yH5seXqNeaMtpBMozvVmw" ;;
  Courthouse)  IDS="1TXbrQpReAY62T8Z8plQTze-tzQKn4gyW 1tVymIeu0TprQqVoPZkgTPfvDz96BAKso 14jcIKCX9JME4NJ4O1m9bUoZ8cy4tyRvK 0B-ePgl6HF260akNmMUdZNm5rMFk&resourcekey=0-Og6ph2LdImfFJmU9z-fgrQ" ;;
  *) echo "no GT ids for $SCENE"; exit 1 ;;
esac
set -- $IDS
G=$S/gt/$SCENE
gd "$1" $G/${SCENE}_COLMAP_SfM.log; gd "$2" $G/${SCENE}_trans.txt; gd "$3" $G/${SCENE}.json; gd "$4" $G/${SCENE}.ply
ls -la $G
curl -fsSL -o $S/TNT_GOF.zip https://huggingface.co/datasets/ZehaoYu/gaussian-opacity-fields/resolve/main/TNT_GOF.zip
python3 -c "import sys, zipfile; z = zipfile.ZipFile(sys.argv[1]); z.extractall(sys.argv[2], [n for n in z.namelist() if '/' + sys.argv[3] + '/' in n])" $S/TNT_GOF.zip $S $SCENE && rm $S/TNT_GOF.zip  # no unzip in the image
D=$(dirname $(find $S -path "*/$SCENE/sparse" -type d | head -1)); ls $D; ls $D/sparse
C=$S/cap/$SCENE; mkdir -p $C/sparse/0 && ln -s $D/images $C/images
M=$(ls -d $D/sparse/0 2>/dev/null || echo $D/sparse)
colmap model_converter --input_path $M --output_path $C/sparse/0 --output_type TXT
head -4 $C/sparse/0/cameras.txt
grep -v '^#' $C/sparse/0/cameras.txt | grep -q PINHOLE || { echo "not PINHOLE: undistort first"; exit 1; }
mkdir -p $S/3dgrut && tar -C /opt/3dgrut --exclude=.venv -cf - . | tar -C $S/3dgrut -xf - && export GRUT_DIR=$S/3dgrut  # no rsync in the image
HOLDOUT=8 VOXEL=$VOXEL STOP_AFTER=tsdf bash $S/code/recon.sh $C tnt 2>&1 | tail -30
O=$C/out/tnt
# official evaluator
git clone -q https://github.com/isl-org/TanksAndTemples.git $S/tnt_toolbox
uv venv -q -p 3.8 $S/ev && uv pip install -q --python $S/ev/bin/python open3d==0.10.0.0 matplotlib numpy
TRAJ=$(ls $D/*_COLMAP_SfM.log | head -1); echo "TRAJ $TRAJ"
for name in collider fused; do
  (cd $S/tnt_toolbox/python_toolbox/evaluation && $S/ev/bin/python run.py --dataset-dir $G --traj-path $TRAJ \
     --ply-path $O/$name.ply --out-dir $S/eval_$name) > $S/eval_$name.log 2>&1; tail -8 $S/eval_$name.log
done
$S/ev/bin/python - $S $SCENE $EXP $VOXEL <<'PY'
import json, re, sys
from pathlib import Path
s, scene, exp, voxel = Path(sys.argv[1]), sys.argv[2], sys.argv[3], float(sys.argv[4])
m = {"run_id": exp, "script": "sim/sunny-scene-recon/chtc/tnt.sh (official TanksAndTemples python_toolbox/evaluation/run.py)",
     "scene": scene, "split": "every 8th photo held out of PatchMatch", "n_trials": 1, "seeds": [], "voxel_m": voxel}
for name in ("collider", "fused"):
    txt = (s / f"eval_{name}.log").read_text()
    for key in ("precision", "recall", "f-score"):
        hit = re.findall(rf"{key}\s*:\s*([0-9.]+)", txt, re.I)
        m[f"{name}_{key.replace('-', '')}"] = float(hit[-1]) if hit else None
(s / "metrics.json").write_text(json.dumps(m, indent=1)); print(json.dumps(m))
PY
mkdir -p $S/tnt_$SCENE && cp $S/metrics.json $S/eval_*.log $O/timing.txt $S/tnt_$SCENE/ 2>/dev/null
cp -r $S/eval_collider $S/tnt_$SCENE/ 2>/dev/null; cp $O/collider.ply $S/tnt_$SCENE/
cd $S && tar cf tnt_$SCENE.tar tnt_$SCENE && ls -la tnt_$SCENE.tar
