"""Card 20 bookkeeping: fold the 32 run folders into the card's trials.jsonl and add trial totals to metrics.json.

  python predictivity_merge.py ROOT CARD_DIR STATS_JSON [--judge judge_by_sheet.json]

STATS_JSON is predictivity_stats.py's output (the verdict; this script does not touch it). ROOT holds the run folders
<card>-<twin>-<policy>-<variant>/ with trials.jsonl, evidence/ and videos/. Sheet and video paths are rewritten to
$RTOS_ARTIFACTS/evidence/<run>/evidence/ and .../videos/ so the 1280 sheets stay out of the repo. judge_by_sheet maps
<run>/evidence/<sheet name> to the blind judge's {answers, success_by_video}.
"""
import json
import os
import sys


def main(root, card_dir, stats_path, judge=None):
    m = json.load(open(stats_path))
    card, rows = m["card"], []
    for name in sorted(m["pairs"]):
        run = f"{card}-{name}"
        for line in open(os.path.join(root, run, "trials.jsonl")):
            t = json.loads(line)
            t["run"] = run
            # ponytail: the per-tick trace stays in the run's own trials.jsonl under $RTOS_ARTIFACTS
            (t.get("release") or {}).pop("trace_t_x_y_z", None)
            t["sheet"] = f"$RTOS_ARTIFACTS/evidence/{run}/evidence/{os.path.basename(t['sheet'])}"
            t["video"] = f"$RTOS_ARTIFACTS/evidence/{run}/videos/{os.path.basename(t['video'])}"
            j = (judge or {}).get(f"{run}/evidence/{os.path.basename(t['sheet'])}")
            if j:
                t["judge"] = j
            rows.append(t)
    k = sum(bool(t["success"]) for t in rows)
    m.update(n_trials=len(rows), n_success=k, success_rate=k / len(rows))
    judged = [t for t in rows if "judge" in t]
    if judged:
        m["judge_agree"] = sum(t["judge"]["success_by_video"] == bool(t["success"]) for t in judged)
        m["judge_n"] = len(judged)
    json.dump(m, open(os.path.join(card_dir, "metrics.json"), "w"), indent=1)
    with open(os.path.join(card_dir, "trials.jsonl"), "w") as f:
        f.writelines(json.dumps(t) + "\n" for t in rows)
    return m


if __name__ == "__main__":
    a = sys.argv[1:]
    j = json.load(open(a[a.index("--judge") + 1])) if "--judge" in a else None
    r = main(a[0], a[1], a[2], j)
    print(r["verdict"], r["n_trials"], r["n_success"], r.get("judge_agree"), r.get("judge_n"))
