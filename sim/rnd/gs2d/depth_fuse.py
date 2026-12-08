"""gsplat 2DGS checkpoint -> median depth per training view -> 1 cm TSDF -> WORK/mesh_points.ply (ETH3D evaluator input),
plus held-out renders for the appearance score. Adapted from sim/sunny-scene-recon/colab/gs2d_depth.py (same depth
convention, same self-check, same Open3D 0.19 fusion) for the rnd CHTC image (one venv, examples copied to EX).

  python depth_fuse.py EX CKPT DATA_DIR WORK [VOXEL_M]

Writes WORK/views/*.npz, WORK/mesh.ply, WORK/mesh_points.ply, WORK/heldout/{real,render}_<i>.png + alpha_<i>.npy,
WORK/depth_selfcheck.json.
"""
import json
import sys
from pathlib import Path

import numpy as np


def main(ex, ckpt, data_dir, work, voxel):
    sys.path.insert(0, ex)
    import imageio.v2 as imageio
    import open3d as o3d
    import torch
    from simple_trainer_2dgs import Config, Runner
    cfg = Config(data_dir=data_dir, data_factor=3, normalize_world_space=False, disable_viewer=True,
                 result_dir=str(work / "export_tmp"))
    runner = Runner(cfg)
    state = torch.load(ckpt, map_location="cuda")
    for k in runner.splats.keys():
        runner.splats[k].data = state["splats"][k]
    p = runner.parser
    (work / "views").mkdir(parents=True, exist_ok=True)
    (work / "heldout").mkdir(parents=True, exist_ok=True)
    rend = lambda d: runner.stage.render(runner.scene.id, camtoworlds=d["camtoworld"][None].cuda(), Ks=d["K"][None].cuda(),
                                         width=d["image"].shape[1], height=d["image"].shape[0], sh_degree=cfg.sh_degree,
                                         near_plane=cfg.near_plane, far_plane=cfg.far_plane, render_mode="RGB+ED")
    centre, edge, alpha_share = [], [], []
    with torch.no_grad():
        for i in range(len(runner.trainset)):
            d = runner.trainset[i]
            out = rend(d)
            h, w = d["image"].shape[:2]
            alpha, med = out[1][0, ..., 0].cpu().numpy(), out[5][0, ..., 0].cpu().numpy()
            depth = np.where(alpha > 0.5, med, 0).astype(np.float32)
            Kn, w2c = d["K"].numpy(), np.linalg.inv(d["camtoworld"].numpy())
            name = p.image_names[runner.trainset.indices[i]]
            pts = p.points[p.point_indices.get(name, np.zeros(0, int))]
            pc = pts @ w2c[:3, :3].T + w2c[:3, 3]
            uv = pc[:, :2] / pc[:, 2:] * Kn[[0, 1], [0, 1]] + Kn[[0, 1], [2, 2]]
            ui, vi = np.floor(uv).astype(int).T
            ok = (pc[:, 2] > 0) & (ui >= 0) & (ui < w) & (vi >= 0) & (vi < h)
            r = depth[vi[ok], ui[ok]] / pc[ok, 2]
            off = np.hypot((uv[ok, 0] - Kn[0, 2]) / Kn[0, 0], (uv[ok, 1] - Kn[1, 2]) / Kn[1, 1])
            good = r > 0
            centre += list(r[good & (off < 0.3)])
            edge += list(r[good & (off > 0.7)])
            alpha_share.append(float(np.mean(alpha > 0.5)))
            np.savez(work / "views" / f"{i:04d}.npz", depth=depth, K=Kn, w2c=w2c)
        for i in range(len(runner.valset)):
            d = runner.valset[i]
            out = rend(d)
            rgb = out[0][0, ..., :3].clamp(0, 1).cpu().numpy()
            imageio.imwrite(work / "heldout" / f"render_{i}.png", (rgb * 255).round().astype(np.uint8))
            imageio.imwrite(work / "heldout" / f"real_{i}.png", d["image"].numpy().astype(np.uint8))
            np.save(work / "heldout" / f"alpha_{i}.npy", out[1][0, ..., 0].cpu().numpy())
            med = out[5][0, ..., 0].cpu().numpy()
            np.save(work / "heldout" / f"median_{i}.npy", med.astype(np.float16))
    rc, re = float(np.median(centre)), float(np.median(edge))
    check = {"centre": rc, "edge": re, "n_centre": len(centre), "n_edge": len(edge),
             "train_alpha_gt05_share": float(np.mean(alpha_share)),
             "pass": bool(abs(rc - 1) < 0.05 and abs(re - 1) < 0.05)}
    json.dump(check, open(work / "depth_selfcheck.json", "w"), indent=1)
    print("SELFCHECK", check, flush=True)

    vol = o3d.pipelines.integration.ScalableTSDFVolume(
        voxel_length=voxel, sdf_trunc=4 * voxel, color_type=o3d.pipelines.integration.TSDFVolumeColorType.NoColor)
    for f in sorted((work / "views").glob("*.npz")):
        v = np.load(f)
        depth, Kn = v["depth"], v["K"]
        h, w = depth.shape
        # gsplat pixel centres sit at +0.5, Open3D's at integer indices
        intr = o3d.camera.PinholeCameraIntrinsic(w, h, Kn[0, 0], Kn[1, 1], Kn[0, 2] - 0.5, Kn[1, 2] - 0.5)
        rgbd = o3d.geometry.RGBDImage.create_from_color_and_depth(
            o3d.geometry.Image(np.zeros((h, w, 3), np.uint8)), o3d.geometry.Image(depth), depth_scale=1.0,
            depth_trunc=15.0, convert_rgb_to_intensity=False)
        vol.integrate(rgbd, intr, v["w2c"])
    mesh = vol.extract_triangle_mesh()
    o3d.io.write_triangle_mesh(str(work / "mesh.ply"), mesh)
    # float32 xyz only: the ETH3D evaluator scores double coordinates as an empty cloud (compare_eval.write_float32)
    o3d.t.io.write_point_cloud(str(work / "mesh_points.ply"),
                               o3d.t.geometry.PointCloud(np.asarray(mesh.vertices, dtype=np.float32)))
    print("mesh vertices", len(mesh.vertices), "triangles", len(mesh.triangles), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4]), float(sys.argv[5]) if len(sys.argv) > 5 else 0.01)
