"""Fill the collider floor where the capture never saw the ground, and its small cracks, with planes fitted to the
surrounding measured floor (replaces fill_cracks.py's Poisson triangles, which sit 3 cm or more off the floor).

    python floor_fill.py BASE.ply IMAGES.txt T_JSON OUT.ply [REPORT.json]     (trimesh, scipy; also REPORT_cells.npz)
    python floor_fill.py                                                       self-check

BASE is the TSDF collider (measured surface only). In the twin frame (T_JSON holds T_twin_from_recon, as twin.json
does), on a 5 cm raster: occupied = any BASE vertex from -0.3 to 2.5 m; floor = cells with BASE vertices within 15 cm of
z = 0 and none above that (wall feet and box edges are not floor).
Two kinds of empty connected region are filled (docs/research/critic_floor_fill.md):
  capture  a region holding a camera centre, clipped to the camera centres' convex hull grown by 1 m (REACH=hull) or
           to the union of disks around each camera of its ground blind distance plus 0.5 m (REACH=blind: the floor
           it cannot see from where it stands, from its pose and intrinsics); the ground a tripod or a person stood
           on is known free, ground far from every standpoint is not; the clip also bounds a region that runs out to
           the raster border
  crack    any other region under 0.5 m2 that does not touch the raster border (cracks between measured patches)
Each region gets a plane fitted (least squares, 2 rounds dropping residuals over 2 cm) to the floor cells on its
0.5 m ring (FILL_MODE=flat: the ring's median height instead, for comparison); a region whose ring median residual
is over 2 cm, or whose fill would leave a step over 3 cm (99th percentile) at the ring, is left open and reported
(STEP_GUARD=local instead leaves open only the fill within 0.25 m of a seam cell with a step over 3 cm; STEP_GUARD=
signed only the fill within 0.25 m of a seam cell over 3 cm BELOW the plane, a drop; a seam cell above it is a riser). The fill also
reaches one cell under neighbouring floor cells, 5 mm below the plane, so downward rays find no seam. Two triangles
per run of cells along x on one plane are added in the recon frame. RASTER=rays (with FILL_CELL, default 0.05 m) takes
each cell from the first BASE hit straight down from 1.85 m at its centre instead of from the vertices in it. REPORT.json gets per-region area, kind, plane tilt and ring residual, and the
step between the fill and the measured floor at the ring (99th percentile and max).
"""
import json
import sys

import numpy as np
from scipy import ndimage
from scipy.spatial import ConvexHull, Delaunay

import os  # noqa: E402
BAND, LOW, HIGH, CRACK_M2, RING_M, HULL_GROW_M, RES_MAX, STEP_MAX = 0.15, -0.3, 2.5, 0.5, 0.5, 1.0, 0.02, 0.03
RASTER = os.environ.get("RASTER", "vertex")  # vertex: cells from BASE vertices; rays: from downward rays on the BASE triangles
CELL = float(os.environ.get("FILL_CELL", "0.05"))
MODE = os.environ.get("FILL_MODE", "plane")  # plane: least-squares plane on the ring; flat: the ring's median height
REACH = os.environ.get("REACH", "hull")  # hull: camera hull grown by 1 m; blind: each camera's ground blind distance + 0.5 m
BLIND_MARGIN_M, BLIND_CAP_M = 0.5, 6.0
STEP_GUARD = os.environ.get("STEP_GUARD", "region")  # region: a step over 3 cm leaves the whole region open; local: only cells within 0.25 m of it; signed: only next to a drop
LOCAL_KEEP_OUT_M = 0.25
EVIDENCE = os.environ.get("EVIDENCE", "none")  # photometric|geometric: also fill gaps the PatchMatch depth maps show as floor
DEPTH_DIR = os.environ.get("DEPTH_DIR", "")  # COLMAP stereo/depth_maps/<image folder>


def fit_plane(xy, z):
    """z = a x + b y + c, two rounds dropping residuals over 2 cm; (coeffs, median abs residual)."""
    A = np.c_[xy, np.ones(len(xy))]
    keep = np.ones(len(z), bool)
    for _ in range(2):
        if keep.sum() < 3:
            break
        c = np.linalg.lstsq(A[keep], z[keep], rcond=None)[0]
        r = np.abs(A @ c - z)
        keep = r <= max(RES_MAX, np.percentile(r, 50))
    c = np.linalg.lstsq(A[keep], z[keep], rcond=None)[0] if keep.sum() >= 3 else np.r_[0.0, 0.0, np.median(z)]
    return c, float(np.median(np.abs(A @ c - z)))


