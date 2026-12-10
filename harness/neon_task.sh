#!/bin/sh
# Research or analysis task on Gemini 4 Neon, to save Claude plan usage (low-usage week, Dec 10).
# Usage: sh harness/neon_task.sh NAME PROMPT_FILE   -> writes reports/neon/YYYYMMDD-HHMM-NAME.md
# Neon reads the repo (read-only) and the web; the script, not Neon, writes the report.
# ponytail: no retry; on failure the caller falls back to a Claude turn.
[ -n "$1" ] && [ -s "$2" ] || { echo "usage: neon_task.sh NAME PROMPT_FILE" >&2; exit 2; }
repo=$(cd "$(dirname "$0")/.." && pwd); ws=$(mktemp -d)
mkdir -p "$repo/reports/neon"; out_file="$repo/reports/neon/$(date -u +%Y%m%d-%H%M)-$1.md"
prompt="You work for RTOS (real-to-sim robotics). Read files under $repo as needed and search the web for papers and docs. Do not write or edit any files. Report to the RTOS lead: answer first, then evidence with links or file paths, then open questions. Mark anything you did not verify. Task: $(cat "$2")"
out=$(cd "$ws" && ~/.local/bin/gem -m gemini-4-neon -s --approval-mode yolo --include-directories "$repo" -p "$prompt" < /dev/null 2>&1); rc=$?
rm -rf "$ws"
[ $rc -eq 0 ] && [ -n "$out" ] || { echo "neon_task failed rc=$rc" >&2; exit 1; }
printf '%s\n' "$out" > "$out_file" && echo "$out_file"
