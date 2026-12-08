"""Score a prior floor fill against the laser (scoring only; prior_floor.py never sees the laser).

    python prior_score.py PRIOR_CELLS.npz T_JSON SCAN_DIR OUT.json     (3dgrut venv: splat_vs_collider's loader)
    python prior_score.py                                              self-check

Per prior cell (2 cm), the laser points in it (twin frame): near (within 3 cm of the fill height), up (5 cm to 1.8 m
above: something stands there), drop (5 to 30 cm below: the fill hangs over a drop), off (other points within 30 cm).
Seen when any of these; confirmed when near > off + drop and up == 0; contradicted when seen and not confirmed.
Reports the critic's numbers (critic_floor_fill.md section 6): laser-seen m2 and share, seen share per component
(8-connected, components holding 80% of the fill), confirmed share of seen, height error p95 of near-band points
(median laser height per cell minus the fill, cells with near points), the largest contradicted blob (m2, cells
grown by one cell), cells over a drop, and the verdict gate: scored only with at least 0.5 m2 seen, 25% seen, and
20% seen in each of those components; otherwise "unscored".
"""
import json
import os
import sys

import numpy as np
from scipy import ndimage


def score(xy, z, cell, L):
    lo = xy.min(0) - cell / 2  # cell centres land mid-cell: no two cells share an index
    ij = np.floor((xy - lo) / cell).astype(int)
    shape = tuple(ij.max(0) + 2)
    idx = np.full(shape, -1)
    idx[ij[:, 0], ij[:, 1]] = np.arange(len(xy))
    li = np.floor((L[:, :2] - lo) / cell).astype(int)
    ok = (li >= 0).all(1) & (li[:, 0] < shape[0]) & (li[:, 1] < shape[1])
    li, lz = li[ok], L[ok, 2]
    q = idx[li[:, 0], li[:, 1]]
    li, lz, q = li[q >= 0], lz[q >= 0], q[q >= 0]
    d = lz - z[q]
    n = len(xy)
    near = np.bincount(q, np.abs(d) <= 0.03, n)
    up = np.bincount(q, (d > 0.05) & (d < 1.8), n)
    drop = np.bincount(q, (d < -0.05) & (d > -0.3), n)
    off = np.bincount(q, (np.abs(d) <= 0.3) & (np.abs(d) > 0.03) & ~((d < -0.05) & (d > -0.3)), n)
    seen = (near + up + drop + off) > 0
    conf = seen & (near > off + drop) & (up == 0)
    contra = seen & ~conf
    herr = []
    for i in np.flatnonzero(near > 0):
        herr.append(abs(np.median(d[(q == i) & (np.abs(d) <= 0.03)])))
    grid = np.zeros(shape, bool)
    grid[ij[:, 0], ij[:, 1]] = True
    lab, k = ndimage.label(grid, structure=np.ones((3, 3)))
    comp = lab[ij[:, 0], ij[:, 1]]
    sizes = np.bincount(comp, minlength=k + 1)[1:]
    order = np.argsort(-sizes)
    big = order[:np.searchsorted(np.cumsum(sizes[order]) / sizes.sum(), 0.8) + 1] + 1
    comp_seen = {int(c): round(float(seen[comp == c].mean()), 3) for c in big}
    cg = np.zeros(shape, bool)
    cg[ij[contra, 0], ij[contra, 1]] = True
    cl, ck = ndimage.label(ndimage.binary_dilation(cg, iterations=1) & grid, structure=np.ones((3, 3)))
    blob = float(np.bincount(cl[cl > 0]).max() * cell * cell) if ck else 0.0
    A = cell * cell
    seen_m2, seen_share = seen.sum() * A, float(seen.mean()) if n else 0.0
    scored = seen_m2 >= 0.5 and seen_share >= 0.25 and min(comp_seen.values(), default=0) >= 0.2
    return {"prior_cells": int(n), "prior_m2": round(n * A, 3), "laser_seen_m2": round(seen_m2, 3), "laser_seen_share": round(seen_share, 4),
            "seen_share_big_components": comp_seen, "confirmed_share_of_seen": round(float(conf[seen].mean()), 4) if seen.any() else None,
            "height_err_p95_m": round(float(np.percentile(herr, 95)), 4) if herr else None,
            "largest_contradicted_blob_m2": round(blob, 4), "cells_over_drop": int((drop > 0).sum()),
            "verdict_gate": "scored" if scored else "unscored"}


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from splat_vs_collider import load_scans
    c = np.load(sys.argv[1])
    T = np.asarray(json.load(open(sys.argv[2]))["frame"]["T_twin_from_recon"], float)
    r = {"prior_cells": 0, "verdict_gate": "unscored"}
    if len(c["xy"]):
        L = load_scans(sys.argv[3]) @ T[:3, :3].T + T[:3, 3]
        lo, hi = c["xy"].min(0) - 1, c["xy"].max(0) + 1
        L = L[(L[:, 0] > lo[0]) & (L[:, 0] < hi[0]) & (L[:, 1] > lo[1]) & (L[:, 1] < hi[1])]
        r = score(c["xy"], c["z"], float(c["cell"]), L)
    json.dump(r, open(sys.argv[4], "w"), indent=1)
    print(json.dumps(r))


def selfcheck():
    cell = 0.02
    g = np.stack(np.meshgrid(np.arange(50), np.arange(50), indexing="ij"), -1).reshape(-1, 2)
    xy = (g + 0.5) * cell
    z = np.zeros(len(xy))
    L = np.c_[xy, np.full(len(xy), 0.01)]                       # laser on the fill everywhere, 1 cm high
    r = score(xy, z, cell, L)
    assert r["confirmed_share_of_seen"] == 1.0 and r["verdict_gate"] == "scored" and abs(r["height_err_p95_m"] - 0.01) < 1e-9, r
    L2 = L.copy()
    L2[:400, 2] = -0.2                                          # a 0.16 m2 patch over a 20 cm drop
    r2 = score(xy, z, cell, L2)
    assert r2["cells_over_drop"] == 400 and 0.16 <= r2["largest_contradicted_blob_m2"] < 0.2, r2
    r3 = score(xy, z, cell, L[:100])                            # the laser sees 4%: unscored
    assert r3["verdict_gate"] == "unscored", r3
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