def blind_radius(c2w, K, w, h, floor_z=0.0):
    """Ground distance from a camera's foot inside which it cannot see the floor: camera height over the tangent of
    its lowest image ray's angle below horizontal (twin frame, z up; OpenCV camera axes in c2w)."""
    corners = np.array([[0, 0], [w, 0], [0, h], [w, h], [w / 2, h]], float)
    rays = np.c_[(corners[:, 0] - K[0, 2]) / K[0, 0], (corners[:, 1] - K[1, 2]) / K[1, 1], np.ones(5)] @ c2w[:3, :3].T
    rays /= np.linalg.norm(rays, axis=1, keepdims=True)
    down = -rays[:, 2].min()  # sine of the steepest downward angle
    hgt = c2w[2, 3] - floor_z
    if down <= 0.01 or hgt <= 0:
        return BLIND_CAP_M
    return float(min(hgt * np.sqrt(1 - down * down) / down, BLIND_CAP_M))


def plan(v_twin, cams_xy, radii=None, hit=None, out=None):
    """hit (RASTER=rays): xy -> height of the first BASE hit straight down (nan where none), one ray per cell centre.
    out: a dict that gets the raster (occ, flo, fz, gx, gy), for evidence()."""
    lo = np.minimum(v_twin[:, :2].min(0), cams_xy.min(0)) - 1.0
    hi = np.maximum(v_twin[:, :2].max(0), cams_xy.max(0)) + 1.0
    shape = tuple(np.ceil((hi - lo) / CELL).astype(int))
    gx, gy = np.meshgrid(lo[0] + (np.arange(shape[0]) + 0.5) * CELL, lo[1] + (np.arange(shape[1]) + 0.5) * CELL, indexing="ij")
    if hit is not None:  # the cell is what its centre ray meets first: a triangle gap is empty even beside vertices
        zr = hit(np.c_[gx.ravel(), gy.ravel()]).reshape(shape)
        occ = np.isfinite(zr) & (zr > LOW)
        flo = occ & (np.abs(zr) < BAND)
        fz = np.where(flo, zr, np.nan)
    else:
        ij = np.floor((v_twin[:, :2] - lo) / CELL).astype(int)
        z = v_twin[:, 2]
        occ = np.zeros(shape, bool)
        s = (z > LOW) & (z < HIGH)
        occ[ij[s, 0], ij[s, 1]] = True
        fsel = np.abs(z) < BAND
        above = np.zeros(shape, bool)  # anything over the floor band: wall feet and box edges are not floor
        a = (z >= BAND) & (z < HIGH)
        above[ij[a, 0], ij[a, 1]] = True
        flo = np.zeros(shape, bool)
        flo[ij[fsel, 0], ij[fsel, 1]] = True
        flo &= ~above
        # per floor cell height: the highest floor vertex (what a foot or a downward ray meets)
        fz = np.full(shape, -np.inf)
        np.maximum.at(fz, (ij[fsel, 0], ij[fsel, 1]), z[fsel])
        fz[~flo] = np.nan
    hull = Delaunay(cams_xy[ConvexHull(cams_xy).vertices]) if len(cams_xy) >= 3 else None
    # grow the hull by HULL_GROW_M: distance from each cell to the hull region
    in_hull = hull.find_simplex(np.c_[gx.ravel(), gy.ravel()]).reshape(shape) >= 0 if hull is not None else np.zeros(shape, bool)
    near_hull = ndimage.distance_transform_edt(~in_hull) * CELL <= HULL_GROW_M
    if radii is not None:  # REACH=blind: union of per-camera disks instead of the grown hull
        near_hull = np.zeros(shape, bool)
        for (cx, cy), r in zip(cams_xy, radii):
            near_hull |= np.hypot(gx - cx, gy - cy) <= r + BLIND_MARGIN_M
    if out is not None:
        out.update(occ=occ, flo=flo, fz=fz, gx=gx, gy=gy)
    lab, n = ndimage.label(~occ)
    border = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}
    cam_ij = np.floor((cams_xy - lo) / CELL).astype(int)
    with_cam = set(lab[cam_ij[:, 0], cam_ij[:, 1]]) - {0}
    sizes = ndimage.sum(np.ones(shape), lab, index=np.arange(1, n + 1)) * CELL * CELL
    ring = max(1, int(round(RING_M / CELL)))
    pad = ring + int(np.ceil(LOCAL_KEEP_OUT_M / CELL)) + 2
    full = (occ, flo, fz, gx, gy, near_hull)
    cells, regions = [], []
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        kind = "capture" if k in with_cam else ("crack" if sizes[k - 1] < CRACK_M2 and k not in border else None)
        if kind is None:
            continue
        # work in the region's box plus the ring and keep-out margin (a full-grid pass per region is too slow at 2 cm)
        o = [max(s.start - pad, 0) for s in sl]
        box = tuple(slice(a, min(s.stop + pad, m)) for a, s, m in zip(o, sl, shape))
        _, flo_b, fz_b, gx_b, gy_b, near_b = (f[box] for f in full)
        reg = lab[box] == k
        if kind == "capture":
            reg &= near_b
        if not reg.any():
            continue
        rng = ndimage.binary_dilation(reg, iterations=ring) & ~reg & flo_b
        if rng.sum() < 10:
            regions.append({"kind": kind, "area_m2": round(float(reg.sum()) * CELL * CELL, 3), "filled": False, "why": "no floor ring"})
            continue
        coef, res = fit_plane(np.c_[gx_b[rng], gy_b[rng]], fz_b[rng])
        if MODE == "flat":
            coef = np.r_[0.0, 0.0, np.median(fz_b[rng])]
            res = float(np.median(np.abs(fz_b[rng] - coef[2])))
        info = {"kind": kind, "area_m2": round(float(reg.sum()) * CELL * CELL, 3), "ring_residual_m": round(res, 4),
                "tilt_deg": round(float(np.degrees(np.arctan(np.hypot(coef[0], coef[1])))), 2)}
        if res > RES_MAX:
            regions.append(dict(info, filled=False, why="ring not planar"))
            continue
        seam = ndimage.binary_dilation(reg, iterations=1) & ~reg & flo_b
        pz = coef[0] * gx_b + coef[1] * gy_b + coef[2]
        step = np.abs(fz_b[seam] - pz[seam]) if seam.any() else np.zeros(1)
        info.update(ring_step_p99_m=round(float(np.percentile(step, 99)), 4), ring_step_max_m=round(float(step.max()), 4))
        dz = fz_b[seam] - pz[seam]
        info.update(seam_cells=int(seam.sum()), seam_up_over_3cm=int((dz > STEP_MAX).sum()), seam_down_over_3cm=int((dz < -STEP_MAX).sum()))
        if STEP_GUARD in ("local", "signed"):  # leave open only the fill next to a bad seam cell; the step stays visible
            bad = np.zeros(reg.shape, bool)
            # signed: a seam cell above the plane is a riser the fill meets (a kerb, a low obstacle); only a seam cell
            # below the plane is a drop, where a fill at plane height would hang over nothing (critic section 3)
            bad[seam] = (fz_b[seam] - pz[seam] < -STEP_MAX) if STEP_GUARD == "signed" else (np.abs(fz_b[seam] - pz[seam]) > STEP_MAX)
            if bad.any():
                near_bad = ndimage.distance_transform_edt(~bad) * CELL <= LOCAL_KEEP_OUT_M
                info["left_open_m2"] = round(float((reg & near_bad).sum()) * CELL * CELL, 3)
                reg = reg & ~near_bad
                seam = seam & ~bad
            if not reg.any():
                regions.append(dict(info, filled=False, why="step at the ring everywhere"))
                continue
            step = np.abs(fz_b[seam] - pz[seam]) if seam.any() else np.zeros(1)
            if STEP_GUARD == "signed":  # the risers left are steps up from the fill, not gaps
                step = np.maximum(pz[seam] - fz_b[seam], 0) if seam.any() else np.zeros(1)
            info.update(ring_step_p99_m=round(float(np.percentile(step, 99)), 4), ring_step_max_m=round(float(step.max()), 4),
                        area_m2=round(float(reg.sum()) * CELL * CELL, 3))
        elif np.percentile(step, 99) > STEP_MAX:  # a fill that would add a step a foot catches on stays open
            regions.append(dict(info, filled=False, why="step at the ring"))
            continue
        info["filled"] = True
        regions.append(info)
        ii, jj = np.nonzero(reg)
        si, sj = np.nonzero(seam)
        pz_r, pz_s = pz[ii, jj], pz[si, sj]
        ii, jj, si, sj = ii + o[0], jj + o[1], si + o[0], sj + o[1]
        pid = np.r_[np.full(len(ii), 2 * k), np.full(len(si), 2 * k + 1)]  # one plane per region, its skirt another
        cells.append(np.c_[np.r_[ii, si], np.r_[jj, sj], np.r_[pz_r, pz_s - 0.005], np.tile(coef[:2], (len(pid), 1)), pid])
    cells = np.concatenate(cells) if cells else np.zeros((0, 6))
    return cells, lo, regions


