"""Camera check for grut_mv_train.py (card 20261208-17): mv_geo_loss's phi with the collider's ray-cast depth in place
of the splat's. With correct poses, intrinsics and pixel conventions, phi is sub-pixel wherever both views hit the
same surface; a large phi on the collider means a camera bug, not the splat. CPU only (no render).

    python mv_camcheck.py CKPT COLLIDER.ply OUT.json [N_VIEWS]     (3dgrut venv, from the 3dgrut repo root)
"""
import json
import sys

import numpy as np
import open3d as o3d
import torch
from omegaconf import OmegaConf

import threedgrut.datasets as datasets
from grut_mv_train import k_from_rays
from mv_geo import mv_geo_loss, neighbours


def main():
    ckpt, collider, out = sys.argv[1:4]
    n_views = int(sys.argv[4]) if len(sys.argv) > 4 else 12
    conf = torch.load(ckpt, map_location="cpu", weights_only=False)["config"]
    conf = OmegaConf.create(conf) if not OmegaConf.is_config(conf) else conf
    train, _ = datasets.make(name=conf.dataset.type, config=conf, ray_jitter=None)
    train.device = torch.device("cpu")  # CPU only: the loader's batches stay off the GPU
    scene = o3d.t.geometry.RaycastingScene()
    scene.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(o3d.io.read_triangle_mesh(collider)))
    poses = torch.tensor(np.asarray(train.poses), dtype=torch.float32)
    nb, fallback = neighbours(poses)
    rows = []

    def view(i):
        d = train[i]
        b = {"data": d["data"].unsqueeze(0), "pose": d["pose"].unsqueeze(0), "intr": torch.tensor([d["intr"]]),
             "camera_idx": torch.tensor([d["camera_idx"]]), "frame_idx": torch.tensor([i])}
        g = train.get_gpu_batch_with_intrinsics(b)
        dirs = torch.nn.functional.normalize(g.rays_dir[0].cpu(), dim=-1)
        c2w = g.T_to_world[0].cpu().float()
        wd = dirs.reshape(-1, 3) @ c2w[:3, :3].T
        o = c2w[:3, 3].expand_as(wd)
        t = scene.cast_rays(o3d.core.Tensor(torch.cat([o, wd], 1).numpy().astype(np.float32)))["t_hit"].numpy()
        t = torch.tensor(t).reshape(dirs.shape[:2])
        hit = torch.isfinite(t)
        z = torch.where(hit, t * dirs[..., 2], torch.zeros_like(t))
        return z, hit.float(), k_from_rays(dirs), c2w
    for i in np.linspace(0, len(train) - 1, n_views).astype(int):
        j = nb[i][0]
        zr, ar, Kr, cr = view(int(i))
        zn, an, Kn, cn = view(int(j))
        _, st = mv_geo_loss(zr.double(), ar.double(), Kr.double(), cr.double(), zn.double(), an.double(), Kn.double(), cn.double())
        rows.append({"ref": int(i), "nbr": int(j), **st})
        print(rows[-1], flush=True)
    res = {"neighbour_fallbacks": fallback, "phi_median_of_views": float(np.median([r["phi_median"] for r in rows])),
           "gated_share_mean": float(np.mean([r["gated_share"] for r in rows])), "views": rows}
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "views"}))


if __name__ == "__main__":
    main()
