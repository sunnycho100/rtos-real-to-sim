#!/bin/zsh
# One RTOS agent on the Mac mini: a fresh headless Claude run per task, in its own worktree.
#   start:  ssh macmini 'cd ~/jobs/rtos/repo && nohup caffeinate -i zsh harness/mini_loop.sh AGENT > ~/jobs/rtos/AGENT.log 2>&1 &'
#   stop:   ssh macmini 'touch ~/jobs/rtos/STOP.AGENT'     (or ~/jobs/rtos/STOP for all)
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
while [ ! -f $R/STOP ] && [ ! -f $R/STOP.$A ]; do
  git merge -q --no-edit main 2>/dev/null || git merge --abort 2>/dev/null
  TASK=$(ls $R/inbox/$A/*.md 2>/dev/null | head -1)
  if [ -n "$TASK" ]; then EXTRA="The lead (RTOS) assigned this task; do it first, fully: $(cat $TASK)"; mv $TASK $R/inbox/$A/done/
  else EXTRA="No task from the lead: pick the single most useful open item from your brief priorities that is not already done."; fi
  P="You are the RTOS $A agent on the Mac mini (no GPU, no CHTC). Read docs/divisions/briefs/$A.md (your brief), docs/divisions/README.md and the newest entries of reports/divisions/*.md. $EXTRA Commit only your own paths on branch div/$A (git add PATH && git commit), add an entry to reports/divisions/$A.md, then stop. End with a short report to the lead: what you did, the result with numbers and evidence paths, what you need, and the next task you would do."
  TS=$(date +%Y%m%d-%H%M%S); echo "=== $TS start ${TASK:t}"
  claude -p "$P" --permission-mode auto --add-dir $R/venvs --max-turns 80 > $R/outbox/$A/$TS.md 2>&1
  echo "=== $(date +%T) end"; sleep 90
done
echo stopped
