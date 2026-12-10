#!/bin/sh
# Lead side: give a Mac mini agent a task, or read its new reports.
#   sh harness/mini_task.sh AGENT "task text"     queue a task (picked up at the agent's next run)
#   sh harness/mini_task.sh read                   print reports newer than the last read, then mark them read
#   sh harness/mini_task.sh sync                   push main to the mini repo, fetch the mini branches here
set -e
case "$1" in
  read) ssh macmini 'cd ~/jobs/rtos/outbox 2>/dev/null || exit 0; [ -f .lastread ] || touch -t 200001010000 .lastread; touch .now; for f in $(find . -name "*.md" -newer .lastread ! -newer .now | sort); do echo "##### $f"; tail -25 "$f"; done; mv .now .lastread' ;;
  sync) git push -q ssh://macmini/Users/sunny/jobs/rtos/repo +main:main
        for b in $(ssh macmini 'cd ~/jobs/rtos/repo && git branch --list "div/*" --format="%(refname:short)"'); do
          git fetch -q ssh://macmini/Users/sunny/jobs/rtos/repo "+$b:refs/remotes/mini/$b" && echo "fetched mini/$b"; done ;;
  *) [ -n "$2" ] || { echo "usage: mini_task.sh AGENT TEXT | read | sync"; exit 1; }
     printf '%s\n' "$2" | ssh macmini "mkdir -p ~/jobs/rtos/inbox/$1 && cat > ~/jobs/rtos/inbox/$1/\$(date +%Y%m%d-%H%M%S)-\$\$.md" && echo "queued for $1" ;;
esac
