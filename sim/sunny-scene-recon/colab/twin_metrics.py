"""Twin floor metrics and free floor (the eval part of twin_pack.py, kept apart so the lead can seal it).

    python twin_metrics.py      self-check

floor_metrics: rays cast straight down from 1.85 m on a 1 cm grid over free_floor, in the twin frame. A hit within
5 cm of z = 0 is floor; no hit, or a hit more than 5 cm below, is a hole (collider_floor_holes is their share);
floor_max_crack_m is the widest hole (largest inscribed square across hole cells); floor_z_median_err_m is the
median |z| of floor hits. free_rects (authored twins): candidate boxes minus 25 cm cells with anything 5 cm to 1.8 m
up. laser_free_floor (scanned twins): flat, obstacle-free laser ground the training cameras saw, independent of the
collider being scored.
"""
import numpy as np
from scipy import ndimage

CELL, TOP, TOL = 0.01, 1.85, 0.05  # 1 cm rays: a crack must be resolved below the 3 cm bar


def inside(pts, polys):
    """Even-odd test per polygon, OR over polygons (the rule check_twin.py uses)."""
    keep = np.zeros(len(pts), bool)
    for poly in polys:
        poly = np.asarray(poly, float)
        x, y, ins = pts[:, 0], pts[:, 1], np.zeros(len(pts), bool)
        for (x1, y1), (x2, y2) in zip(poly, np.roll(poly, -1, axis=0)):
            cross = (y1 > y) != (y2 > y)
            ins ^= cross & (x < x1 + (y - y1) * (x2 - x1) / np.where(y2 == y1, 1e-12, y2 - y1))
        keep |= ins
    return keep


def grid(polys, cell=CELL):
    """Cell centres covering the polygons' box: (xy, mask inside, shape)."""
    allp = np.concatenate([np.asarray(p, float) for p in polys])
    lo, hi = allp.min(0), allp.max(0)
    nx, ny = np.ceil((hi - lo) / cell).astype(int)
    gx, gy = np.meshgrid(lo[0] + (np.arange(nx) + 0.5) * cell, lo[1] + (np.arange(ny) + 0.5) * cell, indexing="ij")
    xy = np.c_[gx.ravel(), gy.ravel()]
    return xy, inside(xy, polys), (nx, ny)


def down_hits(scene, xy, T, top=None):
    """Height (twin frame) of the first collider hit straight down from top (default TOP) over each xy; nan where none."""
    top = TOP if top is None else top
    import open3d as o3d
    Ti = np.linalg.inv(T)
    o = np.c_[xy, np.full(len(xy), top)] @ Ti[:3, :3].T + Ti[:3, 3]
    d = np.tile(Ti[:3, :3] @ [0, 0, -1.0], (len(xy), 1))
    t = scene.cast_rays(o3d.core.Tensor(np.c_[o, d].astype(np.float32)))["t_hit"].numpy()
    return np.where(np.isfinite(t), top - t, np.nan)


def floor_metrics(scene, polys, T):
    xy, ins, shape = grid(polys)
    z = down_hits(scene, xy[ins], T)
    hole = np.isnan(z) | (z < -TOL)
    floor = ~hole & (np.abs(z) <= TOL)
    hm = np.zeros(len(xy), bool)
    hm[np.flatnonzero(ins)[hole]] = True
    edt = ndimage.distance_transform_cdt(hm.reshape(shape), metric="chessboard")  # 1 = a one-cell hole
    return {"collider_floor_holes": round(float(hole.mean()), 4),
            "floor_max_crack_m": round(float((2 * edt.max() - 1) * CELL) if edt.max() else 0.0, 3),
            "floor_z_median_err_m": round(float(np.median(np.abs(z[floor]))), 4) if floor.any() else None,
            "floor_lid_share": round(float((~hole & ~floor).mean()), 4), "floor_rays": int(ins.sum())}


