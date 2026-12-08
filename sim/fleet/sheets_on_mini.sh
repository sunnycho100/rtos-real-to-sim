#!/bin/bash
# Build a scored card's contact sheets on the Mac mini (the laptop builds none): copy the card's raw records and
# trials.jsonl, its videos from $RTOS_ARTIFACTS, make_sheets.py and harness/contact_sheet.py there; pull the sheets back.
#   bash sim/fleet/sheets_on_mini.sh <card id>
set -eu
ID=$1; A=${RTOS_ARTIFACTS:-$HOME/rtos-artifacts}/evidence/$ID; M=jobs/rtos/fleet/sheets/$ID
ssh macmini "rm -rf ~/$M && mkdir -p ~/$M/card ~/$M/video ~/$M/code"
scp -q -r experiments/fleet/$ID/raw experiments/fleet/$ID/trials.jsonl macmini:$M/card/
scp -q "$A"/*.mp4 macmini:$M/video/
scp -q sim/fleet/make_sheets.py harness/contact_sheet.py macmini:$M/code/
ssh macmini "export PATH=/opt/homebrew/bin:\$PATH; cd ~/$M && FLEET_HARNESS=\$PWD/code nice ~/jobs/rtos/fleet/venv/bin/python code/make_sheets.py card video"
mkdir -p experiments/fleet/$ID/evidence
scp -q "macmini:$M/card/evidence/*.jpg" experiments/fleet/$ID/evidence/ 2>/dev/null || echo "no sheets built on the mini (older runner built them in the job)"
