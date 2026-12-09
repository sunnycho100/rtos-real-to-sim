"""Free floor without a laser (cards 20261208-21 and -22), checked against the laser free floor on many colliders.

    python collider_floor.py CALIB FLOOR_JSON SCAN_DIR FUSED.ply OUT.json COLLIDER.ply [COLLIDER.ply ...]
    python collider_floor.py                                                    self-check

Two arms build a free floor from points, in the twin frame of FLOOR_JSON (twin_pack.py floor's output; one frame per
scene, so every collider is scored on the same laser free floor):
  collider  each graded collider's own surface (1 cm samples)
  fused     the fused PatchMatch points, which every capture has and which do not depend on the collider graded
Points are thinned to one per 1 cm voxel, so counts are areas in cm2 at any density. A 25 cm cell is floor with at
least 30 cm2 of points within 5 cm of z = 0 (median within 1.5 cm, 90th percentile within 2 cm, which also bounds the
slope inside a cell) seen by 2 or more training cameras (the sealed laser_free_floor rule on those points), and is
blocked with more than 25 cm2 of points 5 cm to 1.8 m up. A hole in the floor has no points, so every non-blocked
cell the floor encloses is added back; holes on the floor's outer edge stay lost.
Card 22 adds the camera path: the operator stood at every photo and walked between consecutive ones (name order is
capture order), so ground within PATH_R of that polyline is walkable whatever was reconstructed there.
  path        path cells, plus the cells the path encloses, minus cells the fused points block
  path_union  the path floor and the fused floor together, enclosed again, minus blocked cells
Per collider: holes and crack (sealed floor_metrics) over the laser floor and over each arm's floor, the pass or fail
on the 0.05 holes and 0.03 m crack bars, and the share of the laser floor's hole rays inside each arm's floor.
"""
import json
import os
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from twin_metrics import TOL, cell_polys, down_hits, floor_metrics, grid, laser_free_floor, raycasting_scene  # noqa: E402

CELL, VOX, BLOCK_CM2, PATH_R = 0.25, 0.01, 25, 0.5
HOLES_BAR, CRACK_BAR = 0.05, 0.03


def thin(pts, vox=VOX):
    """One point per vox cube (its centre), so a point count is an area in vox^2."""
    return (np.unique(np.floor(pts / vox).astype(np.int64), axis=0) + 0.5) * vox


def band_counts(pts_t, lo, shape, cell=CELL):
    """Points 5 cm to 1.8 m up per cell (what blocks a body), on laser_free_floor's grid."""
    ij = np.floor((pts_t[:, :2] - lo) / cell).astype(int)
    ok = (ij >= 0).all(1) & (ij[:, 0] < shape[0]) & (ij[:, 1] < shape[1]) & (pts_t[:, 2] > TOL) & (pts_t[:, 2] < 1.8)
    return np.bincount(ij[ok, 0] * shape[1] + ij[ok, 1], minlength=shape[0] * shape[1]).reshape(shape)


def point_free(pts_t, cams_t, K_list, c2w_t):
    """Free floor (25 cm grid, lo) from thinned points: floor cells by the sealed rule, blocked cells out, enclosed in."""
    p = thin(pts_t)
    floor, lo = laser_free_floor(p[np.abs(p[:, 2]) < TOL], cams_t, K_list, c2w_t)  # floor points only: blocking below
    open_ = band_counts(p, lo, floor.shape) <= BLOCK_CM2
    # ponytail: enclosed cells skip the camera-view test (they sit inside floor that passed it)
    return ndimage.binary_fill_holes(floor & open_) & open_, lo


