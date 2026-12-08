#!/bin/bash
# Card 20261208-18: hand-composited readouts (expected, median, peak) against the laser for the v0 and cap-3M
# checkpoints (readout_check.py), inside the rtos-recon image on da_v0's scratch, under the shared GPU lock.
# Usage: readout.sh EXP_ID -> readout.tar
set -x
EXP=$1; S=$_CONDOR_SCRATCH_DIR; export HOME=$S
CODE=$S/code; D=$S/eth3d/delivery_area; O=$S/readout
mkdir -p $CODE $O && tar xzf code.tgz -C $CODE
HELD=0
lock() { [ -n "${LOCKDIR:-}" ] || return 0; until mkdir $LOCKDIR 2>/dev/null; do sleep 60; done; HELD=1; echo "recon $EXP $1" > $LOCKDIR/owner; }
unlock() { [ "$HELD" = 1 ] || return 0; rm -f $LOCKDIR/owner; rmdir $LOCKDIR; HELD=0; }
trap unlock EXIT
cd $S/3dgrut && . /opt/3dgrut/.venv/bin/activate && export PYTHONPATH=$S/3dgrut:$S/pyextra:$CODE
V0=$(ls -t $S/runs/da_v0/*/ckpt_last.pt | head -1)
lock readout
python $CODE/readout_check.py $V0 $D/dslr_scan_eval $O/readout_v0.json 3000 2>&1 | tail -30
python $CODE/readout_check.py $S/r5_cap3m/ckpt_last.pt $D/dslr_scan_eval $O/readout_cap3m.json 3000 2>&1 | tail -30
unlock
cd $S && tar cf readout.tar readout && echo READOUT_DONE
