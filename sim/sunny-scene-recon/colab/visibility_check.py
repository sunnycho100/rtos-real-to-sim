"""Free check before a prior floor fill (critic_floor_fill.md section 6); a diagnostic, not a scorer.

    python visibility_check.py COLLIDER.ply IMAGES.txt T_JSON OUT.json [all]

For each 1 cm hole cell of COLLIDER over free_floor in a component wider than 3 cm (as hole_widths.py), the training
views (every 8th photo by name held out) that see the floor point there: in frame, looking at least 5 degrees down,
and not occluded (a ray from the camera hits the collider no nearer than 5 cm before the point). Reports the share
of wide-hole area seen by 2 or more views, per component and overall.
With `all`, the same count over every free-floor cell (the capture acceptance test, docs/capture_protocol.md): shares
seen by 2 and by 3 or more views, and the under-3 patches by area.
"""
import json
import sys

import numpy as np

import floor_fill as F
from hole_widths import components
from twin_metrics import down_hits, grid, raycasting_scene


def main():
    import open3d as o3d
    import trimesh
    ply, images, tjson, out = sys.argv[1:5]
    t = json.load(open(tjson))
    T = np.asarray(t["frame"]["T_twin_from_recon"], float)
    mesh = trimesh.load(ply, force="mesh")
    scene = raycasting_scene(mesh)
    xy, ins, shape = grid(t["free_floor"])
    z = np.full(len(xy), np.inf)
    z[ins] = down_hits(scene, xy[ins], T)
    every = sys.argv[5:] == ["all"]
    comps = [(0.0, 0, (slice(None), slice(None)), ins.reshape(shape))] if every else components(z, ins, shape)[2]
    names = [l.split()[9] for l in open(images).read().rstrip("\n").splitlines() if not l.startswith("#")][::2]
    held = set(sorted(names)[::8])
    cams = [c for nm, c in zip(names, F.cameras(images)) if nm not in held]  # recon frame, as the collider
    Ti = np.linalg.inv(T)
    XY = xy.reshape(*shape, 2)
    rows, tot, tot2 = [], 0, 0
    for w, k, sl, m in comps:
        p = XY[sl][m]
        P = np.c_[p, np.zeros(len(p))] @ Ti[:3, :3].T + Ti[:3, 3]  # floor point (z = 0 in the twin) in recon frame
        up = Ti[:3, :3] @ [0, 0, 1.0]
        n = np.zeros(len(P), int)
        for M, K, wd, ht in cams:
            rel = P - M[:3, 3]
            dist = np.linalg.norm(rel, axis=1)
            down = -(rel @ up) / dist
            pc = rel @ M[:3, :3]
            u, v = K[0, 0] * pc[:, 0] / np.maximum(pc[:, 2], 1e-6) + K[0, 2], K[1, 1] * pc[:, 1] / np.maximum(pc[:, 2], 1e-6) + K[1, 2]
            ok = (pc[:, 2] > 0.1) & (down >= np.sin(np.radians(5))) & (u >= 0) & (v >= 0) & (u < wd) & (v < ht)
            d = rel / dist[:, None]
            rays = np.c_[np.tile(M[:3, 3], (len(P), 1)), d].astype(np.float32)
            th = scene.cast_rays(o3d.core.Tensor(rays))["t_hit"].numpy()
            n += ok & ~(th < dist - 0.05)
        s2 = (n >= 2)
        if every:
            from scipy import ndimage
            low = np.zeros(shape, bool); low[m] = n < 3
            lab, k = ndimage.label(low, structure=np.ones((3, 3)))
            areas = np.sort(np.bincount(lab.ravel())[1:])[::-1] * 1e-4
            res = {"free_floor_m2": round(len(p) * 1e-4, 2), "seen_by_2_share": round(float(s2.mean()), 3),
                   "seen_by_3_share": round(float((n >= 3).mean()), 3), "views": len(cams),
                   "under3_patches_over_0p25m2": int((areas > 0.25).sum()), "under3_largest_m2": round(float(areas[0]), 3) if k else 0.0,
                   "under3_largest_m2_top5": [round(float(a), 3) for a in areas[:5]]}
            json.dump(res, open(out, "w"), indent=1)
            print(json.dumps(res))
            return
        rows.append(dict(width_m=w, cx=round(float(p[:, 0].mean()), 2), cy=round(float(p[:, 1].mean()), 2), area_m2=round(len(p) * 1e-4, 3),
                         seen2=round(float(s2.mean()), 3), median_views=float(np.median(n))))
        tot += len(p); tot2 += s2.sum()
    res = {"wide_hole_area_m2": round(tot * 1e-4, 3), "seen_by_2_share": round(tot2 / max(tot, 1), 3), "views": len(cams), "components": rows}
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "components"}))
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
