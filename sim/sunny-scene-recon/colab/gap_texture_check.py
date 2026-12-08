"""Free checks before a planar-prior MVS card (critic_floor_fill.md section 7); diagnostics, not scorers.

    DEPTH_DIR=... python gap_texture_check.py COLLIDER.ply BASE.ply IMAGES.txt IMAGE_DIR T_JSON OUT.json

Gap points: 1 cm hole cells of COLLIDER over free_floor in components wider than 3 cm, on the floor (z = 0, twin).
Reference: measured floor (first hit of the TSDF BASE within 5 cm of z = 0) over free_floor. Per training view (every
8th photo by name held out) a point counts where it is in frame, looked at at least 5 degrees down and not occluded
by COLLIDER. Reports: (1) the share of gap area seen by 3 or more views; (2) texture (gradient energy, 7 px window, at
1600 px) of gap samples against reference samples in the same range (1 m) and elevation (5 degree) bin: median ratio
and share under the bin's 25th percentile; (3) PatchMatch photometric (unfiltered) depth on the floor plane at gap
points in 2 or more views (back-projected within 2 cm in xy and height).
"""
import json
import os
import sys

import numpy as np
from scipy import ndimage

import floor_fill as F
from hole_widths import components
from twin_metrics import TOL, down_hits, grid, raycasting_scene


def texture(path, width=1600):
    from PIL import Image
    g = Image.open(path).convert("L")
    g = np.asarray(g.resize((width, round(g.height * width / g.width)), Image.BILINEAR), float) / 255.0
    e = ndimage.sobel(g, 0) ** 2 + ndimage.sobel(g, 1) ** 2
    return np.sqrt(np.maximum(ndimage.uniform_filter(e, 7), 0))  # the filter can round a flat patch just below 0


def main():
    import open3d as o3d
    import trimesh
    col, base, images, image_dir, tjson, out = sys.argv[1:7]
    t = json.load(open(tjson))
    T = np.asarray(t["frame"]["T_twin_from_recon"], float)
    Ti = np.linalg.inv(T)
    scene = raycasting_scene(trimesh.load(col, force="mesh"))
    xy, ins, shape = grid(t["free_floor"])
    z = np.full(len(xy), np.inf)
    z[ins] = down_hits(scene, xy[ins], T)
    _, lab, comps = components(z, ins, shape)
    wide = np.isin(lab, [k for _, k, _, _ in comps]).ravel()
    zb = np.full(len(xy), np.nan)
    zb[ins] = down_hits(raycasting_scene(trimesh.load(base, force="mesh")), xy[ins], T)
    ref = ins & np.isfinite(zb) & (np.abs(zb) <= TOL)
    rng = np.random.default_rng(0)
    G = xy[wide]
    R = xy[ref][rng.choice(ref.sum(), min(200000, ref.sum()), replace=False)]
    names = [l.split()[9] for l in open(images).read().rstrip("\n").splitlines() if not l.startswith("#")][::2]
    held = set(sorted(names)[::8])
    cams = [(nm, c) for nm, c in zip(names, F.cameras(images)) if nm not in held]
    nseen = np.zeros(len(G), int)
    photo = np.zeros(len(G), int)
    gs, rs = [], []  # (texture, range bin, elevation bin)
    for nm, (M, K, w, h) in cams:
        tex = texture(os.path.join(image_dir, os.path.basename(nm)))
        sx = tex.shape[1] / w
        Dp = F.read_depth(os.path.join(os.environ["DEPTH_DIR"], f"{nm}.photometric.bin"))
        for pts, is_gap in ((G, True), (R, False)):
            P = np.c_[pts, np.zeros(len(pts))] @ Ti[:3, :3].T + Ti[:3, 3]
            rel = P - M[:3, 3]
            dist = np.linalg.norm(rel, axis=1)
            down = -(rel @ (Ti[:3, :3] @ [0, 0, 1.0])) / dist
            pc = rel @ M[:3, :3]
            u = K[0, 0] * pc[:, 0] / np.maximum(pc[:, 2], 1e-6) + K[0, 2]
            v = K[1, 1] * pc[:, 1] / np.maximum(pc[:, 2], 1e-6) + K[1, 2]
            ok = (pc[:, 2] > 0.1) & (down >= np.sin(np.radians(5))) & (u >= 0) & (v >= 0) & (u < w) & (v < h)
            th = scene.cast_rays(o3d.core.Tensor(np.c_[np.tile(M[:3, 3], (len(P), 1)), rel / dist[:, None]].astype(np.float32)))["t_hit"].numpy()
            vis = ok & ~(th < dist - 0.05)
            ti = tex[np.clip((v * sx).astype(int), 0, tex.shape[0] - 1), np.clip((u * sx).astype(int), 0, tex.shape[1] - 1)]
            el = np.degrees(np.arcsin(np.clip(down, -1, 1)))
            rows = np.c_[ti[vis], np.floor(dist[vis]), np.floor(el[vis] / 5)]
            (gs if is_gap else rs).append(rows)
            if is_gap:
                nseen += vis
                ui = np.clip((u * Dp.shape[1] / w).astype(int), 0, Dp.shape[1] - 1)
                vi = np.clip((v * Dp.shape[0] / h).astype(int), 0, Dp.shape[0] - 1)
                d = np.where(vis, Dp[vi, ui], 0.0)
                ray = np.c_[((ui + 0.5) * w / Dp.shape[1] - K[0, 2]) / K[0, 0], ((vi + 0.5) * h / Dp.shape[0] - K[1, 2]) / K[1, 1], np.ones(len(P))]
                X = ((ray * d[:, None]) @ M[:3, :3].T + M[:3, 3]) @ T[:3, :3].T + T[:3, 3]
                photo += vis & (d > 0) & (np.hypot(X[:, 0] - pts[:, 0], X[:, 1] - pts[:, 1]) <= 0.02) & (np.abs(X[:, 2]) <= 0.02)
    gs, rs = np.concatenate(gs), np.concatenate(rs)
    ratios, low = [], []
    for tex_g, rb, eb in gs:
        sel = (rs[:, 1] == rb) & (rs[:, 2] == eb)
        if sel.sum() >= 50:
            ratios.append(tex_g / np.median(rs[sel, 0]))
            low.append(tex_g < np.percentile(rs[sel, 0], 25))
    res = {"gap_area_m2": round(len(G) * 1e-4, 3), "seen_by_2_share": round(float((nseen >= 2).mean()), 3),
           "seen_by_3_share": round(float((nseen >= 3).mean()), 3), "texture_samples_matched": len(ratios),
           "texture_ratio_median": round(float(np.median(ratios)), 3) if ratios else None,
           "texture_under_ref_p25_share": round(float(np.mean(low)), 3) if low else None,
           "photometric_on_plane_2plus_share": round(float((photo >= 2).mean()), 3)}
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res))


if __name__ == "__main__":
    main()