def free_rects(scene, boxes, T, cell=0.25, band=(TOL, 1.8)):
    """Axis-aligned candidate boxes [x0, x1, y0, y1] -> polygons of the cells (cell m) with nothing in band above
    the floor, rows merged into runs. A cell whose rays miss stays in (a hole is the floor metric's job)."""
    out = []
    for x0, x1, y0, y1 in boxes:
        nx, ny = int(round((x1 - x0) / cell)), int(round((y1 - y0) / cell))
        k = int(round(cell / CELL))
        fx, fy = np.meshgrid(x0 + (np.arange(nx * k) + 0.5) * CELL, y0 + (np.arange(ny * k) + 0.5) * CELL, indexing="ij")
        z = down_hits(scene, np.c_[fx.ravel(), fy.ravel()], T).reshape(nx * k, ny * k)
        blocked = ((z > band[0]) & (z < band[1])).reshape(nx, k, ny, k).any((1, 3))
        for j in range(ny):
            i = 0
            while i < nx:
                if blocked[i, j]:
                    i += 1
                    continue
                s = i
                while i < nx and not blocked[i, j]:
                    i += 1
                xa, xb, ya, yb = x0 + s * cell, x0 + i * cell, y0 + j * cell, y0 + (j + 1) * cell
                out.append([[xa, ya], [xb, ya], [xb, yb], [xa, yb]])
    return out


def raycasting_scene(mesh):
    import open3d as o3d
    scene = o3d.t.geometry.RaycastingScene()
    scene.add_triangles(o3d.core.Tensor(np.asarray(mesh.vertices, np.float32)),
                        o3d.core.Tensor(np.asarray(mesh.faces, np.uint32)))
    return scene


def cell_polys(free, lo, cell):
    """Boolean grid (x index, y index) -> one rectangle per run of free cells along x in each row."""
    out = []
    for j in range(free.shape[1]):
        i = 0
        while i < free.shape[0]:
            if not free[i, j]:
                i += 1
                continue
            s = i
            while i < free.shape[0] and free[i, j]:
                i += 1
            xa, xb, ya, yb = lo[0] + s * cell, lo[0] + i * cell, lo[1] + j * cell, lo[1] + (j + 1) * cell
            out.append([[round(xa, 3), round(ya, 3)], [round(xb, 3), round(ya, 3)], [round(xb, 3), round(yb, 3)],
                        [round(xa, 3), round(yb, 3)]])
    return out


def laser_free_floor(Lt, cams_t, K_list, c2w_t, cell=0.25, flat=0.015, min_views=2, max_range=20.0):
    """Free floor from the laser scan (twin frame), independent of the collider: 25 cm cells with at least 30 laser
    points within 5 cm of z = 0 whose median is within flat of 0 and 90th percentile |z| within 2 cm, at most 2 laser
    points 5 cm to 1.8 m up, and the cell centre inside at least min_views training cameras' images within max_range
    (occlusion ignored). Returns (grid bool, lo)."""
    lo = cams_t[:, :2].min(0) - 3
    hi = cams_t[:, :2].max(0) + 3
    shape = tuple(np.ceil((hi - lo) / cell).astype(int))
    ij = np.floor((Lt[:, :2] - lo) / cell).astype(int)
    ok = (ij >= 0).all(1) & (ij[:, 0] < shape[0]) & (ij[:, 1] < shape[1])
    ij, z = ij[ok], Lt[ok, 2]
    key = ij[:, 0] * shape[1] + ij[:, 1]
    fl = np.abs(z) < TOL
    n_floor = np.bincount(key[fl], minlength=shape[0] * shape[1])
    n_band = np.bincount(key[(z > TOL) & (z < 1.8)], minlength=shape[0] * shape[1])
    med = np.full(shape[0] * shape[1], np.inf)
    p90 = np.full(shape[0] * shape[1], np.inf)
    order = np.argsort(key[fl], kind="stable")
    kf, zf = key[fl][order], np.abs(z[fl][order])
    zs = z[fl][order]
    bounds = np.flatnonzero(np.diff(np.r_[-1, kf, -2]))
    for a, b in zip(bounds[:-1], bounds[1:]):
        med[kf[a]] = abs(np.median(zs[a:b]))
        p90[kf[a]] = np.percentile(zf[a:b], 90)
    gx, gy = np.meshgrid(lo[0] + (np.arange(shape[0]) + 0.5) * cell, lo[1] + (np.arange(shape[1]) + 0.5) * cell, indexing="ij")
    P = np.c_[gx.ravel(), gy.ravel(), np.zeros(gx.size)]
    views = np.zeros(len(P), int)
    for (fx, fy, cx, cy, w, h), M in zip(K_list, c2w_t):
        pc = (P - M[:3, 3]) @ M[:3, :3]  # world -> camera (OpenCV)
        zc = pc[:, 2]
        u, v = fx * pc[:, 0] / np.maximum(zc, 1e-6) + cx, fy * pc[:, 1] / np.maximum(zc, 1e-6) + cy
        views += (zc > 0.3) & (zc < max_range) & (u >= 0) & (u < w) & (v >= 0) & (v < h)
    free = (n_floor >= 30) & (n_band <= 2) & (med <= flat) & (p90 <= 0.02) & (views >= min_views)
    return free.reshape(shape), lo