def read_depth(path):
    """A COLMAP depth map (.bin) as an (h, w) float array; 0 where PatchMatch gave no depth."""
    with open(path, "rb") as f:
        w, h, c = (int(x) for x in f.read(64).split(b"&")[:3])
        f.seek(0)
        f.read(len(f"{w}&{h}&{c}&".encode()))
        a = np.fromfile(f, np.float32)
    return a.reshape((w, h, c), order="F").transpose(1, 0, 2).squeeze()


def local_planes(flo, fz, gx, gy, size):
    """Least-squares plane z = a x + b y + c over the floor cells in a size x size window around every cell, from
    windowed moments (x, y relative to the cell); (a, b, c at the cell, floor cell count, residual std)."""
    w = flo.astype(float)
    S = lambda q: ndimage.uniform_filter(q, size, mode="constant") * size * size  # noqa: E731
    X, Y, Z = np.where(flo, gx, 0.0), np.where(flo, gy, 0.0), np.where(flo, fz, 0.0)
    n, sx, sy, sz = S(w), S(X), S(Y), S(Z)
    sxx, sxy, syy, sxz, syz, szz = S(X * X), S(X * Y), S(Y * Y), S(X * Z), S(Y * Z), S(Z * Z)
    m = np.maximum(n, 1)
    # centre the moments on the cell so the solve is well conditioned
    cx, cy = gx, gy
    mx, my, mz = sx / m - cx, sy / m - cy, sz / m
    cxx = sxx / m - 2 * cx * sx / m + cx * cx - mx * mx
    cyy = syy / m - 2 * cy * sy / m + cy * cy - my * my
    cxy = sxy / m - cx * sy / m - cy * sx / m + cx * cy - mx * my
    cxz = sxz / m - cx * sz / m - mx * mz
    cyz = syz / m - cy * sz / m - my * mz
    det = cxx * cyy - cxy * cxy
    ok = det > 1e-12
    a = np.where(ok, (cxz * cyy - cyz * cxy) / np.where(ok, det, 1), 0.0)
    b = np.where(ok, (cyz * cxx - cxz * cxy) / np.where(ok, det, 1), 0.0)
    c = mz - a * mx - b * my  # plane height at the cell centre
    var = szz / m - mz * mz - (a * cxz + b * cyz)
    return a, b, c, n, np.sqrt(np.maximum(var, 0))