def path_cells(xy_path, lo, shape, r=PATH_R, cell=CELL):
    """Cells within r of the polyline through xy_path (sampled every 5 cm)."""
    seg = [a + (b - a) * f[:, None] for a, b in zip(xy_path[:-1], xy_path[1:])
           for f in [np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 0.05) + 1))]]
    q = np.vstack(seg) if seg else xy_path
    ij = np.floor((q - lo) / cell).astype(int)
    ok = (ij >= 0).all(1) & (ij[:, 0] < shape[0]) & (ij[:, 1] < shape[1])
    m = np.zeros(shape, bool); m[ij[ok, 0], ij[ok, 1]] = True
    k = int(np.ceil(r / cell)); yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
    return ndimage.binary_dilation(m, structure=(xx ** 2 + yy ** 2) * cell ** 2 <= r ** 2 + 1e-9)


def path_free(xy_path, open_, lo, also=None):
    """Path floor (optionally united with another floor), enclosed cells added, blocked cells removed."""
    f = path_cells(xy_path, lo, open_.shape) & open_
    if also is not None:
        f |= also
    return ndimage.binary_fill_holes(f) & open_


def agreement(free_a, free_l, laser_band):
    """Recall of the laser free floor, and the share of the arm's floor where the laser sees something standing."""
    return {"free_m2": round(float(free_a.sum()) * CELL ** 2, 2),
            "laser_recall": round(float((free_a & free_l).sum() / max(free_l.sum(), 1)), 4),
            "laser_obstacle_share": round(float((free_a & (laser_band > 2)).sum() / max(free_a.sum(), 1)), 4)}


def hole_rays_inside(scene, polys_l, T, free_a, lo):
    """Share of the laser floor's hole rays (1 cm, as floor_metrics) that fall inside the arm's free floor."""
    xy, ins, _ = grid(polys_l)
    xy = xy[ins]
    z = down_hits(scene, xy, T)
    h = xy[np.isnan(z) | (z < -TOL)]
    if not len(h):
        return None
    ij = np.clip(np.floor((h - lo) / CELL).astype(int), 0, np.array(free_a.shape) - 1)
    return round(float(free_a[ij[:, 0], ij[:, 1]].mean()), 4)


def verdict(m):
    return {"holes": m["collider_floor_holes"], "crack_m": m["floor_max_crack_m"],
            "pass_holes": m["collider_floor_holes"] <= HOLES_BAR, "pass_crack": m["floor_max_crack_m"] <= CRACK_BAR}


def main():
    import trimesh
    import compare_eval
    import score_robot as sr
    from splat_vs_collider import load_scans
    calib, fjson, scan_dir, fused, out = sys.argv[1:6]
    T = np.asarray(json.load(open(fjson))["frame"]["T_twin_from_recon"], float)
    rot, t = T[:3, :3], T[:3, 3]
    poses, intr = compare_eval.read_model(calib)
    names = sorted(poses)
    c2w_t = [T @ poses[n] for n in names]
    K_list = [(K[0, 0], K[1, 1], K[0, 2], K[1, 2], w, h) for K, w, h in (intr[n] for n in names)]
    cams_t = sr.camera_centres(os.path.join(calib, "images.txt")) @ rot.T + t
    L = load_scans(scan_dir) @ rot.T + t
    free_l, lo = laser_free_floor(L, cams_t, K_list, c2w_t)
    band_l = band_counts(L, lo, free_l.shape)
    polys_l = cell_polys(free_l, lo, CELL)
    fused_pts = np.asarray(trimesh.load(fused).vertices) @ rot.T + t
    free_f, lo_f = point_free(fused_pts, cams_t, K_list, c2w_t)
    assert np.allclose(lo, lo_f) and free_f.shape == free_l.shape
    open_f = band_counts(thin(fused_pts), lo, free_l.shape) <= BLOCK_CM2
    xy_path = np.array([M[:2, 3] for M in c2w_t])  # sorted names = capture order
    arms = {"fused": free_f, "path": path_free(xy_path, open_f, lo), "path_union": path_free(xy_path, open_f, lo, also=free_f)}
    r = {"laser_free_m2": round(float(free_l.sum()) * CELL ** 2, 2), **{a: agreement(f, free_l, band_l) for a, f in arms.items()}, "colliders": {}}
    for ply in sys.argv[6:]:
        scene = raycasting_scene(trimesh.load(ply, force="mesh"))
        row = {"laser": verdict(floor_metrics(scene, polys_l, T))}
        for arm, f in arms.items():
            row[arm] = dict(verdict(floor_metrics(scene, cell_polys(f, lo, CELL), T)), hole_rays_inside=hole_rays_inside(scene, polys_l, T, f, lo))
            row[arm]["same_verdicts"] = row[arm]["pass_holes"] == row["laser"]["pass_holes"] and row[arm]["pass_crack"] == row["laser"]["pass_crack"]
        r["colliders"][ply] = row
        print(ply, json.dumps(row))
    json.dump(r, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in r.items() if k != "colliders"}))


