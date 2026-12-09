"""Predictivity stage 1 (collider axis): does the collider change the policy-task ranking? Sealed with the card.

  python predictivity_stats.py ROOT CARD_ID [--out metrics.json]
      ROOT holds one isaac_t1.py run folder per (twin, policy, variant), named CARD_ID-<twin>-<policy>-<variant>,
      each with trials/seed_*.json. Twins R, R2 (R on other seeds), C1, C2; policies stock, yaw; variants v1 to v4.
  python predictivity_stats.py --self-check

Per trial, progress = (grasped + in_zone + success) / 3, grasped = behaviour.cube_max_lift_m > 0.02 (the cube rose more
than 0.02 m above where it sat when the fingers first closed; PolaRiS-style staged progress, so failures are not all
ties). A pair's score is its mean progress. The reference is R2 (seeds 40 to 79), so every comparison uses independent
seeds: R (seeds 0 to 39) against R2 is the ceiling, and C1 and C2 (seeds 0 to 39) are compared against R2 the same way.
Per twin over the 8 pairs: Spearman rho (average ranks), MMRV (SIMPLER: mean over pairs i of the largest |ref_i - ref_j|
among pairs j whose order sign the twin differs on), Pearson r (reported only). A twin changes the ranking if
rho < ceiling rho - 0.2 or MMRV > ceiling MMRV + 0.05. A flag counts only if it survives with the twin's table pairs
(v1, v2, which never touch the collider) set to R's on the same seeds; otherwise it is table noise and the twin is
'invalid'. Paired stats against R (same seeds) are reported beside, outside the rule.
"""
import argparse
import glob
import json
import os

import numpy as np

TWINS, POLICIES, VARIANTS = ("R", "R2", "C1", "C2"), ("stock", "yaw"), ("v1", "v2", "v3", "v4")
PAIRS = [f"{p}-{v}" for p in POLICIES for v in VARIANTS]
LIFT_M, RHO_DROP, MMRV_RISE = 0.02, 0.2, 0.05


def progress(t):
    grasped = (t["behaviour"].get("cube_max_lift_m") or 0.0) > LIFT_M
    return (grasped + bool(t["predicates"].get("in_zone")) + bool(t["success"])) / 3


def ranks(x):
    x = np.asarray(x, float)
    order = np.argsort(x, kind="stable")
    r = np.empty(len(x))
    r[order] = np.arange(len(x), dtype=float)
    for v in np.unique(x):  # ties get their average rank
        r[x == v] = r[x == v].mean()
    return r


def pearson(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.std() == 0 or b.std() == 0:
        return 0.0  # ponytail: a constant score vector carries no order; 0 counts it as "no agreement"
    return float(np.corrcoef(a, b)[0, 1])


def spearman(a, b):
    return pearson(ranks(a), ranks(b))


def mmrv(ref, twin):
    ref, twin = np.asarray(ref, float), np.asarray(twin, float)
    dr, dt = ref[:, None] - ref[None, :], twin[:, None] - twin[None, :]
    flip = np.sign(dr) != np.sign(dt)
    return float((np.abs(dr) * flip).max(axis=1).mean())


TABLE = [i for i, pr in enumerate(PAIRS) if pr.endswith(("v1", "v2"))]


def _stats(ref, s):
    return {"spearman": spearman(ref, s), "mmrv": mmrv(ref, s), "pearson": pearson(ref, s)}


def _flag(st, ceil):
    return bool(st["spearman"] < ceil["spearman"] - RHO_DROP or st["mmrv"] > ceil["mmrv"] + MMRV_RISE)


def compare(scores):
    """scores: {twin: [8 pair scores in PAIRS order]} -> per twin stats against R2, paired stats against R, verdict."""
    ref, R = scores["R2"], scores["R"]
    ceil = _stats(ref, R)
    out = {"R": dict(ceil, role="ceiling")}
    for tw in ("C1", "C2"):
        if tw not in scores:
            continue
        s = list(scores[tw])
        o = dict(_stats(ref, s), paired_vs_R=_stats(R, s))
        flagged = _flag(o, ceil)
        floor_only = [R[i] if i in TABLE else s[i] for i in range(len(s))]  # table pairs set to R's, same seeds
        o["changes_ranking"] = flagged and _flag(_stats(ref, floor_only), ceil)
        o["invalid_table_noise"] = flagged and not o["changes_ranking"]
        out[tw] = o
    c1, c2 = out.get("C1", {}), out.get("C2", {})
    if c1.get("invalid_table_noise") or c2.get("invalid_table_noise"):
        verdict = "invalid"
    else:
        a, b = c1.get("changes_ranking"), c2.get("changes_ranking")
        verdict = {(True, False): "collider bar supported", (False, False): "neither",
                   (False, True): "C2 only changes the ranking", (True, True): "both change the ranking"}[(bool(a), bool(b))]
    return out, verdict


def load(root, card):
    pairs = {}
    for tw in TWINS:
        for pr in PAIRS:
            trials = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(root, f"{card}-{tw}-{pr}", "trials", "seed_*.json")))]
            if trials:
                pairs[(tw, pr)] = {"n": len(trials), "success_rate": float(np.mean([t["success"] for t in trials])),
                                   "progress": float(np.mean([progress(t) for t in trials])),
                                   "grasp_rate": float(np.mean([(t["behaviour"].get("cube_max_lift_m") or 0) > LIFT_M for t in trials]))}
    return pairs


