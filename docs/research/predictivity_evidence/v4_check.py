"""Downward-ray floor under manip's variant 4 boxes, per collider file, in the v0.3 twin frame."""
import json, sys
import numpy as np
sys.path.insert(0, "/scratch/code19")
import trimesh
from twin_metrics import down_hits, raycasting_scene
T = np.asarray(json.load(open("/scratch/twin_v03.json"))["frame"]["T_twin_from_recon"], float)
bx, by, th = 4.8, -1.75, np.deg2rad(210); u = np.array([np.cos(th), np.sin(th)]); v = np.array([-u[1], u[0]])
def box(l):
    f, s = np.meshgrid(np.arange(0.35, 0.6501, 0.01), np.arange(-l, l + 1e-9, 0.01)); return np.c_[bx + f.ravel() * u[0] + s.ravel() * v[0], by + f.ravel() * u[1] + s.ravel() * v[1]]
for n, f in [("C1_v0", "/scratch/out/art/collider.ply"), ("R_card11", "/scratch/v11/collider_vertex.ply"), ("C2_v03", "/scratch/v03/collider.ply")]:
    m = trimesh.load(f, force="mesh"); sc = raycasting_scene(m)
    for b, l in (("cube", 0.15), ("target", 0.25)):
        z = down_hits(sc, box(l), T); ok = ~np.isnan(z)
        print(n, b, "hit", round(ok.mean(), 3), "within10cm", round((ok & (np.abs(z) < 0.1)).mean(), 3), "z_p10_p50_p90", np.round(np.nanpercentile(z, [10, 50, 90]), 3) if ok.any() else None, "verts", len(m.vertices), "bounds", np.round(m.bounds, 2).tolist())
import inspect, twin_metrics; print(inspect.getsource(twin_metrics.down_hits)[:900])
