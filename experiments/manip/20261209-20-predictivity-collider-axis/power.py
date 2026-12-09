"""Power of card 20261209-20's rule, run through the sealed predictivity_stats.compare (python3 power.py).

Outcome levels per trial: 0 no grasp, 1/3 grasped, 2/3 in zone but not resting, 1 success. Rates are the card's
predictions. R, C1, C2 share seeds 0-39 (same uniforms) except where noted; R2 draws independent seeds.
Cases: 'paired' (a C twin repeats R exactly where its collider changes nothing), 'v3v4 drift' (floor-pair outcomes
decorrelate from R's seeds, as a different floor contact would), 'all drift' (every pair decorrelates, e.g. a
non-repeatable simulator). 'C1 mild' loses a quarter of the floor-holes trials instead of all of them.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "sim", "manip"))
from predictivity_stats import PAIRS, compare  # noqa: E402

L = np.array([0, 1 / 3, 2 / 3, 1])
R = {"stock-v1": [.25, 0, 0, .75], "stock-v2": [.35, .05, 0, .6], "stock-v3": [.25, 0, 0, .75], "stock-v4": [.25, 0, 0, .75],
     "yaw-v1": [0, .05, 0, .95], "yaw-v2": [.1, .1, 0, .8], "yaw-v3": [0, .05, 0, .95], "yaw-v4": [0, .05, 0, .95]}
C1 = dict(R, **{"stock-v4": [0, .3, .7, 0], "yaw-v4": [0, .3, .7, 0], "stock-v3": [.25, 0, .1, .65], "yaw-v3": [0, .05, .1, .85]})
C1_MISS = dict(C1, **{"stock-v4": [.9, .1, 0, 0], "yaw-v4": [.9, .1, 0, 0]})  # the cube in the dip is never grasped
C1_MILD = dict(R, **{"stock-v4": [.25, .05, .2, .5], "yaw-v4": [0, .1, .2, .7]})
FLOOR = [p for p in PAIRS if p.endswith(("v3", "v4"))]


def score(d, u):
    return [L[np.searchsorted(np.cumsum(d[p]), u[p])].mean() for p in PAIRS]


def run(n, draws=3000, rng=np.random.default_rng(0)):
    hits = {}
    for _ in range(draws):
        uR = {p: rng.random(n) for p in PAIRS}
        fresh = lambda drift: {p: rng.random(n) if p in drift else uR[p] for p in PAIRS}
        base = {"R": score(R, uR), "R2": score(R, {p: rng.random(n) for p in PAIRS})}
        cases = {"C2 paired": (R, ()), "C2 v3v4 drift": (R, FLOOR), "C2 all drift": (R, PAIRS),
                 "C1 v3v4 drift": (C1, FLOOR), "C1 miss v3v4 drift": (C1_MISS, FLOOR), "C1 mild v3v4 drift": (C1_MILD, FLOOR)}
        got = {k: score(d, fresh(dr)) for k, (d, dr) in cases.items()}
        for k, s in got.items():
            tw = "C1" if k.startswith("C1") else "C2"
            o, _ = compare(dict(base, **{tw: s}))
            hits.setdefault(k, []).append(o[tw]["changes_ranking"])
        v = compare(dict(base, C1=got["C1 v3v4 drift"], C2=got["C2 v3v4 drift"]))[1]
        hits.setdefault("verdict 'collider bar supported' (v3v4 drift)", []).append(v == "collider bar supported")
    return {k: round(float(np.mean(x)), 3) for k, x in hits.items()}


if __name__ == "__main__":
    for n in (20, 30, 40):
        print(n, run(n))
