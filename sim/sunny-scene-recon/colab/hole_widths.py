"""Diagnostic (not a scorer): the collider's floor holes over free_floor as connected components, by width.

    python hole_widths.py COLLIDER.ply TWIN.json OUT.json [FILL_cells.npz]

Same 1 cm downward rays and hole rule as twin_metrics.floor_metrics. Per component wider than 3 cm (the crack bar):
width (2 x chessboard distance - 1 cm, as floor_max_crack_m), area, centre, box, share of rays that hit nothing, and
with FILL_cells.npz (floor_fill.py) the distance to the nearest fill cell. Also the count of components 5 to 9 cm wide.
"""
import json
import sys

import numpy as np
from scipy import ndimage

from twin_metrics import CELL, TOL, down_hits, grid, raycasting_scene


def components(z, ins, shape):
    hole = (np.isnan(z) | (z < -TOL)) & ins
    H = hole.reshape(shape)
    edt = ndimage.distance_transform_cdt(H, metric="chessboard")
    lab, n = ndimage.label(H, structure=np.ones((3, 3)))
    out = []
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        m = lab[sl] == k
        w = (2 * int(edt[sl][m].max()) - 1) * CELL
        if w >= 0.04 - 1e-9:
            out.append((round(w, 3), k, sl, m))
    return hole, lab, sorted(out, key=lambda c: -c[0])


def main():
    import trimesh
    ply, tjson, out = sys.argv[1:4]
    t = json.load(open(tjson))
    T = np.asarray(t["frame"]["T_twin_from_recon"], float)
    xy, ins, shape = grid(t["free_floor"])
    z = np.full(len(xy), np.inf)
    z[ins] = down_hits(raycasting_scene(trimesh.load(ply, force="mesh")), xy[ins], T)
    hole, lab, comps = components(z, ins, shape)
    XY, NAN = xy.reshape(*shape, 2), np.isnan(z).reshape(shape)
    kd = None
    if len(sys.argv) > 4:
        from scipy.spatial import cKDTree
        kd = cKDTree(np.load(sys.argv[4])["xy"])
    rows = []
    for w, k, sl, m in comps:
        p = XY[sl][m]
        r = dict(width_m=w, area_m2=round(m.sum() * CELL ** 2, 3), cx=round(p[:, 0].mean(), 2), cy=round(p[:, 1].mean(), 2),
                 x=[round(p[:, 0].min(), 2), round(p[:, 0].max(), 2)], y=[round(p[:, 1].min(), 2), round(p[:, 1].max(), 2)],
                 nan_share=round(float(NAN[sl][m].mean()), 3))
        if kd is not None:
            r["d_fill_m"] = round(float(kd.query(p)[0].min()), 3)
        rows.append(r)
    res = dict(holes=round(float(hole[ins].mean()), 4), wide=len(rows),
               small_holes_5_to_9cm=sum(0.05 - 1e-9 <= r["width_m"] <= 0.09 + 1e-9 for r in rows), components=rows)
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "components"}))


def selfcheck():
    shape = (60, 60)
    ins = np.ones(shape[0] * shape[1], bool)
    z = np.zeros(shape)
    z[10:17, 10:17] = np.nan   # a 7 cm square: width 7 cm
    z[40:42, 40:50] = np.nan   # a 2 cm slot: under the bar, not listed
    z[30:35, 5:10] = -0.2      # 5 cm below the floor band: a hole
    _, _, comps = components(z.ravel(), ins, shape)
    assert [c[0] for c in comps] == [0.07, 0.05], comps
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