def evidence(ras, cells, views, diag=False):
    """Empty cells near measured floor that the photos show as floor (critic_floor_fill.md sections 3 and 5). The cell
    gets the plane fitted to the floor cells within RING_M (a quarter of that window measured, residual std at most
    RES_MAX). Per training view seeing it at least 5 degrees down: the depth map pixel back-projected must land within
    one cell (xy) and 2 cm (height) of the cell's point to confirm it; landing more than 10 cm beyond it vetoes the cell
    (a drop, a pit); landing beyond by less counts against. Filled when at least 2 views confirm, more confirm than
    count against, and none veto. views: [(depth map (h, w), c2w, K, w, h)] in the frame of ras (rigid to the maps').
    Returns (cells like plan's, report); diag also returns per-candidate (i, j, pos, neg, veto, pos_over_12m)."""
    occ, flo, fz, gx, gy = (ras[k] for k in ("occ", "flo", "fz", "gx", "gy"))
    empty = ~occ
    empty[cells[:, 0].astype(int), cells[:, 1].astype(int)] = False
    size = 2 * int(round(RING_M / CELL)) + 1
    a, b, c, n, sd = local_planes(flo, np.nan_to_num(fz), gx, gy, size)
    cand = empty & (n >= size * size / 4) & (sd <= RES_MAX)
    ii, jj = np.nonzero(cand)
    P = np.c_[gx[ii, jj], gy[ii, jj], c[ii, jj]]
    pos, neg, veto, far = (np.zeros(len(P), int) for _ in range(4))
    for D, M, K, w, h in views:
        rel = P - M[:3, 3]
        rng_ = np.linalg.norm(rel, axis=1)
        down = -rel[:, 2] / np.maximum(rng_, 1e-9)  # sine of the angle the view looks down at the cell
        pc = rel @ M[:3, :3]
        zc = pc[:, 2]
        sx, sy = D.shape[1] / w, D.shape[0] / h
        u = (K[0, 0] * pc[:, 0] / np.maximum(zc, 1e-6) + K[0, 2]) * sx
        v = (K[1, 1] * pc[:, 1] / np.maximum(zc, 1e-6) + K[1, 2]) * sy
        ui, vi = np.floor(u).astype(int), np.floor(v).astype(int)
        ok = (zc > 0.1) & (down >= np.sin(np.radians(5))) & (ui >= 0) & (vi >= 0) & (ui < D.shape[1]) & (vi < D.shape[0])
        d = np.zeros(len(P))
        d[ok] = D[vi[ok], ui[ok]]
        seen = ok & (d > 0)
        # back-project the pixel centre at its depth (twin frame)
        ray = np.c_[((ui + 0.5) / sx - K[0, 2]) / K[0, 0], ((vi + 0.5) / sy - K[1, 2]) / K[1, 1], np.ones(len(P))]
        Xw = (ray * d[:, None]) @ M[:3, :3].T + M[:3, 3]
        hit = seen & (np.hypot(Xw[:, 0] - P[:, 0], Xw[:, 1] - P[:, 1]) <= CELL) & (np.abs(Xw[:, 2] - P[:, 2]) <= 0.02)
        beyond = seen & ~hit & (d > zc)
        pos += hit
        far += hit & (d > 12.0)
        veto += beyond & (d - zc > 0.10)
        neg += beyond
    keep = (pos >= 2) & (pos > neg) & (veto == 0)
    base = 10 ** 9  # one plane id per cell: no run merges it with a neighbour
    k_i, k_j = ii[keep], jj[keep]
    new = np.c_[k_i, k_j, c[k_i, k_j], a[k_i, k_j], b[k_i, k_j], base + np.arange(keep.sum())]
    A = CELL * CELL
    rep = {"candidate_m2": round(len(P) * A, 2), "filled_m2": round(int(keep.sum()) * A, 2),
           "vetoed_m2": round(int(((veto > 0) & (pos >= 2) & (pos > neg)).sum()) * A, 2),
           "confirmed_over_12m_share": round(float(far[keep].sum() / max(pos[keep].sum(), 1)), 3), "views": len(views)}
    if diag:
        return new, rep, (ii, jj, pos, neg, veto, far)
    return new, rep


