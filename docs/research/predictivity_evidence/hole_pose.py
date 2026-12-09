"""Variant 4 placement: a base pose whose cube and target boxes lie over v0-only floor holes (card 11 fills them),
with the work area plus 0.3 m clearance inside the laser free floor. Twin frame of twins/delivery_area/v0.3."""
import json, os, sys
import numpy as np
from scipy import ndimage
from scipy.spatial import ConvexHull
sys.path.insert(0, "/scratch/code19")
import trimesh, compare_eval, score_robot as sr
from splat_vs_collider import load_scans
from twin_metrics import TOL, cell_polys, down_hits, grid, laser_free_floor, raycasting_scene
S = "/scratch"; D = f"{S}/eth3d/delivery_area"; calib = f"{D}/dslr_calibration_undistorted"
T = np.asarray(json.load(open(f"{S}/twin_v03.json"))["frame"]["T_twin_from_recon"], float); rot, t = T[:3, :3], T[:3, 3]
poses, intr = compare_eval.read_model(calib); names = sorted(poses)
c2w = [T @ poses[n] for n in names]; K = [(k[0, 0], k[1, 1], k[0, 2], k[1, 2], w, h) for k, w, h in (intr[n] for n in names)]
cams = sr.camera_centres(os.path.join(calib, "images.txt")) @ rot.T + t
free, lo = laser_free_floor(load_scans(f"{D}/dslr_scan_eval") @ rot.T + t, cams, K, c2w)
xy, ins, _ = grid(cell_polys(free, lo, 0.25)); xy = xy[ins]
hole = lambda ply: (lambda z: np.isnan(z) | (z < -TOL))(down_hits(raycasting_scene(trimesh.load(ply, force="mesh")), xy, T))
target = hole(f"{S}/out/art/collider.ply") & ~hole(f"{S}/v11/collider_vertex.ply")
g = 0.02; o = xy.min(0); ij = np.floor((xy - o) / g).astype(int); shp = ij.max(0) + 1
H = np.zeros(shp, bool); H[tuple(ij[target].T)] = True
F = np.zeros(shp, bool); F[tuple(ij.T)] = True  # laser free floor at 2 cm
def frac(M, bx, by, th, f0, f1, l0, l1, n=12):
    f, l = np.meshgrid(np.linspace(f0, f1, n), np.linspace(l0, l1, n)); u = np.array([np.cos(th), np.sin(th)]); v = np.array([-u[1], u[0]])
    p = np.c_[bx + f.ravel() * u[0] + l.ravel() * v[0], by + f.ravel() * u[1] + l.ravel() * v[1]]; k = np.floor((p - o) / g).astype(int)
    ok = (k >= 0).all(1) & (k < shp).all(1); return np.where(ok, M[np.clip(k[:, 0], 0, shp[0] - 1), np.clip(k[:, 1], 0, shp[1] - 1)], False).mean()
best = []
for bx in np.arange(xy[:, 0].min(), xy[:, 0].max(), 0.1):
    for by in np.arange(xy[:, 1].min(), xy[:, 1].max(), 0.1):
        if not F[tuple(np.clip(np.floor((np.array([bx, by]) - o) / g).astype(int), 0, shp - 1))]: continue
        for th in np.deg2rad(np.arange(0, 360, 15)):
            c, tg = frac(H, bx, by, th, 0.35, 0.65, -0.15, 0.15), frac(H, bx, by, th, 0.35, 0.65, -0.25, 0.25)
            if min(c, tg) < 0.3: continue
            clear = frac(F, bx, by, th, -0.3, 1.3, -0.7, 0.7, 20)
            best.append((min(c, tg), clear, round(bx, 2), round(by, 2), int(round(np.rad2deg(th))), round(c, 3), round(tg, 3)))
ok = sorted([b for b in best if b[1] >= 0.9], reverse=True)[:5]
print("candidates", len(best), "with clearance>=0.9", len([b for b in best if b[1] >= 0.9]))
print("top by hole share (min box share, clearance, x, y, yaw_deg, cube_box, target_box):", ok[:5])
if not ok: ok = sorted(best, key=lambda b: (b[1], b[0]), reverse=True)[:5]; print("relaxed (best clearance):", ok)
m, cl, bx, by, yaw, cb, tb = ok[0]
lab, _ = ndimage.label(H); u = np.array([np.cos(np.deg2rad(yaw)), np.sin(np.deg2rad(yaw))])
k = np.floor((np.array([bx, by]) + 0.5 * u - o) / g).astype(int); reg = lab == lab[tuple(np.clip(k, 0, shp - 1))]
if not reg.any() or lab[tuple(np.clip(k, 0, shp - 1))] == 0:
    d = ndimage.distance_transform_edt(~H, return_indices=True)[1][:, k[0], k[1]]; reg = lab == lab[tuple(d)]
pts = np.argwhere(reg) * g + o + g / 2; near = pts[np.linalg.norm(pts - (np.array([bx, by]) + 0.5 * u), axis=1) < 1.5]
poly = near[ConvexHull(near).vertices].round(3).tolist()
r = {"frame": "twin frame of twins/delivery_area/v0.3 (z up, floor z = 0); its recon frame differs by under 1 mm in x and y",
     "suggested_base_pose": {"x": bx, "y": by, "yaw_deg": yaw}, "cube_box_hole_share": cb, "target_box_hole_share": tb, "clearance_in_laser_free_floor": cl,
     "hole_polygon_within_1p5m": poly, "hole_polygon_area_m2": round(len(near) * g * g, 3),
     "definition": "1 cm downward rays over the laser free floor that miss v0's collider (or land over 5 cm below) and hit card 11's; boxes as manip's floor layout (cube 0.35-0.65 m ahead, +-0.15 m; target 0.35-0.65 m ahead, +-0.25 m); clearance: work area 1.0 by 0.8 m behind-edge base plus 0.3 m, share inside the laser free floor"}
json.dump(r, open(f"{S}/variant4_place.json", "w"), indent=1); print(json.dumps(r)[:1500])
