"""3DGRUT training with MoGe-2 depth and normal prior losses (11-26 plan Task 5, R&D hand-off 20261208-03).

    python grut_prior_train.py LAMBDA_DEPTH LAMBDA_NORMAL START_STEP SPARSE_TXT_DIR <train.py hydra args>
        (3dgrut venv plus moge, from the 3dgrut source root)
    python grut_prior_train.py                                     self-check (numpy, torch on CPU)

Wraps Trainer3DGRUT.get_losses at import time (no fork of 3DGRUT), then runs train.py's main with the remaining args.
Priors are built once, on the first training batch of each view: MoGe-2 (Ruicheng/moge-2-vitl-normal, MIT) depth and
normals at the training resolution with the view's own field of view, depth scaled to metric by the median ratio to
the SfM points that view observes (SPARSE_TXT_DIR/images.txt POINTS2D and points3D.txt, camera z), as R&D's card 03
did. Losses, from step START_STEP, on training batches only (DN-Splatter forms, R&D's weights by default):
  depth   mean over prior-valid pixels with opacity > 0.5 of exp(-|grad I|) * log(1 + |ED - D_prior|),
          ED = rendered expected z-depth = pred_dist / pred_opacity * (unit camera ray) z
  normal  mean over prior-valid interior pixels of 1 - |n_render . n_prior|, n_render from ED by back-projection
          and the cross product of its x and y differences (3DGUT's pred_normals is a constant placeholder)
Writes prior_check.json (normal frame, normal-depth agreement, scale spread) next to the run.
"""
import json
import os
import sys

import numpy as np


def grad_weight(gray):
    """exp(-|grad I|) with forward differences, [H, W]."""
    import torch
    g = torch.zeros_like(gray)
    g[:, :-1] += (gray[:, 1:] - gray[:, :-1]).abs()
    g[:-1, :] += (gray[1:, :] - gray[:-1, :]).abs()
    return torch.exp(-g)


def normals_from_z(z, dirs):
    """Unit camera-frame normals [H, W, 3] from z-depth [H, W] and unit camera rays [H, W, 3]; zero on the border."""
    import torch
    p = dirs / dirs[..., 2:3].clamp(min=1e-6) * z[..., None]  # back-projected points
    dx, dy = p[1:-1, 2:] - p[1:-1, :-2], p[2:, 1:-1] - p[:-2, 1:-1]
    n = torch.nn.functional.normalize(torch.cross(dx, dy, dim=-1), dim=-1)
    n = torch.where((n * p[1:-1, 1:-1]).sum(-1, keepdim=True) > 0, -n, n)  # face the camera
    out = torch.zeros_like(p)
    out[1:-1, 1:-1] = n
    return out


def depth_loss(ed, d_prior, w, valid):
    import torch
    return (w * torch.log1p((ed - d_prior).abs()))[valid].mean() if valid.any() else ed.sum() * 0


def normal_loss(n_render, n_prior, valid):
    return (1 - (n_render * n_prior).sum(-1).abs())[valid].mean() if valid.any() else n_render.sum() * 0


def sfm_obs(sparse):
    """{image basename: (N, 2) pixel xy at the model's resolution, (N, 3) world points, model image width}."""
    widths = {}
    for l in open(os.path.join(sparse, "cameras.txt")):
        if l.strip() and not l.startswith("#"):
            widths[l.split()[0]] = int(l.split()[2])
    pts = {}
    for l in open(os.path.join(sparse, "points3D.txt")):
        if l.strip() and not l.startswith("#"):
            f = l.split()
            pts[int(f[0])] = np.array(f[1:4], float)
    out = {}
    lines = [l for l in open(os.path.join(sparse, "images.txt")).read().rstrip("\n").splitlines() if not l.startswith("#")]
    for head, obs in zip(lines[::2], lines[1::2]):
        name = os.path.basename(head.split()[9])
        o = np.array(obs.split(), float).reshape(-1, 3) if obs.strip() else np.zeros((0, 3))
        keep = np.array([int(i) in pts for i in o[:, 2]], bool) if len(o) else np.zeros(0, bool)
        out[name] = (o[keep, :2], np.array([pts[int(i)] for i in o[keep, 2]]).reshape(-1, 3), widths[head.split()[8]])
    return out


