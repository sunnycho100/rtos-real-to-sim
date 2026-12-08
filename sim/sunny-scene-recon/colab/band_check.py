"""Card 09 pre-check (critic_floor_fill.md section 2), run inside the recon image on da_v0 scratch: hole cells of the
v0.1 collider over free_floor, their distance to the nearest camera over its blind radius, and frames seeing them."""
# Band diagnosis before card 09 (critic_floor_fill.md section 2): hole cells of the v0.1 collider over free_floor,
# their distance to the nearest camera over its blind radius, and frames that see them above the bottom 5% of the image.
import json, sys, numpy as np, trimesh
sys.path.insert(0, "/scratch/code")
from twin_metrics import grid, down_hits, raycasting_scene, TOL
from floor_fill import cameras, blind_radius
t = json.load(open("/scratch/out/twin_v0.json")); T = np.asarray(t["frame"]["T_twin_from_recon"])
m = trimesh.load("/scratch/v01/collider.ply", force="mesh")
xy, ins, shape = grid(t["free_floor"], cell=0.05)
xy = xy[ins]
z = down_hits(raycasting_scene(m), xy, T)
hole = np.isnan(z) | (z < -TOL)
H = xy[hole]
cams = [(T @ M, K, w, h) for M, K, w, h in cameras("/scratch/eth3d/delivery_area/dslr_calibration_undistorted/images.txt")]
C = np.array([c[0][:3, 3] for c in cams]); R = np.array([blind_radius(*c) for c in cams])
print("hole cells", hole.sum(), "of", len(xy), "| blind radius min/median/max", R.min().round(2), np.median(R).round(2), R.max().round(2), "| at cap", int((R >= 6.0).sum()))
d = np.hypot(H[:, None, 0] - C[None, :, 0], H[:, None, 1] - C[None, :, 1])
inside = (d <= R[None] + 0.5).any(1)
P = np.c_[H, np.zeros(len(H)), np.ones(len(H))]
seen = np.zeros(len(H), int)
for M, K, w, h in cams:
    pc = (np.linalg.inv(M) @ P.T).T[:, :3]
    u = K[0, 0] * pc[:, 0] / np.maximum(pc[:, 2], 1e-6) + K[0, 2]; v = K[1, 1] * pc[:, 1] / np.maximum(pc[:, 2], 1e-6) + K[1, 2]
    seen += (pc[:, 2] > 0.3) & (u >= 0) & (u < w) & (v >= 0) & (v < 0.95 * h)
print("hole area m2", round(hole.sum() * 0.0025, 2), "| inside blind radius + 0.5 m:", round(float(inside.mean()), 3), "| seen by >= 2 frames above the bottom 5%:", round(float((seen >= 2).mean()), 3), "| median frames", int(np.median(seen)))
print("frames-seeing histogram (0,1,2,3-5,6+):", [int((seen == 0).sum()), int((seen == 1).sum()), int((seen == 2).sum()), int(((seen >= 3) & (seen <= 5)).sum()), int((seen >= 6).sum())])