def selfcheck():
    # a 6 x 6 m floor seen from above, a 1 m hole in the middle, a 1 m box near a corner, a 4 cm2 floater over open floor
    g = np.arange(-3, 3, 0.005) + 0.0025  # 0.5 cm points: thinning must bring counts back to cm2
    x, y = np.meshgrid(g, g, indexing="ij")
    keep = ~((np.abs(x) < 0.5) & (np.abs(y) < 0.5))
    floor = np.c_[x[keep], y[keep], np.zeros(keep.sum())]
    bx, by = np.meshgrid(np.arange(1.5, 2.5, 0.01), np.arange(1.5, 2.5, 0.01), indexing="ij")
    box = np.c_[bx.ravel(), by.ravel(), np.full(bx.size, 1.0)]
    floater = np.c_[np.full(4, -2.1), -2.1 + 0.01 * np.arange(4), np.full(4, 0.6)]
    pts = np.r_[floor, box, floater]
    assert len(thin(np.r_[floor[:4], floor[:4] + 0.001])) == len(thin(floor[:4]))
    cams = np.array([[-2.0, 0, 3], [2.0, 0, 3], [0, 0, 3]])
    M = np.eye(4); M[:3, :3] = np.diag([1.0, -1.0, -1.0])  # looking straight down
    c2w, K = [], []
    for c in cams:
        m = M.copy(); m[:3, 3] = c; c2w.append(m); K.append((300.0, 300.0, 500.0, 500.0, 1000, 1000))
    free, lo = point_free(pts, cams, K, c2w)
    at = lambda px, py: free[int((px - lo[0]) / CELL), int((py - lo[1]) / CELL)]
    assert at(0.0, 0.0), "the enclosed hole is kept, so the holes bar sees it"
    assert not at(2.0, 2.0), "the box blocks its cells"
    assert at(-2.0, -2.0), "a 4 cm2 floater does not block a cell"
    a = agreement(free, free, np.zeros_like(free, int))
    assert a["laser_recall"] == 1.0 and a["laser_obstacle_share"] == 0.0, a
    # a square walk around the hole encloses it even with the floor points removed there and on its rim
    ring = np.array([[-1.5, -1.5], [1.5, -1.5], [1.5, 1.5], [-1.5, 1.5], [-1.5, -1.5]])
    open_ = np.ones_like(free); open_[int((2.0 - lo[0]) / CELL), int((2.0 - lo[1]) / CELL)] = False
    pf = path_free(ring, open_, lo)
    pat = lambda px, py: pf[int((px - lo[0]) / CELL), int((py - lo[1]) / CELL)]
    assert pat(0.0, 0.0) and pat(1.5, 0.0) and pat(1.9, 0.0) and not pat(2.4, 0.0), "enclosed, on the path, within 0.5 m (2 cells), beyond"
    assert not path_free(ring, open_, lo)[int((2.0 - lo[0]) / CELL), int((2.0 - lo[1]) / CELL)], "blocked cell stays out"
    assert verdict({"collider_floor_holes": 0.05, "floor_max_crack_m": 0.031}) == {"holes": 0.05, "crack_m": 0.031, "pass_holes": True, "pass_crack": False}
    print("ok", int(free.sum()), "free cells")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
