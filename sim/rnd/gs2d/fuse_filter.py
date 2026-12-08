"""Card 13: filter saved training-view median depth maps, then fuse them exactly as depth_fuse.py does, then score.

  python fuse_filter.py fuse ARM VIEWS_DIR OUT_DIR      ARM in plain, mv, grazing -> OUT_DIR/ARM/mesh_points.ply, kept.json
  python fuse_filter.py score OUT_DIR RUN_ID            reads OUT_DIR/<arm>/eval.txt (ETH3D evaluator) -> OUT_DIR/metrics.json
  python fuse_filter.py selftest

VIEWS_DIR holds depth_fuse.py's views/*.npz (depth: z-depth, 0 where alpha <= 0.5; K with gsplat's +0.5 pixel centres; w2c).
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

MV_TAU, MV_NEIGH, MV_MIN = 0.01, 4, 2          # relative depth tolerance, neighbours checked, agreeing neighbours needed
GRAZE_COS, JUMP = 0.25, 0.05                   # |cos(normal, ray)| floor, relative depth jump to a 4-neighbour


def backproject(depth, K):
    h, w = depth.shape
    u, v = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
    return np.stack([(u - K[0, 2]) / K[0, 0] * depth, (v - K[1, 2]) / K[1, 1] * depth, depth], -1)


def mv_mask(i, views):
    d, K, w2c = views[i]
    P = backproject(d, K)[d > 0]
    X = (P - w2c[:3, 3]) @ w2c[:3, :3]                     # camera -> world (rows: R^T (p - t))
    centres = np.array([-v[2][:3, :3].T @ v[2][:3, 3] for v in views])
    near = [j for j in np.argsort(np.linalg.norm(centres - centres[i], axis=1)) if j != i][:MV_NEIGH]
    agree = np.zeros(len(X), int)
    for j in near:
        dj, Kj, wj = views[j]
        pc = X @ wj[:3, :3].T + wj[:3, 3]
        z = pc[:, 2]
        with np.errstate(divide="ignore", invalid="ignore"):
            ui = np.floor(pc[:, 0] / z * Kj[0, 0] + Kj[0, 2]).astype(np.int64, copy=False)
            vi = np.floor(pc[:, 1] / z * Kj[1, 1] + Kj[1, 2]).astype(np.int64, copy=False)
        ok = (z > 0) & (ui >= 0) & (ui < dj.shape[1]) & (vi >= 0) & (vi < dj.shape[0])
        dz = np.zeros(len(X))
        dz[ok] = dj[vi[ok], ui[ok]]
        agree += ok & (dz > 0) & (np.abs(z - dz) < MV_TAU * dz)
    m = np.zeros(d.shape, bool)
    m[d > 0] = agree >= MV_MIN
    return m


def grazing_mask(depth, K):
    P = backproject(depth, K)
    du, dv = np.zeros_like(P), np.zeros_like(P)
    du[:, 1:-1], dv[1:-1] = P[:, 2:] - P[:, :-2], P[2:] - P[:-2]
    n = np.cross(du, dv)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
    ray = P / (np.linalg.norm(P, axis=-1, keepdims=True) + 1e-12)
    cos = np.abs((n * ray).sum(-1))
    pad = np.pad(depth, 1, mode="edge")
    nb = np.stack([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]])
    jump = (np.abs(nb - depth) > JUMP * depth).any(0) | (nb <= 0).any(0)
    m = (depth > 0) & (cos >= GRAZE_COS) & ~jump
    m[[0, -1]] = False
    m[:, [0, -1]] = False
    return m


def fuse(arm, views_dir, out):
    import open3d as o3d
    files = sorted(Path(views_dir).glob("*.npz"))
    views = [(lambda z: (z["depth"].astype(np.float64), z["K"], z["w2c"]))(np.load(f)) for f in files]
    vol = o3d.pipelines.integration.ScalableTSDFVolume(
        voxel_length=0.01, sdf_trunc=0.04, color_type=o3d.pipelines.integration.TSDFVolumeColorType.NoColor)
    n_all = n_kept = 0
    for i, f in enumerate(files):
        v = np.load(f)
        depth, Kn = v["depth"], v["K"]          # fused exactly as depth_fuse.py (float32 depth, same intrinsics shift)
        keep = {"plain": depth > 0, "mv": mv_mask(i, views) if arm == "mv" else None,
                "grazing": grazing_mask(views[i][0], Kn) if arm == "grazing" else None}[arm]
        n_all += int((depth > 0).sum())
        n_kept += int(keep.sum())
        depth = np.where(keep, depth, 0).astype(np.float32)
        h, w = depth.shape
        intr = o3d.camera.PinholeCameraIntrinsic(w, h, Kn[0, 0], Kn[1, 1], Kn[0, 2] - 0.5, Kn[1, 2] - 0.5)
        rgbd = o3d.geometry.RGBDImage.create_from_color_and_depth(
            o3d.geometry.Image(np.zeros((h, w, 3), np.uint8)), o3d.geometry.Image(depth), depth_scale=1.0,
            depth_trunc=15.0, convert_rgb_to_intensity=False)
        vol.integrate(rgbd, intr, v["w2c"])
        print(arm, f.name, round(n_kept / max(n_all, 1), 4), flush=True)
    mesh = vol.extract_triangle_mesh()
    o = Path(out) / arm
    o.mkdir(parents=True, exist_ok=True)
    o3d.t.io.write_point_cloud(str(o / "mesh_points.ply"),
                               o3d.t.geometry.PointCloud(np.asarray(mesh.vertices, dtype=np.float32)))
    json.dump({"kept_share": n_kept / n_all, "n_views": len(files), "vertices": len(mesh.vertices)},
              open(o / "kept.json", "w"))


def score(out, run_id):
    out = Path(out)
    m = {"run_id": run_id, "script": "sim/rnd/gs2d/fuse_filter.py", "scene": "eth3d_delivery_area",
         "split": "38 training views (fusion)", "n_trials": 1, "seeds": [0], "arms": {}}
    for arm in ("plain", "mv", "grazing"):
        t = (out / arm / "eval.txt").read_text()
        g = lambda key: [float(x) for x in re.search(key + r":\s*([\d.]+)\s+([\d.]+)", t).groups()]
        c, a, f = g("Completenesses"), g("Accuracies"), g("F1-scores")
        k = json.load(open(out / arm / "kept.json"))
        m["arms"][arm] = {"f1_2cm": f[0], "f1_5cm": f[1], "accuracy_2cm": a[0], "accuracy_5cm": a[1],
                          "completeness_2cm": c[0], "completeness_5cm": c[1], **k}
    best = max(("mv", "grazing"), key=lambda a: m["arms"][a]["f1_5cm"])
    m.update({"best_filter": best, "f1_5cm": m["arms"][best]["f1_5cm"],
              "gain_over_plain": m["arms"][best]["f1_5cm"] - m["arms"]["plain"]["f1_5cm"]})
    json.dump(m, open(out / "metrics.json", "w"), indent=1)
    print(json.dumps(m, indent=1))


def selftest():
    # two cameras looking at a plane z = 4 from x = 0 and x = 0.5; a consistent plane passes mv, a bumped pixel fails
    K = np.array([[100.0, 0, 32], [0, 100.0, 24], [0, 0, 1]])
    views = []
    for cx in (0.0, 0.5, -0.5, 0.25, -0.25):
        w2c = np.eye(4)
        w2c[0, 3] = -cx
        views.append((np.full((48, 64), 4.0), K, w2c))
    d0 = views[0][0].copy()
    d0[10, 10] = 4.5
    views[0] = (d0, K, views[0][2])
    m = mv_mask(0, views)
    assert m[24, 32] and not m[10, 10], (m[24, 32], m[10, 10])
    # a fronto-parallel plane is not grazing; its border pixels and a depth step are dropped
    g = grazing_mask(np.full((48, 64), 4.0), K)
    assert g[24, 32] and not g[0, 5]
    step = np.full((48, 64), 4.0)
    step[:, 40:] = 6.0
    assert not grazing_mask(step, K)[24, 40] and grazing_mask(step, K)[24, 20]
    print("selftest ok")


if __name__ == "__main__":
    a = sys.argv[1:]
    {"fuse": lambda: fuse(a[1], a[2], a[3]), "score": lambda: score(a[1], a[2]), "selftest": selftest}[a[0]]()
