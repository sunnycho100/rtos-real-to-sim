#!/bin/sh
# Move a division branch onto the cleaned main after the 2026-12-08 history rewrite (run in the division worktree).
# Keeps only the branch's own commits, drops uncommitted scrub edits that main already carries, re-applies other work.
set -e
git stash push -u -q -m before-clean-main || true
git rebase --onto main pre-rewrite-main
git stash pop -q 2>/dev/null || { echo "stash conflicts: keep main's version of scrubbed lines, then: git stash drop"; exit 1; }
python3 harness/scrub_private.py --check && echo "clean: $(git log --oneline main..HEAD | wc -l) own commits on top of main"
