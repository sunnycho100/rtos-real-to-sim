"""Free checks before the evidence fill (critic_floor_fill.md section 5); diagnostics, not scorers.

    DEPTH_DIR=... RASTER=vertex FILL_CELL=0.02 REACH=blind STEP_GUARD=signed \\
    python evidence_check.py BASE.ply IMAGES.txt T_JSON FUSED.ply COLLIDER.ply OUT.json

1. Reprojection: fused PatchMatch points projected into the training views' geometric depth maps (recon frame);
   the median |map depth - point depth| must be under 1 cm, which proves the map scaling and pose use.
2. Votes on the wide holes: the floor fill (same settings as the run) and its evidence votes with geometric maps;
   for each 1 cm hole cell of COLLIDER over free_floor in a component wider than 3 cm, the votes of its 2 cm cell.
   Reports the share of wide-hole area with 2 or more confirming views, kept by the rule, vetoed, and the share of
   confirmations from depth over 12 m (the TSDF's depth_trunc).
"""
import json
import sys

import numpy as np

import floor_fill as F
from hole_widths import components
from twin_metrics import down_hits, grid, raycasting_scene


def main():
    import trimesh
    base, images, tjson, fused, collider, out = sys.argv[1:7]
    t = json.load(open(tjson))
    T = np.asarray(t["frame"]["T_twin_from_recon"], float)
    cams_recon = F.cameras(images)
    res = {}
    # 1. reprojection, recon frame
    pts = np.asarray(trimesh.load(fused).vertices, float)
    pts = pts[np.random.default_rng(0).choice(len(pts), min(200000, len(pts)), replace=False)]
    errs = []
    for D, M, K, w, h in F.training_views(images, cams_recon, "geometric"):
        pc = (pts - M[:3, 3]) @ M[:3, :3]
        zc = pc[:, 2]
        u = np.floor((K[0, 0] * pc[:, 0] / np.maximum(zc, 1e-6) + K[0, 2]) * D.shape[1] / w).astype(int)
        v = np.floor((K[1, 1] * pc[:, 1] / np.maximum(zc, 1e-6) + K[1, 2]) * D.shape[0] / h).astype(int)
        ok = (zc > 0.1) & (u >= 0) & (v >= 0) & (u < D.shape[1]) & (v < D.shape[0])
        d = D[v[ok], u[ok]]
        errs.append(np.abs(d[d > 0] - zc[ok][d > 0]))
    e = np.concatenate(errs)
    res["reprojection"] = {"median_m": round(float(np.median(e)), 4), "within_1cm": round(float((e < 0.01).mean()), 3), "n": int(len(e))}
    # 2. votes over the wide holes, twin frame
    mesh = trimesh.load(base, force="mesh")
    v_t = mesh.vertices @ T[:3, :3].T + T[:3, 3]
    cam_list = [(T @ M, K, w, h) for M, K, w, h in cams_recon]
    cams = np.array([c[0][:3, 3] for c in cam_list])
    radii = [F.blind_radius(*c) for c in cam_list]
    ras = {}
    cells, lo, _ = F.plan(v_t, cams[:, :2], radii, None, ras)
    _, rep, (ii, jj, pos, neg, veto, far) = F.evidence(ras, cells, F.training_views(images, cam_list, "geometric"), diag=True)
    res["evidence"] = rep
    xy, ins, shape = grid(t["free_floor"])
    z = np.full(len(xy), np.inf)
    z[ins] = down_hits(raycasting_scene(trimesh.load(collider, force="mesh")), xy[ins], T)
    _, _, comps = components(z, ins, shape)
    lut = {}
    for q, key in enumerate(zip(ii.tolist(), jj.tolist())):
        lut[key] = q
    XY = xy.reshape(*shape, 2)
    rows, tot = [], np.zeros(5)
    for wdt, k, sl, m in comps:
        p = XY[sl][m]
        cij = np.floor((p - lo) / F.CELL).astype(int)
        q = np.array([lut.get((a, b), -1) for a, b in cij])
        c = q >= 0
        P2 = c.copy(); P2[c] = pos[q[c]] >= 2
        K_ = c.copy(); K_[c] = (pos[q[c]] >= 2) & (pos[q[c]] > neg[q[c]]) & (veto[q[c]] == 0)
        V = c.copy(); V[c] = veto[q[c]] > 0
        FAR = np.zeros(len(p)); FAR[c] = far[q[c]] / np.maximum(pos[q[c]], 1)
        rows.append(dict(width_m=wdt, cx=round(float(p[:, 0].mean()), 2), cy=round(float(p[:, 1].mean()), 2), area_m2=round(len(p) * 1e-4, 3),
                         candidate=round(float(c.mean()), 3), pos2=round(float(P2.mean()), 3), kept=round(float(K_.mean()), 3),
                         vetoed=round(float(V.mean()), 3), over_12m=round(float(FAR[P2].mean()) if P2.any() else 0.0, 3)))
        tot += [len(p), P2.sum(), K_.sum(), V.sum(), FAR[P2].sum()]
    res["wide_holes"] = {"area_m2": round(tot[0] * 1e-4, 3), "pos2_share": round(tot[1] / tot[0], 3), "kept_share": round(tot[2] / tot[0], 3),
                         "vetoed_share": round(tot[3] / tot[0], 3), "over_12m_share_of_pos2": round(tot[4] / max(tot[1], 1), 3), "components": rows}
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({k: (v if k != "wide_holes" else {a: b for a, b in v.items() if a != "components"}) for k, v in res.items()}))


if __name__ == "__main__":
    main()
