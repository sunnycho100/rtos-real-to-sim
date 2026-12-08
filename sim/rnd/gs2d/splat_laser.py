"""Splat-to-laser offset of a gsplat 2DGS checkpoint, measured the way recon measures its 3DGRUT splat
(sim/sunny-scene-recon/colab/splat_vs_collider.py: every training view, every 4th pixel, rendered alpha > 0.5 and
distance < 30 m, laser depth = front-most ETH3D scan point within about 1.5 px of the ray). The laser functions are
imported from recon's script unchanged; only the splat readout differs (2DGS renders z-depth, turned into distance
along the unit ray here).

  python splat_laser.py EX CKPT DATA_DIR SCAN_DIR RECON_COLAB_DIR OUT.json

Reports, for both 2DGS depth readouts, median_splat_minus_laser_m and splat_within_5cm_laser (recon's names):
expected depth ("ED", the same readout as recon's pred_dist / opacity) and median depth (2DGS's own surface).
"""
import json
import sys

import numpy as np


def ray_dirs(K, h, w, step=4):
    v, u = np.meshgrid(np.arange(0, h, step) + 0.5, np.arange(0, w, step) + 0.5, indexing="ij")
    rc = np.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], np.ones_like(u)], -1)
    return rc, np.linalg.norm(rc, axis=-1)  # camera-frame ray (z = 1) and its length: distance = z-depth * length


def main(ex, ckpt, data_dir, scan_dir, recon_dir, out):
    sys.path.insert(0, ex)
    sys.path.insert(0, recon_dir)
    import torch
    from simple_trainer_2dgs import Config, Runner
    import types  # recon's script imports threedgrut at the top for its own renderer; the laser functions do not use it
    for m in ("threedgrut", "threedgrut.render", "threedgrut.datasets"):
        sys.modules.setdefault(m, types.ModuleType(m))
    sys.modules["threedgrut.render"].Renderer = None
    from splat_vs_collider import laser_depth, laser_report, load_scans
    L = load_scans(scan_dir)
    cfg = Config(data_dir=data_dir, data_factor=3, normalize_world_space=False, disable_viewer=True, result_dir="/tmp/sl")
    runner = Runner(cfg)
    state = torch.load(ckpt, map_location="cuda")
    for k in runner.splats.keys():
        runner.splats[k].data = state["splats"][k]
    acc = {"ed": [], "median": [], "laser": []}
    with torch.no_grad():
        for i in range(len(runner.trainset)):
            d = runner.trainset[i]
            h, w = d["image"].shape[:2]
            o = runner.stage.render(runner.scene.id, camtoworlds=d["camtoworld"][None].cuda(), Ks=d["K"][None].cuda(),
                                    width=w, height=h, sh_degree=cfg.sh_degree, near_plane=cfg.near_plane,
                                    far_plane=cfg.far_plane, render_mode="RGB+ED")
            alpha = o[1][0, ::4, ::4, 0].cpu().numpy()
            ed = o[0][0, ::4, ::4, 3].cpu().numpy()
            med = o[5][0, ::4, ::4, 0].cpu().numpy()
            K, c2w = d["K"].numpy(), d["camtoworld"].numpy()
            rc, ln = ray_dirs(K, h, w)
            t_ed, t_med = ed * ln, med * ln
            ok = (alpha > 0.5) & (t_ed < 30) & (t_ed > 0)
            dirs = (rc[ok] / ln[ok][:, None]) @ c2w[:3, :3].T
            acc["ed"].append(t_ed[ok])
            acc["median"].append(t_med[ok])
            acc["laser"].append(laser_depth(L, c2w[:3, 3], dirs))
            print("view", i, int(ok.sum()), flush=True)
    t_l = np.concatenate(acc["laser"])
    res = {"views": len(acc["ed"]), "pixels": int(len(t_l)), "readout_note": "ed = recon's readout; median = 2DGS surface"}
    for key in ("ed", "median"):
        t_s = np.concatenate(acc[key])
        r = laser_report(t_s, np.full(len(t_s), np.inf), t_l)  # no collider here: collider fields come back None
        res[key] = {k: r[k] for k in ("laser_coverage", "splat_within_5cm_laser", "median_splat_minus_laser_m")}
        has = np.isfinite(t_l)
        res[key]["median_abs_splat_minus_laser_m"] = float(np.median(np.abs(t_s - t_l)[has]))
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        rc, ln = ray_dirs(np.array([[100.0, 0, 8], [0, 100.0, 6], [0, 0, 1]]), 12, 16)
        assert rc.shape == (3, 4, 3) and abs(ln[0, 0] - np.sqrt(1 + ((0.5 - 8) / 100) ** 2 + ((0.5 - 6) / 100) ** 2)) < 1e-12
        print("ok")
    else:
        main(*sys.argv[1:7])
