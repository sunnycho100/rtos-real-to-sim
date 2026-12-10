#!/bin/sh
# Critic review on Gemini 4 Neon instead of a Claude subagent, to save Claude plan usage.
# Usage: sh harness/neon_review.sh PROMPT_FILE > review.md
# Neon reads the repo (read-only) and writes nothing; it runs in a throwaway workspace.
# ponytail: no retry; if Neon fails (empty output, rc != 0) fall back to the Opus critic.
[ -s "$1" ] || { echo "usage: neon_review.sh PROMPT_FILE" >&2; exit 2; }
repo=$(cd "$(dirname "$0")/.." && pwd); ws=$(mktemp -d)
prompt="You are a blind critic for an RTOS experiment card. Read files under $repo as needed. Do not write or edit any files. $(cat "$1")"
out=$(cd "$ws" && ~/.local/bin/gem -m gemini-4-neon -s --approval-mode yolo --include-directories "$repo" -p "$prompt" < /dev/null 2>&1); rc=$?
rm -rf "$ws"
[ $rc -eq 0 ] && [ -n "$out" ] || { echo "neon_review failed rc=$rc" >&2; exit 1; }
printf '%s\n' "$out"
