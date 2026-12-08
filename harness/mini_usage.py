"""Token use of this machine's Claude account in the last 5 hours, to pace the Mac mini agents (target about 80%, never past 95%).

  python3 harness/mini_usage.py            print "<used> <cap or 0> <share or ->"; exit 2 when used >= 95% of cap (target about 80%)
  python3 harness/mini_usage.py --hit      record the current use as the window cap (call when a run hit the limit)
Use is summed from ~/.claude/projects/**/*.jsonl message usage: input + output + cache writes + 0.1 x cache reads,
a proxy for how the plan meters. The cap is learned from the first limit hit (~/jobs/rtos/window_cap) and only
grows, so the 80% line tracks the real limit after one calibration.
"""
import glob
import json
import os
import sys
import time

CAP = os.path.expanduser("~/jobs/rtos/window_cap")
WINDOW_S = 5 * 3600


def used(now=None):
    now = now or time.time()
    total = 0.0
    for p in glob.glob(os.path.expanduser("~/.claude/projects/**/*.jsonl"), recursive=True):
        if os.path.getmtime(p) < now - WINDOW_S:
            continue
        for line in open(p, errors="ignore"):
            if '"usage"' not in line:
                continue
            try:
                m = json.loads(line)
                ts = m.get("timestamp")
                u = (m.get("message") or {}).get("usage") or {}
            except ValueError:
                continue
            if not ts or not u:
                continue
            t = time.mktime(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
            if t >= now - WINDOW_S:
                total += (u.get("input_tokens", 0) + u.get("output_tokens", 0)
                          + u.get("cache_creation_input_tokens", 0) + 0.1 * u.get("cache_read_input_tokens", 0))
    return total


if __name__ == "__main__":
    u = used()
    cap = float(open(CAP).read()) if os.path.isfile(CAP) else 0.0
    if "--hit" in sys.argv:
        cap = max(cap, u)
        os.makedirs(os.path.dirname(CAP), exist_ok=True)
        open(CAP, "w").write(str(int(cap)))
    share = u / cap if cap else None
    print(int(u), int(cap), f"{share:.0%}" if share is not None else "-")
    sys.exit(2 if share is not None and share >= 0.95 else 0)  # 80% is the target, 95% the line (at 100% runs stop mid-task)
