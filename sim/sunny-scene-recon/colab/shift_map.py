"""Tile map of the sub-pixel shift between two renders, to tell a translation from a scale or roll.

    python shift_map.py A_i.png B_i.png [...]   per pair: fit dx = a + b (u - cx) + c (v - cy), same for dy
Uses diagnose.phase_shift (scout) on 256 px tiles at half-tile steps; tiles with little texture (sd under 0.03) or a shift
over 3 px are skipped. CX, CY: delivery_area's DSLR principal point (cards 28 to 31).
"""
import json
import sys

import numpy as np

from diagnose import load, phase_shift

T, CX, CY = 256, 1039.08, 688.02


def tiles(a, b):
    h, w = a.shape[:2]
    rows = []
    for y in range(0, h - T + 1, T // 2):
        for x in range(0, w - T + 1, T // 2):
            pa, pb = a[y:y + T, x:x + T], b[y:y + T, x:x + T]
            if pb.std() < 0.03:
                continue
            dx, dy = phase_shift(pa, pb, up=50)
            if abs(dx) < 3 and abs(dy) < 3:
                rows.append((x + T / 2 - CX, y + T / 2 - CY, dx, dy))
    return np.array(rows)


def fit(r):
    X = np.c_[np.ones(len(r)), r[:, 0], r[:, 1]]
    out = {}
    for k, col in (("dx", 2), ("dy", 3)):
        c, *_ = np.linalg.lstsq(X, r[:, col], rcond=None)
        out[k] = {"const": round(c[0], 3), "per_1000px_u": round(c[1] * 1000, 3), "per_1000px_v": round(c[2] * 1000, 3),
                  "resid_sd": round(float(np.std(r[:, col] - X @ c)), 3)}
    return out


if __name__ == "__main__":
    for a, b in zip(sys.argv[1::2], sys.argv[2::2]):
        r = tiles(load(a), load(b))
        print(a.split("/")[-1], "vs", b.split("/")[-1], "tiles", len(r), json.dumps(fit(r)), flush=True)
