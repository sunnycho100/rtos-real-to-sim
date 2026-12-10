#!/bin/sh
# Lead only: squash-merge a division branch into main as one milestone commit, keeping the lock evidence.
#   sh harness/squash_merge.sh BRANCH "Milestone subject" "Body"
# Checks every card, run and report on the branch first (where card-before-metrics order is visible in git),
# records the verified card ids in harness/locks.txt, then commits the squash. Push stays a separate step.
set -e
B=$1; SUBJ=$2; BODY=${3:-}
T=$(cd "$(mktemp -d)" && pwd -P)/wt; git worktree add -q --detach "$T" "$B"   # pwd -P: macOS /var is a link to /private/var
trap 'git worktree remove --force "$T"' EXIT
ids=""
for d in "$T"/experiments/*/2*/; do
  id=$(basename "$d")
  git diff --quiet main..."$B" -- "experiments/$(basename "$(dirname "$d")")/$id" && continue  # unchanged on the branch since it left main (new results on an old card still get checked)
  (cd "$T" && python3 harness/check.py card "experiments/$(basename "$(dirname "$d")")/$id" >/dev/null) || { echo "card fails on $B: $id"; exit 1; }
  # a run must pass only if it is kept; a dropped run (e.g. judge disagreement) merges as an honest record
  keep=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get('decision',''))" "$d/result.json" 2>/dev/null || true)   # a locked card not yet run has no result.json
  [ ! -f "$d/trials.jsonl" ] || [ "$keep" = "drop" ] || (cd "$T" && python3 harness/check.py run "experiments/$(basename "$(dirname "$d")")/$id" >/dev/null) || { echo "run fails on $B: $id"; exit 1; }
  ids="$ids $id"
done
for r in "$T"/reports/divisions/*.md; do (cd "$T" && python3 harness/check.py report "$r" >/dev/null) || { echo "report fails: $r"; exit 1; }; done
(cd "$T" && python3 harness/scrub_private.py --check >/dev/null) || { echo "personal paths on $B"; exit 1; }
git merge --squash -q -X theirs "$B"   # the branch owns its paths; take its side on conflicts
git rm -r -q --cached --ignore-unmatch docs/meetings docs/decisions.md   # internal lead notes stay local, never on the shared remote
if [ -n "$ids" ]; then
  echo "# verified on $B at $(git rev-parse --short "$B") before its squash merge" >> harness/locks.txt
  for i in $ids; do echo "$i" >> harness/locks.txt; done
  git add harness/locks.txt
fi
git commit -q -m "$SUBJ" ${BODY:+-m "$BODY"}
echo "merged $B as $(git rev-parse --short HEAD); locks:$ids"
