"""Where can robots go in a twin: points against free_floor, and the longest straight free strip.

    python floor_report.py TWIN_DIR [--points x,y x,y ...] [--width 1.2]     (RTOS_ARTIFACTS for the collider)
    python floor_report.py                                                    self-check

For each point: inside free_floor or not, and the collider height straight below (twin frame). strip_floor gives the
sealed floor metric (twin_metrics.floor_metrics: holes, widest crack) over the strip's footprint, the floor a carrying
pair actually walks on. The longest strip is
the longest straight path, over headings every 5 degrees, that the centre of a body of the given width (default 1.2 m,
a CooHOI pair with a box) can travel with free_floor on every side within half the width (5 cm raster). Prints JSON.
"""
import json
import os
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from twin_metrics import inside  # noqa: E402

CELL = 0.05


def raster(polys):
    allp = np.concatenate([np.asarray(p, float) for p in polys])
    lo, hi = allp.min(0) - 1, allp.max(0) + 1
    nx, ny = np.ceil((hi - lo) / CELL).astype(int)
    gx, gy = np.meshgrid(lo[0] + (np.arange(nx) + 0.5) * CELL, lo[1] + (np.arange(ny) + 0.5) * CELL, indexing="ij")
    return inside(np.c_[gx.ravel(), gy.ravel()], polys).reshape(nx, ny), lo


def longest_strip(polys, width):
    """Longest straight centre path with free floor within width/2 on every side: lines every 5 degrees and every
    5 cm of offset, sampled every 5 cm in world coordinates; returns its length, heading and both end points."""
    free, lo = raster(polys)
    clear = ndimage.distance_transform_edt(free) * CELL  # distance to the nearest non-free cell
    ok = clear >= width / 2
    if not ok.any():
        return {"centre_path_m": 0.0, "heading_deg": None, "start_xy": None, "end_xy": None, "width_m": width}
    pts = np.argwhere(ok) * CELL + lo + CELL / 2
    c, rad = pts.mean(0), np.linalg.norm(pts - pts.mean(0), axis=1).max() + CELL
    t = np.arange(-rad, rad, CELL)
    best = (0.0, None, None, None)
    for deg in range(0, 180, 5):
        d = np.array([np.cos(np.radians(deg)), np.sin(np.radians(deg))])
        nrm = np.array([-d[1], d[0]])
        for off in np.arange(-rad, rad, CELL):
            xy = c + off * nrm + t[:, None] * d
            ij = np.floor((xy - lo) / CELL).astype(int)
            inside_r = (ij >= 0).all(1) & (ij[:, 0] < ok.shape[0]) & (ij[:, 1] < ok.shape[1])
            run = np.zeros(len(t), int)
            run[inside_r] = ok[ij[inside_r, 0], ij[inside_r, 1]]
            dd = np.diff(np.r_[0, run, 0])
            st, en = np.flatnonzero(dd == 1), np.flatnonzero(dd == -1)
            if len(st):
                k = np.argmax(en - st)
                L = (en[k] - st[k] - 1) * CELL
                if L > best[0]:
                    best = (L, deg, xy[st[k]], xy[en[k] - 1])
    L, deg, a_, b_ = best
    return {"centre_path_m": round(float(L), 2), "heading_deg": deg, "width_m": width,
            "start_xy": None if a_ is None else np.round(a_, 2).tolist(), "end_xy": None if b_ is None else np.round(b_, 2).tolist()}


def strip_polygon(strip):
    """The strip's footprint: its centre path widened by width/2 on each side."""
    a, b = np.asarray(strip["start_xy"], float), np.asarray(strip["end_xy"], float)
    d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
    n = np.array([-d[1], d[0]]) * strip["width_m"] / 2
    return [(a - n).tolist(), (b - n).tolist(), (b + n).tolist(), (a + n).tolist()]


def main():
    tdir = sys.argv[1]
    args = sys.argv[2:]
    width = float(args[args.index("--width") + 1]) if "--width" in args else 1.2
    pts = []
    if "--points" in args:
        for a in args[args.index("--points") + 1:]:
            if a.startswith("--"):
                break
            pts.append([float(v) for v in a.split(",")])
    t = json.load(open(os.path.join(tdir, "twin.json")))
    strip = longest_strip(t["free_floor"], width)
    out = {"twin": f"{t['scene']}/{t['version']}", "free_floor_cells": len(t["free_floor"]), "longest_strip": strip, "points": []}
    import trimesh
    from twin_metrics import down_hits, floor_metrics, raycasting_scene
    art = os.environ.get("RTOS_ARTIFACTS", os.path.expanduser("~/rtos-artifacts"))
    mesh = trimesh.load(os.path.join(art, "twins", t["scene"], t["version"], t["collider"]["file"]), force="mesh")
    scene, T = raycasting_scene(mesh), np.asarray(t["frame"]["T_twin_from_recon"], float)
    if strip["start_xy"] is not None:  # the sealed floor metric over the strip's footprint: what a walking pair crosses
        out["strip_floor"] = floor_metrics(scene, [strip_polygon(strip)], T)
    if pts:
        z = down_hits(scene, np.asarray(pts), T, top=2.5)
        ins = inside(np.asarray(pts), t["free_floor"])
        out["points"] = [{"xy": p, "in_free_floor": bool(i), "collider_z_below_m": None if np.isnan(h) else round(float(h), 3)}
                         for p, i, h in zip(pts, ins, z)]
    print(json.dumps(out, indent=1))


def selfcheck():
    strip = [[[0, 0], [10, 0], [10, 1.5], [0, 1.5]]]  # a 10 m by 1.5 m corridor
    s = longest_strip(strip, 1.2)
    assert 8.5 <= s["centre_path_m"] <= 9.0 and s["heading_deg"] == 0, s  # 10 m less half the width at each end
    assert abs(s["start_xy"][1] - 0.75) < 0.2 and 0.4 < min(s["start_xy"][0], s["end_xy"][0]) < 0.8, s
    assert longest_strip(strip, 2.0)["centre_path_m"] == 0.0, "too wide for the corridor"
    c, h = np.cos(np.radians(45)), np.sin(np.radians(45))
    diag = [[[0, 0], [8 * c, 8 * h], [8 * c - 1.5 * h, 8 * h + 1.5 * c], [-1.5 * h, 1.5 * c]]]  # 8 m along 45 degrees
    d = longest_strip(diag, 1.2)
    assert d["heading_deg"] == 45 and 6.4 <= d["centre_path_m"] <= 7.0, d
    poly = strip_polygon(s)
    assert inside(np.array([[5.0, 0.75]]), [poly])[0] and not inside(np.array([[5.0, 1.45]]), [poly])[0], poly
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
