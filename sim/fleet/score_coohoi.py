"""Scorer for CooHOI pair-carry runs (F4): CooHOI's own success rule, from the episode rows play.py writes.

  python sim/fleet/score_coohoi.py experiments/fleet/<id>      writes trials.jsonl and metrics.json
  python sim/fleet/score_coohoi.py                             self-check

A trial succeeds when the episode ends with the box centre within 0.2 m of the target (CooHOI's eval threshold,
humanoid_amp_carryobject.py, the rule behind the published and the Brev 88%). Early terminations (a humanoid fell or
the box was kicked) are counted beside it, not folded in, so the number stays comparable with CooHOI's. Reads
<dir>/raw/seed_NN.json (sim/fleet/coohoi_pack.py) and <dir>/judge.json when present.
"""
import json
import os
import sys

THRESH_M = 0.2


def score(run_dir):
    raw_dir = os.path.join(run_dir, "raw")
    raws = sorted((json.load(open(os.path.join(raw_dir, f))) for f in os.listdir(raw_dir) if f.endswith(".json")),
                  key=lambda r: r["seed"])
    judge = {}
    if os.path.isfile(os.path.join(run_dir, "judge.json")):
        judge = {j["seed"]: j for j in json.load(open(os.path.join(run_dir, "judge.json")))}
    trials = []
    for r in raws:
        e = r["episode"]
        preds = {"box_within_0.2m_of_target": e["box_to_target_m"] < THRESH_M}
        t = {"seed": r["seed"], "success": all(preds.values()), "predicates": preds, "box_to_target_m": e["box_to_target_m"],
             "max_box_height_m": e["max_box_height_m"], "early_termination": e["early_termination"],
             "video": r["video"], "sheet": r["sheet"]}
        if r["seed"] in judge:
            t["judge"] = judge[r["seed"]]
        trials.append(t)
    with open(os.path.join(run_dir, "trials.jsonl"), "w") as f:
        f.write("".join(json.dumps(t) + "\n" for t in trials))
    n = len(trials)
    m = {"run_id": os.path.basename(os.path.abspath(run_dir)), "script": "sim/fleet/score_coohoi.py",
         "commit": raws[0].get("commit") if raws else None, "scene": raws[0].get("backend") if raws else None,
         "split": "seeds", "n_trials": n, "seeds": [t["seed"] for t in trials],
         "n_success": sum(t["success"] for t in trials),
         "success_rate": sum(t["success"] for t in trials) / n if n else 0.0,
         "mean_box_to_target_m": round(sum(t["box_to_target_m"] for t in trials) / n, 4) if n else None,
         "mean_max_box_height_m": round(sum(t["max_box_height_m"] for t in trials) / n, 4) if n else None,
         "early_terminations": sum(t["early_termination"] for t in trials)}
    judged = [t for t in trials if "success_by_video" in t.get("judge", {})]
    if judged:
        dis = [t["seed"] for t in judged if t["judge"]["success_by_video"] != t["success"]]
        m.update(judge_agree=len(judged) - len(dis), judge_disagree_seeds=dis)
    json.dump(m, open(os.path.join(run_dir, "metrics.json"), "w"), indent=1)
    return m


def _selfcheck():
    import tempfile
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "raw"))
    for s, (dist, term) in enumerate([(0.05, False), (0.19, True), (0.35, False)]):
        json.dump({"seed": s, "episode": {"success": dist < 0.2, "box_to_target_m": dist, "max_box_height_m": 1.0,
                                          "early_termination": term}, "video": "v", "sheet": "s"},
                  open(os.path.join(d, "raw", f"seed_{s:02d}.json"), "w"))
    m = score(d)
    assert m["n_success"] == 2 and m["early_terminations"] == 1 and abs(m["success_rate"] - 2 / 3) < 1e-9, m
    assert abs(m["mean_box_to_target_m"] - 0.1967) < 1e-4, m
    print("ok")


if __name__ == "__main__":
    _selfcheck() if len(sys.argv) == 1 else print(json.dumps(score(sys.argv[1])))
