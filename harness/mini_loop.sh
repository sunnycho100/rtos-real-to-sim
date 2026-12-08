#!/bin/zsh
# One RTOS agent on the Mac mini: a fresh headless Claude run per task, in its own worktree.
#   start:  scp harness/mini_loop.sh macmini:jobs/rtos/bin/  (from the laptop: the mini repo's work tree is not updated by sync), then ssh macmini 'nohup caffeinate -i zsh ~/jobs/rtos/bin/mini_loop.sh AGENT > ~/jobs/rtos/AGENT.log 2>&1 &'
#   stop:   ssh macmini 'touch ~/jobs/rtos/STOP.AGENT'     (or ~/jobs/rtos/STOP for all; older STOP files are ignored)
# Permission: auto mode (no prompts; the classifier still blocks destructive actions), cleared by Sunghwan 2026-12-08.
# Tasks from the lead: ~/jobs/rtos/inbox/AGENT/*.md, oldest first (harness/mini_task.sh writes them).
# Reports to the lead: the final message of every run lands in ~/jobs/rtos/outbox/AGENT/<time>.md.
source ~/.zshenv
A=${1:?agent name}; R=~/jobs/rtos; WT=$R/wt-$A
mkdir -p $R/inbox/$A/done $R/outbox/$A
cd $R/repo || exit 1
[ -d $WT ] || git worktree add -q -B div/$A $WT main
cd $WT || exit 1
mkdir -p $R/venvs
touch $R/started.$A   # a STOP file only counts if it is newer than this start
while [[ ! $R/STOP -nt $R/started.$A && ! $R/STOP.$A -nt $R/started.$A ]]; do
  # Pace below 95% of the 5-hour plan window (harness/mini_usage.py); wait while over it.
  until python3 harness/mini_usage.py > $R/usage.$A; do sleep 600; done
  git merge -q --no-edit -X ours main >/dev/null 2>&1 || git merge --abort 2>/dev/null   # pick up main; a rebase conflicts after every squash merge
  TASKS=($R/inbox/$A/*.md(N)); TASK=${TASKS[1]:-}   # empty when the inbox is empty (never fall back to ls of cwd)
  if [ -z "$TASK" ] && [ "$A" = judge ]; then sleep 60; continue; fi   # the judge only works on requests
  if [ -n "$TASK" ]; then EXTRA="The lead (RTOS) assigned this task; do it first, fully: $(cat $TASK)"; mv $TASK $R/inbox/$A/done/
  else EXTRA="No task from the lead: pick the single most useful open item from your brief priorities that is not already done."; fi
  P="You are the RTOS $A agent on the Mac mini (no GPU, no CHTC). Read docs/divisions/briefs/$A.md (your brief), docs/divisions/README.md and the newest entries of reports/divisions/*.md. Project context to draw on: docs/divisions/mini_context.md, ~/jobs/rtos/lessons_rtos.md (shared lessons log) and ~/jobs/rtos/lead_memory.md (the lead's standing decisions). $EXTRA Commit only your own paths on branch div/$A (git add PATH && git commit), add an entry to reports/divisions/$A.md, then stop. End with a short report to the lead: what you did, the result with numbers and evidence paths, what you need, and the next task you would do."
  TS=$(date +%Y%m%d-%H%M%S); echo "=== $TS start ${TASK:t}"
  claude -p "$P" --permission-mode auto --add-dir $R/venvs --max-turns 80 > $R/outbox/$A/$TS.md 2>&1
  if grep -qiE "usage limit|limit reached|rate.limit|resets (at )?[0-9]" $R/outbox/$A/$TS.md; then
    python3 harness/mini_usage.py --hit > /dev/null; echo "limit hit, cap recorded"; sleep 1800
  fi
  echo "=== $(date +%T) end"
  [ -n "$TASK" ] && sleep 90 || sleep 1200   # self-picked runs at most every ~20 min (no-change runs burn the window)
done
echo stopped
