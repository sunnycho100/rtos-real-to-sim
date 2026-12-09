"""Free checks on a Tanks and Temples score (card 20261208-05 follow-up): is the low precision the registration?

    python tnt_check.py GT_DIR TRAJ_LOG RECON.ply OUT.json      (official toolbox's python_toolbox/evaluation on PYTHONPATH,
                                                                Open3D 0.10, as tnt.sh runs it)
Replays run.py's registration (trajectory_alignment, then registration_vol_ds twice and registration_unif) and reports:
the camera counts of our log and the GT log; after the trajectory alignment, camera-centre residuals index by index
(how run.py pairs them) and to the nearest GT camera (order-free), so a count or order mismatch shows as a gap between
the two; scale and translation of each stage's transform with its fitness; precision and recall at 1, 2, 5, 10 and 20
cm on run.py's crop and downsampling; the median signed distance of our points to the GT surface (positive toward the
nearest GT camera).
"""
import json
import os
import sys

import numpy as np
import open3d as o3d
from config import scenes_tau_dict
from registration import (crop_and_downsample, read_trajectory, registration_unif, registration_vol_ds,
                          trajectory_alignment)


def centres(traj):
    return np.array([p.pose[:3, 3] for p in traj])


def tr(T):
    s = float(np.cbrt(np.linalg.det(T[:3, :3])))
    return {"scale": round(s, 5), "translation_m": [round(float(x), 4) for x in T[:3, 3]]}


def main():
    gt_dir, traj_path, ply, out = sys.argv[1:5]
    scene = os.path.basename(os.path.normpath(gt_dir))
    tau = scenes_tau_dict[scene]
    gt_trans = np.loadtxt(os.path.join(gt_dir, scene + "_trans.txt"))
    ours, gt = read_trajectory(traj_path), read_trajectory(os.path.join(gt_dir, scene + "_COLMAP_SfM.log"))
    res = {"scene": scene, "tau_m": tau, "cameras_ours": len(ours), "cameras_gt_log": len(gt)}
    T0 = trajectory_alignment(None, ours, gt, gt_trans, scene)
    c_o = centres(ours) @ T0[:3, :3].T + T0[:3, 3]
    c_g = centres(gt) @ gt_trans[:3, :3].T + gt_trans[:3, 3]
    n = min(len(c_o), len(c_g))
    idx = np.linalg.norm(c_o[:n] - c_g[:n], axis=1)
    nn = np.min(np.linalg.norm(c_o[:, None] - c_g[None], axis=2), axis=1)
    res["trajectory_alignment"] = {**tr(T0), "camera_residual_index_median_m": round(float(np.median(idx)), 4),
                                   "camera_residual_nearest_median_m": round(float(np.median(nn)), 4)}
    pcd = o3d.io.read_point_cloud(ply)
    gt_pcd = o3d.io.read_point_cloud(os.path.join(gt_dir, scene + ".ply"))
    vol = o3d.visualization.read_selection_polygon_volume(os.path.join(gt_dir, scene + ".json"))
    r2 = registration_vol_ds(pcd, gt_pcd, T0, vol, tau, tau * 80, 20)
    r3 = registration_vol_ds(pcd, gt_pcd, r2.transformation, vol, tau / 2.0, tau * 20, 20)
    r = registration_unif(pcd, gt_pcd, r3.transformation, vol, 2 * tau, 20)
    for name, x in (("icp_80tau", r2), ("icp_20tau", r3), ("icp_unif", r)):
        res[name] = {**tr(x.transformation), "fitness": round(float(x.fitness), 4), "inlier_rmse_m": round(float(x.inlier_rmse), 4)}
    res["final_minus_trajectory_alignment_translation_m"] = round(float(np.linalg.norm(r.transformation[:3, 3] - T0[:3, 3])), 4)
    src = crop_and_downsample(pcd, vol, down_sample_method="voxel", voxel_size=tau / 2.0, trans=r.transformation)
    tgt = crop_and_downsample(gt_pcd, vol, down_sample_method="voxel", voxel_size=tau / 2.0)
    d_s = np.asarray(src.compute_point_cloud_distance(tgt))
    d_t = np.asarray(tgt.compute_point_cloud_distance(src))
    res["curve"] = {f"{t:.2f}": {"precision": round(float((d_s < t).mean()), 4), "recall": round(float((d_t < t).mean()), 4)}
                    for t in (0.01, 0.02, 0.05, 0.10, 0.20)}
    tgt.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=5 * tau, max_nn=30))
    P, Q, N = np.asarray(src.points), np.asarray(tgt.points), np.asarray(tgt.normals)
    kd = o3d.geometry.KDTreeFlann(tgt)
    rng = np.random.default_rng(0)
    signed = []
    for i in rng.choice(len(P), min(50000, len(P)), replace=False):
        _, j, _ = kd.search_knn_vector_3d(P[i], 1)
        q, nq = Q[j[0]], N[j[0]]
        cam = c_g[np.argmin(np.linalg.norm(c_g - q, axis=1))]
        nq = nq if np.dot(nq, cam - q) > 0 else -nq
        signed.append(float(np.dot(P[i] - q, nq)))
    s = np.array(signed)
    res["signed_distance_m"] = {"median": round(float(np.median(s)), 4), "p25": round(float(np.percentile(s, 25)), 4),
                                "p75": round(float(np.percentile(s, 75)), 4), "points": int(len(s))}
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
