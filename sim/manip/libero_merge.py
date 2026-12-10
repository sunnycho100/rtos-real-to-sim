"""Merge card 16's per-policy LIBERO runs into the card's metrics.json and trials.jsonl, with Wilson 95% intervals.

  python libero_merge.py CARD_DIR pi05=RUN_DIR smolvla=RUN_DIR xvla=RUN_DIR [--judge judge_by_trial.json]
  SELFCHECK=1 python libero_merge.py

RUN_DIR is the run folder under $RTOS_ARTIFACTS/evidence/<run>/ (videos/, evidence/, trials.jsonl, metrics.json).
Trial video and sheet paths are rewritten to $RTOS_ARTIFACTS/evidence/<run>/... so the card folder stays small.
Ranking rule (card 16): A beats B only if A's Wilson interval on success_rate_common_cap lies wholly above B's.
"""
import hashlib
import json
import math
import os
import sys

ART = os.environ.get("RTOS_ARTIFACTS", os.path.expanduser("~/rtos-artifacts"))
COPY = ("peak_vram_total_mib", "peak_vram_policy_mib", "peak_vram_mib", "infer_ms_mean", "infer_ms_median",
        "infer_ms_p95", "infer_ms_first", "policy_calls", "gpu", "horizon_steps")


def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def load_run(name, d):
    run = os.path.basename(os.path.normpath(d))
    trials = [json.loads(l) for l in open(os.path.join(d, "trials.jsonl")) if l.strip()]
    for t in trials:
        t["policy"] = name
        for k, sub in (("video", "videos"), ("sheet", "evidence")):
            local = os.path.join(d, sub, os.path.basename(t[k]))
            t[k] = f"$RTOS_ARTIFACTS/evidence/{run}/{sub}/{os.path.basename(t[k])}"
            if os.path.isfile(local):
                t[k + "_sha256"] = sha(local)
    return trials, json.load(open(os.path.join(d, "metrics.json")))


def summarize(trials, m):
    n, k, kc = len(trials), sum(t["success"] for t in trials), sum(t["success_within_common_cap"] for t in trials)
    steps = [t["steps"] for t in trials if t["success"] and t.get("steps") is not None]
    s = {"n_trials": n, "n_success": k, "success_rate": round(k / n, 4), "success_rate_wilson95": wilson(k, n),
         "n_success_within_common_cap": kc, "success_rate_common_cap": round(kc / n, 4),
         "success_rate_common_cap_wilson95": wilson(kc, n),
         "mean_steps_success": round(sum(steps) / len(steps), 1) if steps else None,
         "per_task_success": {str(i): round(sum(t["success"] for t in trials if t["task_id"] == i) /
                                            max(1, sum(t["task_id"] == i for t in trials)), 2) for i in range(10)}}
    s.update({k2: m[k2] for k2 in COPY if k2 in m})
    return s


def rank(per):
    out = {}
    for a in per:
        for b in per:
            if a < b:
                la, lb = per[a]["success_rate_common_cap_wilson95"], per[b]["success_rate_common_cap_wilson95"]
                out[f"{a}_vs_{b}"] = f"{a} beats {b}" if la[0] > lb[1] else f"{b} beats {a}" if lb[0] > la[1] else "tied"
    return out


def main(argv):
    card, runs = argv[0], dict(a.split("=", 1) for a in argv[1:] if "=" in a and not a.startswith("--"))
    judge = json.load(open(argv[argv.index("--judge") + 1])) if "--judge" in argv else {}
    all_t, per = [], {}
    for name, d in runs.items():
        trials, m = load_run(name, d)
        for t in trials:
            j = judge.get(f"{name}:{t['seed']}")
            if j:
                t["judge"] = j
        per[name] = summarize(trials, m)
        jt = [t for t in trials if "judge" in t]
        if jt:
            per[name]["judge_agree"] = sum(t["judge"]["success_by_video"] == t["success"] for t in jt)
            per[name]["judge_n"] = len(jt)
        all_t += trials
    k = sum(t["success"] for t in all_t)
    metrics = {"card": os.path.basename(os.path.normpath(card)), "n_trials": len(all_t), "n_success": k,
               "success_rate": round(k / len(all_t), 4), "per_policy": per, "ranking_common_cap": rank(per)}
    if "pi05" in per:
        metrics["success_rate_common_cap"] = per["pi05"]["success_rate_common_cap"]
    json.dump(metrics, open(os.path.join(card, "metrics.json"), "w"), indent=1)
    with open(os.path.join(card, "trials.jsonl"), "w") as f:
        f.writelines(json.dumps(t) + "\n" for t in all_t)
    print(json.dumps({a: (v["success_rate"], v["success_rate_common_cap"], v["success_rate_common_cap_wilson95"])
                      for a, v in per.items()}), json.dumps(metrics["ranking_common_cap"]))


if os.environ.get("SELFCHECK"):
    assert wilson(100, 100) == [0.963, 1.0] and wilson(83, 100) == [0.7445, 0.8911], (wilson(100, 100), wilson(83, 100))
    p = {"a": {"success_rate_common_cap_wilson95": [0.96, 1.0]}, "b": {"success_rate_common_cap_wilson95": [0.74, 0.89]},
         "c": {"success_rate_common_cap_wilson95": [0.9, 0.99]}}
    assert rank(p) == {"a_vs_b": "a beats b", "a_vs_c": "tied", "b_vs_c": "c beats b"}, rank(p)
    print("selfcheck ok")
elif __name__ == "__main__":
    main(sys.argv[1:])