def patch(cells, lo):
    """Cells (i, j, centre z, plane dz/dx, dz/dy, plane id) -> two triangles per run of cells along x on one plane, in
    the twin frame; corner heights follow the plane, so a run is exact and the triangle count stays small at 2 cm."""
    c = cells[np.lexsort((cells[:, 0], cells[:, 5], cells[:, 1]))]
    i, j = c[:, 0].astype(int), c[:, 1].astype(int)
    new = np.r_[True, (np.diff(i) != 1) | (np.diff(j) != 0) | (np.diff(c[:, 5]) != 0)]
    s = np.flatnonzero(new)
    e = np.r_[s[1:], len(c)] - 1
    x0, x1, y0 = lo[0] + i[s] * CELL, lo[0] + (i[e] + 1) * CELL, lo[1] + j[s] * CELL
    xc, yc, zc, a, b = x0 + CELL / 2, y0 + CELL / 2, c[s, 2], c[s, 3], c[s, 4]
    z = lambda x, y: zc + a * (x - xc) + b * (y - yc)  # noqa: E731
    v = np.stack([np.c_[x0, y0, z(x0, y0)], np.c_[x1, y0, z(x1, y0)], np.c_[x1, y0 + CELL, z(x1, y0 + CELL)],
                  np.c_[x0, y0 + CELL, z(x0, y0 + CELL)]], 1).reshape(-1, 3)
    base = np.arange(len(s))[:, None] * 4
    return v, np.concatenate([base + [0, 1, 2], base + [0, 2, 3]])


def cameras(images_txt):
    """[(c2w 4x4, K, w, h)] from a COLMAP text model (cameras.txt beside images.txt, PINHOLE)."""
    from scipy.spatial.transform import Rotation
    cams = {}
    for l in open(os.path.join(os.path.dirname(images_txt), "cameras.txt")):
        if l.strip() and not l.startswith("#"):
            f = l.split()
            fx, fy, cx, cy = map(float, f[4:8])
            cams[f[0]] = (np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]]), int(f[2]), int(f[3]))
    lines = [l for l in open(images_txt).read().rstrip("\n").splitlines() if not l.startswith("#")]
    out = []
    for l in lines[::2]:
        f = l.split()
        q, t = list(map(float, f[1:5])), np.array(list(map(float, f[5:8])))
        R = Rotation.from_quat([q[1], q[2], q[3], q[0]]).as_matrix()
        M = np.eye(4)
        M[:3, :3], M[:3, 3] = R.T, -R.T @ t
        out.append((M,) + cams[f[8]])
    return out


def camera_centres(images_txt):
    return np.array([c[0][:3, 3] for c in cameras(images_txt)])


def training_views(images, cam_list, kind):
    """[(depth map, c2w, K, w, h)] for the training photos: every 8th by name is held out (recon.sh, compare_eval)."""
    names = [l.split()[9] for l in open(images).read().rstrip("\n").splitlines() if not l.startswith("#")][::2]
    held = set(sorted(names)[::8])
    return [(read_depth(os.path.join(DEPTH_DIR, f"{nm}.{kind}.bin")), M, K, w, h)
            for nm, (M, K, w, h) in zip(names, cam_list) if nm not in held]


