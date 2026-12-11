"""Card 21 bookkeeping: fold the scripted and neon runs into the card's trials.jsonl and metrics.json.

  python factory_merge.py ROOT CARD_DIR [--judge judge_by_sheet.json]

ROOT holds <card>-scripted/ and <card>-neon/ (isaac_factory.py run folders). judge_by_sheet maps
<run>/evidence/<sheet name> to the blind judge's {answers, success_by_video}. Wilson intervals from libero_merge.
"""
import json
import math
import os
import sys

from libero_merge import wilson

ARMS = ("scripted", "neon")


def mcnemar(b, c):
    """Exact two-sided McNemar p from the discordant counts b and c (binomial, p = 0.5)."""
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def main(root, card_dir, judge=None):
    card = os.path.basename(os.path.abspath(card_dir))
    rows, per = [], {}
    for arm in ARMS:
        run = f"{card}-{arm}"
        tr = [json.loads(line) for line in open(os.path.join(root, run, "trials.jsonl"))]
        for t in tr:
            t["run"] = run
            j = (judge or {}).get(f"{run}/evidence/{os.path.basename(t['sheet'])}")
            if j:
                t["judge"] = j
        ok = [t for t in tr if t["success"]]
        k = len(ok)
        per[arm] = {"n": len(tr), "n_success": k, "success_rate": k / len(tr), "wilson95": wilson(k, len(tr)),
                    "n_plan_parsed": sum(t["plan_parsed"] for t in tr), "n_plan_valid": sum(t["predicates"]["plan_valid"] for t in tr),
                    "n_step1_on_belt": sum(t["predicates"]["step1_on_belt"] for t in tr),
                    "mean_cycle_s": [round(sum(t["cycle_s"][i] for t in ok) / k, 3) for i in range(2)] if k else None,
                    "mean_cycle_ratio_to_log": [round(sum(t["cycle_ratio_to_log"][i] for t in ok) / k, 4) for i in range(2)] if k else None,
                    "mean_planner_s": round(sum(t["planner_s"] or 0 for t in tr) / len(tr), 1)}
        jd = [t for t in tr if "judge" in t]
        if jd:
            per[arm]["judge_agree"] = sum(t["judge"]["success_by_video"] == t["success"] for t in jd)
            per[arm]["judge_n"] = len(jd)
        rows += tr
    s = {t["seed"]: t["success"] for t in rows if t["run"].endswith("-scripted")}
    nn = {t["seed"]: t["success"] for t in rows if t["run"].endswith("-neon")}
    b = sum(s[x] and not nn[x] for x in s)
    c = sum(nn[x] and not s[x] for x in s)
    k = sum(t["success"] for t in rows)
    m = {"card": card, "script": "sim/manip/factory_merge.py", "n_trials": len(rows), "n_success": k, "success_rate": k / len(rows),
         "per_arm": per, "paired": {"scripted_only": b, "neon_only": c, "mcnemar_p": mcnemar(b, c)},
         "neon_success_rate": per["neon"]["success_rate"], "scripted_success_rate": per["scripted"]["success_rate"],
         "neon_plan_valid_rate": per["neon"]["n_plan_valid"] / per["neon"]["n"],
         "neon_plan_parsed_rate": per["neon"]["n_plan_parsed"] / per["neon"]["n"]}
    lo_s, hi_s = per["scripted"]["wilson95"]
    lo_n, hi_n = per["neon"]["wilson95"]
    m["comparison"] = "scripted wins" if lo_s > hi_n else "neon wins" if lo_n > hi_s else "tie"
    if all("judge_n" in per[a] for a in ARMS):
        m["judge_agree"] = sum(per[a]["judge_agree"] for a in ARMS)
        m["judge_n"] = sum(per[a]["judge_n"] for a in ARMS)
    json.dump(m, open(os.path.join(card_dir, "metrics.json"), "w"), indent=1)
    with open(os.path.join(card_dir, "trials.jsonl"), "w") as f:
        f.writelines(json.dumps(t) + "\n" for t in rows)
    return m


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-check"]:
        assert mcnemar(0, 0) == 1.0 and mcnemar(0, 6) == 0.03125 and abs(mcnemar(2, 8) - 0.109375) < 1e-12
        print("ok")
    else:
        a = sys.argv[1:]
        j = json.load(open(a[a.index("--judge") + 1])) if "--judge" in a else None
        r = main(a[0], a[1], j)
        print(r["comparison"], r["n_trials"], r["n_success"], r.get("judge_agree"), r.get("judge_n"))
