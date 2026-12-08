#!/bin/sh
# Move a division branch onto the cleaned main after the 2026-12-08 history rewrite (run in the division worktree).
# The stash stack is shared by every worktree, so this stashes only when the tree is dirty and re-applies its own
# entry by sha, never "pop the top".
set -e
S=""
if [ -n "$(git status --porcelain)" ]; then
  git stash push -u -q -m "clean-main-$(git rev-parse --abbrev-ref HEAD)"
  S=$(git rev-parse stash@{0})
fi
git rebase --onto main pre-rewrite-main
if [ -n "$S" ]; then
  git stash apply -q "$S" || { echo "conflicts: keep main's version of scrubbed lines; your stash is $S"; exit 1; }
  git stash drop -q "$(git stash list --format='%gd %H' | awk -v s="$S" '$2==s{print $1}')"
fi
python3 harness/scrub_private.py --check && echo "clean: $(git log --oneline main..HEAD | wc -l) own commits on top of main"
