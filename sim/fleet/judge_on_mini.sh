#!/bin/bash
# Queue a card's rule-built contact sheets with the Mac mini's blind judge agent (docs/divisions/briefs/judge.md).
#   bash sim/fleet/judge_on_mini.sh <card id> "<judge questions, verbatim>" [reference image on the mini] [success rule]
#   bash sim/fleet/judge_on_mini.sh fetch <card id>      copy ~/jobs/rtos/judge/<id>/judge.json into the card
set -eu
if [ "$1" = fetch ]; then scp -q "macmini:jobs/rtos/judge/$2/judge.json" "experiments/fleet/$2/judge.json" && echo "fetched"; exit; fi
ID=$1; Q=$2; REF=${3:-none}; RULE=${4:-q1 yes and q2 no and q3 no and q4 yes}
ssh macmini "rm -rf ~/jobs/rtos/judge/$ID/sheets && mkdir -p ~/jobs/rtos/judge/$ID/sheets"
scp -q experiments/fleet/$ID/evidence/*sheet*.jpg "macmini:jobs/rtos/judge/$ID/sheets/"
printf '%s\n' "card $ID: sheets in ~/jobs/rtos/judge/$ID/sheets/ (seed_NN_sheet.jpg; seed_NN_top_sheet.jpg is the same trial from straight overhead, judge contact from it); questions: $Q; success_by_video = $RULE; reference image: $REF" \
  | ssh macmini "mkdir -p ~/jobs/rtos/inbox/judge && cat > ~/jobs/rtos/inbox/judge/\$(date +%Y%m%d-%H%M%S)-fleet.md" && echo "queued judge for $ID"