def self_check():
    assert list(ranks([3, 1, 1, 2])) == [3.0, 0.5, 0.5, 2.0]
    assert abs(spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1) < 1e-12 and abs(spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1) < 1e-12
    assert mmrv([0.1, 0.5, 0.9], [0.1, 0.5, 0.9]) == 0.0
    assert abs(mmrv([0.1, 0.5, 0.9], [0.9, 0.5, 0.1]) - (0.8 + 0.4 + 0.8) / 3) < 1e-12  # full reversal
    assert abs(mmrv([0.2, 0.8], [0.5, 0.5]) - 0.6) < 1e-12  # a tie the reference does not have counts as a flip
    t = lambda lift, zone, ok: {"behaviour": {"cube_max_lift_m": lift}, "predicates": {"in_zone": zone}, "success": ok}
    assert progress(t(0.0, False, False)) == 0 and progress(t(0.1, False, False)) == 1 / 3 and progress(t(0.1, True, True)) == 1
    R2 = [0.75, 0.6, 0.75, 0.75, 0.95, 0.8, 0.95, 0.95]
    R = [0.72, 0.62, 0.8, 0.72, 0.97, 0.78, 0.93, 0.96]
    C1 = [0.72, 0.62, 0.7, 0.55, 0.97, 0.78, 0.9, 0.57]  # floor-holes pairs collapse
    out, v = compare({"R": R, "R2": R2, "C1": C1, "C2": R})
    assert out["C1"]["changes_ranking"] and not out["C2"]["changes_ranking"] and v == "collider bar supported", (out, v)
    assert compare({"R": R2, "R2": R2, "C1": R2, "C2": R2})[1] == "neither"
    noisy = [0.3, 0.95, 0.8, 0.72, 0.6, 0.78, 0.93, 0.96]  # only table pairs scrambled: flag must not count
    out, v = compare({"R": R, "R2": R2, "C1": noisy, "C2": R})
    assert out["C1"]["invalid_table_noise"] and v == "invalid", (out, v)
    assert compare({"R": R, "R2": R2, "C1": C1, "C2": C1})[1] == "both change the ranking"
    print("ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?")
    ap.add_argument("card", nargs="?")
    ap.add_argument("--out", default="metrics.json")
    ap.add_argument("--self-check", action="store_true")
    a = ap.parse_args()
    if a.self_check:
        self_check()
    else:
        pairs = load(a.root, a.card)
        missing = [f"{tw}-{pr}" for tw in TWINS for pr in PAIRS if (tw, pr) not in pairs]
        scores = {tw: [pairs[(tw, pr)]["progress"] for pr in PAIRS] for tw in TWINS if all((tw, pr) in pairs for pr in PAIRS)}
        stats, verdict = compare(scores) if {"R", "R2"} <= set(scores) else ({}, "incomplete")
        resumed = {d: open(os.path.join(a.root, d, "attempts.log")).read().count(" start ") - 1
                   for d in sorted(os.listdir(a.root)) if d.startswith(a.card) and os.path.exists(os.path.join(a.root, d, "attempts.log"))}
        m = {"card": a.card, "script": "sim/manip/predictivity_stats.py", "pairs_order": PAIRS, "missing": missing,
             "pairs": {f"{tw}-{pr}": v for (tw, pr), v in pairs.items()}, "scores": scores, "vs_R2": stats, "verdict": verdict,
             "restarts_per_run": resumed}
        json.dump(m, open(a.out, "w"), indent=1)
        print(verdict, json.dumps(stats, indent=1))
