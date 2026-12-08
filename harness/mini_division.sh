#!/bin/zsh
# A whole RTOS division on the Mac mini (second Claude account): one Claude conversation that keeps its context
# (claude -p --continue in the division's worktree), woken every 10 min to check its jobs, act and report.
#   start (from the laptop):  scp harness/mini_division.sh macmini:jobs/rtos/bin/ && ssh macmini 'nohup caffeinate -i zsh ~/jobs/rtos/bin/mini_division.sh DIV > ~/jobs/rtos/DIV.log 2>&1 &'
#   stop:  ssh macmini 'touch ~/jobs/rtos/STOP.DIV'
# GPU access from the mini: AWS box with ISAAC_IP (from ~/jobs/rtos/isaac_ip, kept by the lead), CHTC through the
# laptop with `sh harness/chtc.sh 'cmd'`. Reports land in ~/jobs/rtos/outbox/DIV/, tasks from the lead in inbox/DIV/.
source ~/.zshenv
D=${1:?division}; R=~/jobs/rtos; WT=$R/wt-$D
mkdir -p $R/inbox/$D/done $R/outbox/$D
cd $WT || exit 1
touch $R/started.$D
FIRST=1
while [[ ! $R/STOP -nt $R/started.$D && ! $R/STOP.$D -nt $R/started.$D ]]; do
  until python3 harness/mini_usage.py > $R/usage.$D; do sleep 600; done
  export ISAAC_IP=$(cat $R/isaac_ip 2>/dev/null)
  TASKS=($R/inbox/$D/*.md(N)); TASK=${TASKS[1]:-}; EXTRA=""
  [ -n "$TASK" ] && { EXTRA="New task from the lead (RTOS), do it: $(cat $TASK)"; mv $TASK $R/inbox/$D/done/; }
  if (( FIRST )); then
    P="You are the RTOS $D division, now running on the Mac mini under the second Claude account. Read docs/divisions/briefs/$D.md, docs/divisions/README.md, your newest handoff in docs/divisions/handoffs/$D-*.md (what is running and what is next), ~/jobs/rtos/lessons_rtos.md (the shared lessons log: past failures and the rule each one taught; check it before fixing a recurring problem) and ~/jobs/rtos/lead_memory.md (the lead's standing decisions). GPU access from here: the shared AWS box with 'bash sim/sunny-isaac-sim/isaac_aws.sh ssh ...' (ISAAC_IP is set for you; take ~/LOCK as before, never touch shutdown), and CHTC with 'sh harness/chtc.sh \"cmd\"', which runs through the laptop (keep transfers small). Mac mini CPU is shared with ECM and the other mini agents: at most 2 heavy processes. Each wake: check your running jobs, act, commit by path on your branch, then stop with a short report to the lead (results with numbers, decisions, what is running). $EXTRA"
    FIRST=0; FLAG=""
  else
    P="Wake-up (10 min). Check your running jobs and inbox, act on finished ones, start the next card if a slot is free, commit, then stop. Report only results or decisions; if nothing changed, reply 'no change' in one line. $EXTRA"; FLAG="--continue"
  fi
  TS=$(date +%Y%m%d-%H%M%S)
  claude -p "$P" $FLAG --permission-mode auto --max-turns 60 > $R/outbox/$D/$TS.md 2>&1
  grep -q -i "^no change" $R/outbox/$D/$TS.md && rm -f $R/outbox/$D/$TS.md   # keep the outbox to real reports
  if grep -qiE "usage limit|limit reached|rate.limit|resets (at )?[0-9]" $R/outbox/$D/$TS.md 2>/dev/null; then
    python3 harness/mini_usage.py --hit > /dev/null; sleep 1800
  fi
  sleep 600
done
echo stopped