def main():
    import trimesh
    base, images, tjson, out = sys.argv[1:5]
    T = np.asarray(json.load(open(tjson))["frame"]["T_twin_from_recon"], float)
    assert np.allclose(T[:3, :3].T @ T[:3, :3], np.eye(3), atol=1e-6), "T must be rigid: depth maps are metric z-depth"
    mesh = trimesh.load(base, force="mesh")
    v_t = mesh.vertices @ T[:3, :3].T + T[:3, 3]
    cam_list = [(T @ M, K, w, h) for M, K, w, h in cameras(images)]
    cams = np.array([c[0][:3, 3] for c in cam_list])
    radii = [blind_radius(*c) for c in cam_list] if REACH == "blind" else None
    hit = None
    if RASTER == "rays":
        from twin_metrics import down_hits, raycasting_scene
        scene = raycasting_scene(mesh)
        hit = lambda xy: down_hits(scene, xy, T)  # noqa: E731  first hit from twin_metrics.TOP (1.85 m) down
    ras = {}
    cells, lo, regions = plan(v_t, cams[:, :2], radii, hit, ras)
    ev = None
    if EVIDENCE != "none":  # training views only: every 8th photo by name is held out (recon.sh, compare_eval)
        views = training_views(images, cam_list, EVIDENCE)
        more, ev = evidence(ras, cells, views)
        cells = np.r_[cells, more]
    pv, pf = patch(cells, lo)
    Ti = np.linalg.inv(T)
    merged = trimesh.Trimesh(np.r_[mesh.vertices, pv @ Ti[:3, :3].T + Ti[:3, 3]], np.r_[mesh.faces, pf + len(mesh.vertices)], process=False)
    merged.export(out)
    filled = [r for r in regions if r.get("filled")]
    rep = {"raster": RASTER, "cell_m": CELL, "reach": REACH, "evidence": ev, "blind_radius_m": None if radii is None else [round(float(np.min(radii)), 2), round(float(np.median(radii)), 2), round(float(np.max(radii)), 2)],
           "filled_m2_capture": round(sum(r["area_m2"] for r in filled if r["kind"] == "capture"), 2),
           "filled_m2_crack": round(sum(r["area_m2"] for r in filled if r["kind"] == "crack"), 2),
           "regions_filled": len(filled), "regions_skipped": len(regions) - len(filled), "fill_faces": int(len(pf)),
           "ring_step_p99_m": max((r["ring_step_p99_m"] for r in filled), default=None),
           "ring_step_max_m": max((r["ring_step_max_m"] for r in filled), default=None),
           "regions": sorted(regions, key=lambda r: -r["area_m2"])[:30]}
    if len(sys.argv) > 5:
        json.dump(rep, open(sys.argv[5], "w"), indent=1)
        np.savez(sys.argv[5].replace(".json", "_cells.npz"), xy=np.c_[lo[0] + (cells[:, 0] + 0.5) * CELL,
                 lo[1] + (cells[:, 1] + 0.5) * CELL], z=cells[:, 2], cell=CELL)  # for fill_check.py (scoring only)
    print(json.dumps({k: v for k, v in rep.items() if k != "regions"}))


def xy_area(v, f):
    """Total triangle area projected on the xy plane."""
    a, b, c = v[f[:, 0], :2], v[f[:, 1], :2], v[f[:, 2], :2]
    u, w = b - a, c - a
    return float(np.abs(u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]).sum() / 2)