def install(lam_d, lam_n, start, sparse):
    import torch
    import threedgrut.trainer as T
    orig = T.Trainer3DGRUT.get_losses  # the class name in 3DGRUT bb203b1
    obs = sfm_obs(sparse)
    state = {"model": None, "priors": {}, "check": {"scales": [], "agree": {"opencv": [], "opengl": []}}}

    def prior_for(self, b, idx, h, w):
        if idx in state["priors"]:
            return state["priors"][idx]
        if state["model"] is None:
            from moge.model.v2 import MoGeModel
            state["model"] = MoGeModel.from_pretrained("Ruicheng/moge-2-vitl-normal").cuda().eval()
        dirs = torch.nn.functional.normalize(b.rays_dir[0], dim=-1)
        fx = (w - 1) / float(dirs[0, -1, 0] / dirs[0, -1, 2] - dirs[0, 0, 0] / dirs[0, 0, 2])
        fov_x = float(np.degrees(2 * np.arctan(w / (2 * fx))))
        with torch.no_grad():
            r = state["model"].infer(b.rgb_gt[0].permute(2, 0, 1).float().clamp(0, 1), fov_x=fov_x, use_fp16=False)
        dep, nrm = r["depth"].float().clone(), r["normal"].float().clone()  # MoGe returns inference tensors; autograd needs normal ones
        msk = r["mask"].bool().clone() & torch.isfinite(dep) & (dep > 0)
        name = os.path.basename(str(self.train_dataset.image_paths[idx]))
        xy, P, model_w = obs.get(name, (np.zeros((0, 2)), np.zeros((0, 3)), w))
        c2w = b.T_to_world[0].detach().cpu().numpy()
        pc = (P - c2w[:3, 3]) @ c2w[:3, :3]  # world -> camera
        s_px = w / float(model_w)  # POINTS2D are at the COLMAP model's resolution (ETH3D: full size, training at 1/3)
        u, v = (xy[:, 0] * s_px).astype(int), (xy[:, 1] * s_px).astype(int)
        ok = (pc[:, 2] > 0) & (u >= 0) & (u < w) & (v >= 0) & (v < h)
        dm, mm = dep.cpu().numpy(), msk.cpu().numpy()
        ok[ok] &= mm[v[ok], u[ok]]
        scale = float(np.median(pc[ok, 2] / dm[v[ok], u[ok]])) if ok.sum() >= 20 else None
        n_dep = normals_from_z(dep, dirs)
        inner = msk & (n_dep.abs().sum(-1) > 0)
        cand = {"opencv": nrm, "opengl": nrm * torch.tensor([1.0, -1.0, -1.0], device=nrm.device)}
        for k, c in cand.items():
            state["check"]["agree"][k].append(float((c * n_dep).sum(-1).abs()[inner].median()))
        state["priors"][idx] = (dep * (scale or 1.0), cand, msk & (scale is not None))
        state["check"]["scales"].append(scale)
        return state["priors"][idx]

    def get_losses(self, gpu_batch, outputs):
        losses = orig(self, gpu_batch, outputs)
        if not torch.is_grad_enabled() or self.global_step < start or not (lam_d or lam_n):
            return losses
        b = gpu_batch
        h, w = b.rgb_gt.shape[1:3]
        dep, cand, msk = prior_for(self, b, int(b.frame_idx), h, w)
        ag = state["check"]["agree"]
        frame = max(ag, key=lambda k: np.median(ag[k]))
        dirs = torch.nn.functional.normalize(b.rays_dir[0], dim=-1)
        op = outputs["pred_opacity"][0, ..., 0]
        ed = outputs["pred_dist"][0, ..., 0] / op.clamp(min=1e-6) * dirs[..., 2]
        valid = msk & (op > 0.5)
        ld = depth_loss(ed, dep, grad_weight(b.rgb_gt[0].mean(-1)), valid)
        n_r = normals_from_z(ed, dirs)
        ln = normal_loss(n_r, cand[frame], valid & (n_r.abs().sum(-1) > 0))
        losses["prior_depth_loss"] = lam_d * ld
        losses["prior_normal_loss"] = lam_n * ln
        losses["total_loss"] = losses["total_loss"] + lam_d * ld + lam_n * ln
        if self.global_step % 1000 == 0:
            sc = [s for s in state["check"]["scales"] if s]
            chk = {"step": self.global_step, "normal_frame": frame,
                   "normal_depth_agree": float(np.median(ag[frame])) if ag[frame] else None,
                   "scale_median": float(np.median(sc)) if sc else None,
                   "scale_cv": float(np.std(sc) / np.mean(sc)) if sc else None, "views_with_prior": len(sc),
                   "views_without_scale": sum(s is None for s in state["check"]["scales"]),
                   "depth_loss": float(ld), "normal_loss": float(ln)}
            print("[prior]", json.dumps(chk), flush=True)
            run_dir = getattr(getattr(self, "tracking", None), "output_dir", None) or self.conf.out_dir  # the checkpoint folder
            json.dump(chk, open(os.path.join(run_dir, "prior_check.json"), "w"))
        return losses

    T.Trainer3DGRUT.get_losses = get_losses


def main():
    lam_d, lam_n, start, sparse = float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    install(lam_d, lam_n, start, sparse)
    script = os.path.abspath("train.py")  # run as __main__ so hydra finds configs/ beside it
    sys.argv = [script] + sys.argv[5:]
    sys.path.insert(0, os.getcwd())
    import runpy
    runpy.run_path(script, run_name="__main__")


def selfcheck():
    import torch
    h, w, f = 60, 80, 70.0
    v, u = torch.meshgrid(torch.arange(h) + 0.5, torch.arange(w) + 0.5, indexing="ij")
    d = torch.stack([(u - w / 2) / f, (v - h / 2) / f, torch.ones_like(u)], -1)
    dirs = torch.nn.functional.normalize(d, dim=-1)
    # a plane z = 3 + 0.5 x (camera frame): normal along (-0.5, 0, 1), facing the camera
    z = 3.0 / (1 - 0.5 * d[..., 0])
    n = normals_from_z(z, dirs)[5:-5, 5:-5].reshape(-1, 3)
    want = torch.nn.functional.normalize(torch.tensor([0.5, 0.0, -1.0]), dim=0)
    ang = torch.rad2deg(torch.acos((n @ want).clamp(-1, 1)))
    assert float(ang.max()) < 1.0, float(ang.max())
    valid = torch.ones(h, w, dtype=torch.bool)
    one = torch.ones(h, w)
    assert float(depth_loss(z, z, one, valid)) == 0.0
    assert abs(float(depth_loss(z * 1.1, z, one, valid)) - float(torch.log1p(0.1 * z).mean())) < 1e-5
    nz = normals_from_z(z, dirs)
    assert float(normal_loss(nz, nz, nz.abs().sum(-1) > 0)) < 1e-5
    assert float(normal_loss(nz, -nz, nz.abs().sum(-1) > 0)) < 1e-5  # sign-free
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
