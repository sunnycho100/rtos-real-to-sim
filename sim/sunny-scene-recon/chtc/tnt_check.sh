#!/bin/bash
# Card 20261208-05 follow-up: free checks of the Tanks and Temples registration (tnt_check.py) on the collider in
# tnt_SCENE_collider.ply (from staging), with the same GT files, GOF log and official toolbox as tnt.sh. CPU only. Usage: tnt_check.sh SCENE
set -x
SCENE=$1
S=$_CONDOR_SCRATCH_DIR; export HOME=$S UV_PYTHON_INSTALL_DIR=$S/uvpy
mkdir -p $S/code $S/gt/$SCENE && tar xzf code.tgz -C $S/code
gd() { curl -fsSL -C - -o "$2" "https://drive.usercontent.google.com/download?id=$1&export=download&confirm=t"; }
case $SCENE in
  Meetingroom) IDS="1iJT9LC4raXaL1oE13-DnacImVl1QLdz0 1ZQ9g0g0VWrdmihj6PnU-KS3rYZxIf7zH 1Rsc5BPURtVvWhQIfZGQWh6M6QDfl76GW 0B-ePgl6HF260Ty1QRGt3bmRMcVE&resourcekey=0-3eY6JXVmtYvS2CFF6klcIA" ;;
  *) echo "no GT ids for $SCENE"; exit 1 ;;
esac
set -- $IDS
G=$S/gt/$SCENE
gd "$1" $G/${SCENE}_COLMAP_SfM.log; gd "$2" $G/${SCENE}_trans.txt; gd "$3" $G/${SCENE}.json; gd "$4" $G/${SCENE}.ply
curl -fsSL -o $S/TNT_GOF.zip https://huggingface.co/datasets/ZehaoYu/gaussian-opacity-fields/resolve/main/TNT_GOF.zip
python3 -c "import sys, zipfile; z = zipfile.ZipFile(sys.argv[1]); z.extractall(sys.argv[2], [n for n in z.namelist() if '/' + sys.argv[3] + '/' in n and n.endswith('.log')])" $S/TNT_GOF.zip $S $SCENE && rm $S/TNT_GOF.zip
TRAJ=$(find $S -name "*_COLMAP_SfM.log" -path "*$SCENE*" -not -path "$G/*" | head -1); echo "TRAJ $TRAJ"
mkdir -p $S/tnt_$SCENE && mv tnt_${SCENE}_collider.ply $S/tnt_$SCENE/collider.ply
for f in $G/$SCENE.ply $S/tnt_$SCENE/collider.ply; do  # both must be ply files (job 9444734 hit RPly 'Wrong magic number')
  ls -l $f; [ "$(head -c 3 $f)" = ply ] || { head -c 300 $f; echo; echo "BAD PLY $f"; exit 3; }
done
git clone -q https://github.com/isl-org/TanksAndTemples.git $S/tnt_toolbox
uv venv -q -p 3.8 $S/ev && uv pip install -q --python $S/ev/bin/python open3d==0.10.0.0 matplotlib numpy
cd $S/tnt_toolbox/python_toolbox/evaluation && PYTHONPATH=. $S/ev/bin/python $S/code/tnt_check.py $G $TRAJ $S/tnt_$SCENE/collider.ply $S/tnt_check_$SCENE.json
cp $S/tnt_check_$SCENE.json $S/../ 2>/dev/null; ls -la $S/tnt_check_$SCENE.json