def selfcheck():
    rng = np.random.default_rng(0)
    g = rng.uniform(-10, 10, (2000000, 2))  # dense enough that no 5 cm cell is empty by chance
    tilt = 0.01 * g[:, 0]                                   # a 1% slope
    hole = (np.abs(g[:, 0]) < 2) & (np.abs(g[:, 1]) < 2)    # unseen ground around the cameras
    crack = (np.abs(g[:, 0] - 6) < 0.08) & (np.abs(g[:, 1] + 5) < 1.0)  # a 16 cm by 2 m crack
    outside = (g[:, 0] < -6) & (g[:, 1] > 6)                # an unseen corner joined to the border: never filled
    lane = (np.abs(g[:, 1]) < 1) & (g[:, 0] > 0)            # an unseen lane from the cameras out to the border
    keep = ~hole & ~crack & ~outside & ~lane
    v = np.r_[np.c_[g[keep], tilt[keep] + rng.normal(0, 0.003, keep.sum())],
              np.c_[rng.uniform(5, 6, (20000, 2)), rng.uniform(0, 1, 20000)]]  # a 1 m box
    cams = np.array([[0.5, 0.5], [-0.5, -0.2], [0.3, -0.8], [-0.6, 0.7]])
    cells, lo, regions = plan(v, cams)
    x, y = lo[0] + (cells[:, 0] + 0.5) * CELL, lo[1] + (cells[:, 1] + 0.5) * CELL
    cap = [r for r in regions if r["kind"] == "capture" and r.get("filled")]
    crk = [r for r in regions if r["kind"] == "crack" and r.get("filled")]
    assert cap and crk, regions
    assert cap[0]["area_m2"] < 16.5, cap  # clipped to the camera hull grown by 1 m, not the whole 4 x 4 m hole
    assert not ((x < -6.2) & (y > 6.2)).any(), "border-connected corner must stay open"
    assert x[np.abs(y) < 0.9].max() < 2.0, "the capture fill must stop at the hull plus 1 m, not run down the lane"
    assert not ((x > 5.1) & (x < 5.9) & (y > 5.1) & (y < 5.9)).any(), "box footprint must stay as it is"
    if MODE == "plane":
        assert np.abs(cells[:, 2] - 0.01 * x).max() < 0.012, "fill follows the slope"
    assert max(r["ring_step_max_m"] for r in cap + crk) < 0.02
    if STEP_GUARD in ("local", "signed"):  # a 6 cm kerb (step up) along one end of the crack
        v2 = v.copy()
        kerb = (np.abs(v2[:, 0] - 6) < 0.3) & (v2[:, 1] > -4.0) & (v2[:, 1] < -3.7) & (np.abs(v2[:, 2] - 0.06) < 0.05)
        v2[kerb, 2] += 0.06  # stays inside the 15 cm floor band, so it is floor with a step
        c2, _, r2 = plan(v2, cams)
        crk2 = [r for r in r2 if r["kind"] == "crack" and r.get("filled")]
        assert crk2 and max(r["ring_step_max_m"] for r in crk2) <= STEP_MAX + 1e-6, r2
        if STEP_GUARD == "local":
            assert any(r.get("left_open_m2", 0) > 0 for r in crk2), r2
        else:  # signed: a step up is a riser, so nothing is left open and the crack fills to the kerb
            assert not any(r.get("left_open_m2", 0) > 0 for r in crk2), r2
            v3 = v.copy()
            pit = (np.abs(v3[:, 0] - 6) < 0.3) & (v3[:, 1] > -4.0) & (v3[:, 1] < -3.7) & (np.abs(v3[:, 2] - 0.06) < 0.05)
            v3[pit, 2] -= 0.06  # a drop: the fill next to it stays open
            _, _, r3 = plan(v3, cams)
            assert any(r.get("left_open_m2", 0) > 0 for r in r3 if r["kind"] == "crack"), r3
    # blind radius: a level camera 1.5 m up with a 30 degree half field of view cannot see ground nearer than 2.6 m
    K = np.array([[500.0, 0, 320], [0, 500.0, 240], [0, 0, 1]])
    M = np.eye(4); M[:3, :3] = np.array([[0, -1, 0], [0, 0, -1], [1, 0, 0]], float).T; M[:3, 3] = [0, 0, 1.5]  # x right = -y, y down = -z, z fwd = +x
    r = blind_radius(M, K, 640, 480)
    want = 1.5 / np.tan(np.arctan(240 / 500.0))
    assert abs(r - want) < 0.02 * want, (r, want)  # the bottom centre is the steepest ray
    pv, pf = patch(cells, lo)
    tri = xy_area(pv, pf)
    assert abs(tri - len(cells) * CELL * CELL) < 1e-6 * len(cells) and len(pf) < len(cells), (tri, len(pf), len(cells))
    k = rng.integers(0, len(cells), 50)  # the patch passes through each cell's centre height
    cx, cy = lo[0] + (cells[k, 0] + 0.5) * CELL, lo[1] + (cells[k, 1] + 0.5) * CELL
    for q, (px, py) in enumerate(zip(cx, cy)):
        f = pf[[t for t in range(len(pf)) if pv[pf[t], 0].min() <= px <= pv[pf[t], 0].max() and pv[pf[t], 1].min() <= py <= pv[pf[t], 1].max()]]
        w = [np.linalg.lstsq(np.c_[pv[g, :2], np.ones(3)], pv[g, 2], rcond=None)[0] for g in f]
        assert any(abs(u[0] * px + u[1] * py + u[2] - cells[k[q], 2]) < 1e-6 for u in w), q
    # rays: the same scene seen by downward rays, plus a 20 cm triangle gap the vertices around it hide from the raster
    gap = lambda xy: (np.abs(xy[:, 0] + 5) < 0.1) & (np.abs(xy[:, 1] + 5) < 0.1)  # noqa: E731

    def hit(xy):
        x, y = xy[:, 0], xy[:, 1]
        z = 0.01 * x
        z = np.where((x > 5) & (x < 6) & (y > 5) & (y < 6), 1.0, z)
        none = ((np.abs(x) < 2) & (np.abs(y) < 2)) | ((np.abs(x - 6) < 0.08) & (np.abs(y + 5) < 1.0)) | \
            ((x < -6) & (y > 6)) | ((np.abs(y) < 1) & (x > 0)) | gap(xy) | (np.abs(x) > 10) | (np.abs(y) > 10)
        return np.where(none, np.nan, z)
    vg = np.r_[v, np.c_[rng.uniform(-5.1, -4.9, (400, 2)), np.zeros(400)]]  # vertices inside the gap's cells
    cv, lov, _ = plan(vg, cams)
    cr, lor, rr = plan(vg, cams, hit=hit)
    in_gap = lambda c, lo_: gap(np.c_[lo_[0] + (c[:, 0] + 0.5) * CELL, lo_[1] + (c[:, 1] + 0.5) * CELL])  # noqa: E731
    assert not in_gap(cv, lov).any() and in_gap(cr, lor).sum() >= 4, "only the ray raster sees the triangle gap"
    xr, yr = lor[0] + (cr[:, 0] + 0.5) * CELL, lor[1] + (cr[:, 1] + 0.5) * CELL
    assert not ((xr < -6.2) & (yr > 6.2)).any() and not ((xr > 5.1) & (xr < 5.9) & (yr > 5.1) & (yr < 5.9)).any()
    assert any(r["kind"] == "capture" and r.get("filled") for r in rr)
    # evidence: a 60 cm gap in measured floor, seen by two cameras 3 m up; filled when the depth lands on the floor,
    # left open when it lands 0.5 m lower (a pit)
    ax = np.arange(-2, 2, CELL) + CELL / 2
    ex, ey = np.meshgrid(ax, ax, indexing="ij")
    in_g = (np.abs(ex) < 0.3) & (np.abs(ey) < 0.3)
    ras = dict(occ=~in_g, flo=~in_g, fz=np.where(in_g, np.nan, 0.0), gx=ex, gy=ey)
    Kd = np.array([[300.0, 0, 320], [0, 300.0, 240], [0, 0, 1]])
    R = np.array([[1.0, 0, 0], [0, -1, 0], [0, 0, -1]])  # looking straight down

    def depth_map(c, pit):
        u, w_ = np.meshgrid(np.arange(640) + 0.5, np.arange(480) + 0.5)
        d = np.stack([(u - 320) / 300, (w_ - 240) / 300, np.ones_like(u)], -1) @ R.T
        t = -c[2] / d[..., 2]  # where the ray crosses z = 0; through the gap it goes on to the pit floor
        px, py = c[0] + t * d[..., 0], c[1] + t * d[..., 1]
        zf = np.where(pit & (np.abs(px) < 0.3) & (np.abs(py) < 0.3), -0.5, 0.0)
        return ((zf - c[2]) / d[..., 2]).astype(np.float32)

    for pit in (False, True):
        vs = []
        for c in ([0.6, 0.0, 3.0], [-0.6, 0.2, 3.0]):
            M = np.eye(4); M[:3, :3], M[:3, 3] = R, c
            vs.append((depth_map(np.array(c), pit), M, Kd, 640, 480))
        new, er, (di, dj, _, _, dveto, _) = evidence(ras, np.zeros((0, 6)), vs, diag=True)
        got = in_g[new[:, 0].astype(int), new[:, 1].astype(int)].sum() if len(new) else 0
        if pit:
            assert got == 0 and dveto[in_g[di, dj]].mean() > 0.8, er
        else:
            assert got >= 0.8 * in_g.sum() and np.abs(new[:, 2]).max() < 1e-6, (got, in_g.sum(), er)
    # the local plane follows a 2% slope at a hole edge, where the window is one-sided
    tz = np.where(in_g, np.nan, 0.02 * ex)
    pa, _, pc_, pn, psd = local_planes(~in_g, np.nan_to_num(tz), ex, ey, 2 * int(round(RING_M / CELL)) + 1)
    e = in_g & (pn > 0)
    assert np.abs(pc_[e] - 0.02 * ex[e]).max() < 1e-6 and np.abs(pa[e] - 0.02).max() < 1e-6 and psd[e].max() < 1e-6
    import tempfile  # a depth map written as COLMAP write_array does (header, then the (h, w) rows) reads back
    a = rng.random((3, 5)).astype(np.float32)
    with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as fh:
        fh.write(b"5&3&1&")
        a.reshape(-1).tofile(fh)
    assert np.array_equal(read_depth(fh.name), a)
    os.unlink(fh.name)
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
