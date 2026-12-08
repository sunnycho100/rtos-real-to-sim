"""Score a floor fill against the laser (scoring only; floor_fill.py never sees the laser).

    python fill_check.py CELLS.npz T_JSON SCAN_DIR OUT.json [REF_CELLS.npz]     (3dgrut venv: splat_vs_collider's loader)
    python fill_check.py                                        self-check

For every filled cell (floor_fill.py's REPORT_cells.npz, twin frame): laser-confirmed when more of its laser points
lie within 3 cm of the fill height than 3 to 30 cm off it, and none stands 5 cm to 1.8 m above it; contradicted when laser points sit 3 to
30 cm off the fill height or something stands on it; unknown when the laser has nothing within 30 cm of the fill or
standing on it (a ceiling seen over the scanner's own blind spot does not count as seeing the floor). Shares are of the
filled area. The critic's bar (docs/research/critic_floor_fill.md): confirmed at least 0.95 of the cells the laser saw.
With REF_CELLS (an earlier fill), the same shares are also given for cells inside and outside it, so a wider reach is
judged on its new cells alone.
"""
import json
import os
import sys

import numpy as np


def score(xy, z, cell, L):
    ij = np.floor(xy / cell).astype(np.int64)
    key = {tuple(k): i for i, k in enumerate(ij)}
    li = np.floor(L[:, :2] / cell).astype(np.int64)
    near, off, up = np.zeros(len(xy), int), np.zeros(len(xy), int), np.zeros(len(xy), int)
    for (a, b), lz in zip(li, L[:, 2]):
        i = key.get((a, b))
        if i is None:
            continue
        d = lz - z[i]
        if abs(d) <= 0.03:
            near[i] += 1
        elif 0.05 < d < 1.8:
            up[i] += 1
        elif abs(d) <= 0.3:  # floor-height points off the fill; a ceiling 4 m up says nothing about the floor
            off[i] += 1
    seen = (near + off + up) > 0
    conf = (near > off) & (up == 0)  # the scan is sparse (often 1 or 2 points per 5 cm cell): a majority, not a count
    return {"filled_cells": int(len(xy)), "laser_seen_share": round(float(seen.mean()), 4),
            "confirmed_share_of_seen": round(float(conf[seen].mean()), 4) if seen.any() else None,
            "obstacle_on_fill_share_of_seen": round(float((up > 0)[seen].mean()), 4) if seen.any() else None}


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from splat_vs_collider import load_scans
    c = np.load(sys.argv[1])
    T = np.asarray(json.load(open(sys.argv[2]))["frame"]["T_twin_from_recon"], float)
    L = load_scans(sys.argv[3]) @ T[:3, :3].T + T[:3, 3]
    lo, hi = c["xy"].min(0) - 1, c["xy"].max(0) + 1
    L = L[(L[:, 0] > lo[0]) & (L[:, 0] < hi[0]) & (L[:, 1] > lo[1]) & (L[:, 1] < hi[1])]
    r = score(c["xy"], c["z"], float(c["cell"]), L)
    if len(sys.argv) > 5:  # split by an earlier fill's cells (same 5 cm cells, matched on the global grid)
        ref = np.load(sys.argv[5])
        key = lambda a: set(map(tuple, np.floor(a / float(c["cell"])).astype(np.int64)))
        rk = key(ref["xy"])
        ins = np.array([tuple(k) in rk for k in np.floor(c["xy"] / float(c["cell"])).astype(np.int64)])
        for name, sel in (("inside_ref", ins), ("outside_ref", ~ins)):
            r[name] = score(c["xy"][sel], c["z"][sel], float(c["cell"]), L) if sel.any() else None
    json.dump(r, open(sys.argv[4], "w"), indent=1)
    print(json.dumps(r))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        xy = np.array([[0.025, 0.025], [0.075, 0.025], [0.125, 0.025]])
        z = np.zeros(3)
        L = np.array([[0.02, 0.02, 0.0]] * 3 + [[0.07, 0.02, 0.5]] + [[0.07, 0.03, 0.0]] * 3 + [[0.12, 0.02, 4.6]] * 5)
        r = score(xy, z, 0.05, L)  # the third cell sees only a ceiling: unknown, not contradicted
        assert r["laser_seen_share"] == round(2 / 3, 4) and r["confirmed_share_of_seen"] == 0.5, r
        r1 = score(xy[:1], z[:1], 0.05, L[:1])  # one point on the fill height confirms a sparse cell
        assert r1["confirmed_share_of_seen"] == 1.0, r1
        print("ok")
    else:
        main()