def selfcheck():
    import trimesh
    floor = trimesh.creation.box(extents=(4, 4, 0.1))
    floor.apply_translation((0, 0, -0.05))
    crate = trimesh.creation.box(extents=(0.5, 0.5, 0.5))
    crate.apply_translation((1.25, 1.25, 0.25))
    T = np.eye(4)
    scene = raycasting_scene(trimesh.util.concatenate([floor, crate]))
    polys = free_rects(scene, [[-1.5, 1.5, -1.5, 1.5]], T)
    xy, ins, _ = grid(polys)
    assert not inside(np.array([[1.2, 1.2]]), polys)[0] and inside(np.array([[0, 0]]), polys)[0], "crate cell kept"
    m = floor_metrics(scene, polys, T)
    assert m["collider_floor_holes"] == 0 and m["floor_max_crack_m"] == 0, m
    # a 15 cm crack across the floor: two slabs with a gap at x in [0.0, 0.15]
    a = trimesh.creation.box(extents=(2, 4, 0.1)); a.apply_translation((-1, 0, -0.05))
    b = trimesh.creation.box(extents=(1.85, 4, 0.1)); b.apply_translation((0.15 + 0.925, 0, -0.05))
    m = floor_metrics(raycasting_scene(trimesh.util.concatenate([a, b])), [[[-1.5, -1.5], [1.5, -1.5], [1.5, 1.5], [-1.5, 1.5]]], T)
    assert abs(m["floor_max_crack_m"] - 0.15) < 0.051 and 0.04 < m["collider_floor_holes"] < 0.06, m
    # the twin frame differs from the recon frame: floor at z = 0.4 in recon, T lowers it
    T2 = np.eye(4); T2[2, 3] = -0.4
    f2 = floor.copy(); f2.apply_translation((0, 0, 0.4))
    m = floor_metrics(raycasting_scene(f2), [[[-1, -1], [1, -1], [1, 1], [-1, 1]]], T2)
    assert m["collider_floor_holes"] == 0 and m["floor_z_median_err_m"] < 0.001, m
    # laser free floor: flat ground with a 1 m box, one camera 1.5 m up looking down the +x axis
    rng = np.random.default_rng(0)
    g = np.c_[rng.uniform(-3, 3, (200000, 2)), rng.normal(0, 0.003, 200000)]
    box = np.c_[rng.uniform(1, 2, (20000, 2)), rng.uniform(0, 1, 20000)]
    R = np.array([[0, -1, 0], [0, 0, -1], [1, 0, 0]], float).T  # columns are camera axes in the world: camera x right = -y world, y down = -z, z fwd = +x
    M = np.eye(4); M[:3, :3] = R; M[:3, 3] = [-2.9, 0, 1.5]
    R2 = np.diag([1.0, -1, -1]); M2 = np.eye(4); M2[:3, :3] = R2; M2[:3, 3] = [0, 0, 6]  # straight down
    free, lo = laser_free_floor(np.r_[g, box], np.array([M[:3, 3], M2[:3, 3]]), [(300, 300, 320, 240, 640, 480)] * 2, [M, M2])
    ij = lambda x, y: tuple(np.floor((np.array([x, y]) - lo) / 0.25).astype(int))
    assert free[ij(0.1, 0.1)] and not free[ij(1.5, 1.5)], "flat ground free, box cell blocked"
    polys = cell_polys(free, lo, 0.25)
    assert inside(np.array([[0.1, 0.1]]), polys)[0] and not inside(np.array([[1.5, 1.5]]), polys)[0]
    print("ok")


if __name__ == "__main__":
    selfcheck()
