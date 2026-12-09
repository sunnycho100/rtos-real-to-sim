"""Token use of this machine's Claude account in the last 5 hours, to pace the Mac mini agents (target about 80%, never past 95%).

  python3 harness/mini_usage.py            print "<used> <cap> <share> window <elapsed>"; exit 2 when use runs 10 points ahead of the window (95% at most)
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
START = os.path.expanduser("~/jobs/rtos/window_start")  # unix time of a known plan reset; windows repeat every 5 h
WINDOW_S = 5 * 3600


def window_start(now):
    """Start of the current plan window, from a known reset in START; None if unknown (then use a rolling 5 h)."""
    if not os.path.isfile(START):
        return None
    t0 = float(open(START).read())
    return t0 + ((now - t0) // WINDOW_S) * WINDOW_S


def gate(share, frac):
    """Pace evenly: stop when use runs more than 10 points ahead of the window's elapsed share, never past 95%."""
    return share >= min(0.95, frac + 0.10)


def used(now=None, since=None):
    now = now or time.time()
    since = since if since is not None else now - WINDOW_S
    total = 0.0
    for p in glob.glob(os.path.expanduser("~/.claude/projects/**/*.jsonl"), recursive=True):
        if os.path.getmtime(p) < since:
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
            if t >= since:
                total += (u.get("input_tokens", 0) + u.get("output_tokens", 0)
                          + u.get("cache_creation_input_tokens", 0) + 0.1 * u.get("cache_read_input_tokens", 0))
    return total


if __name__ == "__main__":
    assert gate(0.31, 0.20) and not gate(0.30, 0.25) and gate(0.95, 1.0) and not gate(0.5, 0.9)
    now = time.time()
    ws = window_start(now)
    u = used(now, ws)
    frac = (now - ws) / WINDOW_S if ws is not None else 1.0
    cap = float(open(CAP).read()) if os.path.isfile(CAP) else 0.0
    if "--hit" in sys.argv:
        cap = max(cap, u)
        os.makedirs(os.path.dirname(CAP), exist_ok=True)
        open(CAP, "w").write(str(int(cap)))
    share = u / cap if cap else None
    print(int(u), int(cap), f"{share:.0%}" if share is not None else "-", f"window {frac:.0%}")
    sys.exit(2 if share is not None and gate(share, frac) else 0)
