#!/bin/bash
# Pull finished CHTC outputs into the card folder and $RTOS_ARTIFACTS, score, then build the contact sheets.
#   bash sim/fleet/chtc/fetch.sh <card id> <scenario name>
set -eu
ID=$1; SCEN=$2
A=${RTOS_ARTIFACTS:-$HOME/rtos-artifacts}
T=$(mktemp -d); scp -q "chtc:rtos-fleet/results/out_${ID}_*.tgz" $T/
for f in $T/*.tgz; do tar xzf $f -C $T; done
mkdir -p "experiments/fleet/$ID" "$A/evidence/$ID"
cp -R $T/experiments/fleet/$ID/. experiments/fleet/$ID/
cp $T/art/$ID/* "$A/evidence/$ID/"
mkdir -p "$A/evidence/$ID/logs" && mv experiments/fleet/$ID/logs/* "$A/evidence/$ID/logs/" 2>/dev/null; rmdir experiments/fleet/$ID/logs 2>/dev/null  # Kit logs stay out of git
python3 sim/fleet/score_fleet.py experiments/fleet/$ID --scenario sim/fleet/scenarios/$SCEN.json
bash sim/fleet/sheets_on_mini.sh $ID  # contact sheets by the division rule, on the Mac mini
