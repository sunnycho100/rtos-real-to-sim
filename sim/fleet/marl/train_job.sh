#!/bin/bash
# CHTC job: IPPO on the point-mass delivery env for each training seed, inside ecm-sim-v4.sif (its python and torch,
# skrl 2.1.2 installed no-deps as in card 20's run_mappo.sh). No rendering here; the Mac mini exports and scores.
# Usage: train_job.sh RUN_ID TIMESTEPS NUM_ENVS TIMEOUT_S "SEEDS" ["EXTRA train.py args"]   Output: RUN_ID.tar.gz
set -u
ID=$1; TS=$2; NE=$3; TO=$4; SEEDS=$5; EXTRA=${6:-}; J=$PWD
T0=$(date +%s); stamp() { echo "[$(date +%T) +$(( $(date +%s) - T0 ))s] $*"; }
trap '[ -e "$J/$ID.tar.gz" ] || tar czf "$J/$ID.tar.gz" -C "$J" "$ID" 2>/dev/null || touch "$J/$ID.tar.gz"' EXIT
export HOME=/tmp/home PYTHONUNBUFFERED=1 && mkdir -p $HOME $ID
tar xzf marl_code_$ID.tgz
python $J/gpumem.py $J/$ID &
VR=$!
pip install -q --no-deps --target $J/pylib "skrl==2.1.2" > $ID/pip.log 2>&1; tail -2 $ID/pip.log
export PYTHONPATH=$J/pylib:${PYTHONPATH:-}
python -m pip freeze 2>/dev/null > $ID/pip_freeze.txt; sha256sum $ID/pip_freeze.txt | cut -c1-16 > $ID/pip_freeze.sha
for S in $SEEDS; do
  stamp "train seed $S"
  timeout $TO python sim/fleet/marl/train.py train $J/$ID/seed_$S --timesteps $TS --num-envs $NE --seed $S --device cuda $EXTRA \
    > $ID/train_$S.log 2>&1; stamp "train seed $S exit $?"
done
kill $VR 2>/dev/null
tar czf $ID.tar.gz $ID; ls -la $ID.tar.gz
