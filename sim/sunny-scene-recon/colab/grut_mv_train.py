"""3DGRUT training with R&D's multi-view photometric term (rnd card 20261208-16 hand-off; PGSR arXiv 2406.06521 Eq. 11).

    python grut_mv_train.py WEIGHT START_STEP <train.py hydra args>     (3dgrut venv, from the 3dgrut source root)
    python grut_mv_train.py                                             self-check (torch on CPU)

Wraps Trainer3DGRUT.get_losses at import time (no fork of 3DGRUT), then runs train.py's main. From START_STEP, each
training step: one random neighbour of the batch's view by PGSR's rule (mv_geo.neighbours on the training poses);
the reference view rendered again with every Gaussian's density detached (get_density wrapped for that one render:
with live opacity the term empties regions, rnd card 15) and the neighbour rendered without gradients; expected
z-depth ED = pred_dist / pred_opacity * ray z and opacity from both; mv_geo_loss gives the detached per-pixel gate
exp(-phi) (phi < 1 px); mv_photo_loss is 1 - NCC of 7x7 grayscale patches warped through each sampled pixel's
rendered plane (normal from ED, as grut_prior_train.normals_from_z, turned to world and detached, so the term acts
through depth only), on 8192 gated pixels, added to the total loss times WEIGHT. 3DGUT's tracer reads density through
get_density() (threedgut_tracer/tracer.py), so the wrap takes effect. On the first step of the term it checks the
plumbing (critic_depth_prior.md section 3): the term's own gradient on density is zero and on positions is not, and
the second render's expected depth matches the training render's. Intrinsics come from the batch's camera rays (pinhole), so no camera-model parsing.
Writes mv_check.json (gate share, phi median, NCC mean, neighbour fallbacks) next to the run every 100 steps.
"""
import json
import os
import sys
import time

import numpy as np


def k_from_rays(dirs):
    """Pinhole K [3, 3] from unit camera rays [H, W, 3] at pixel centres (u + 0.5, v + 0.5)."""
    import torch
    x, y = dirs[..., 0] / dirs[..., 2], dirs[..., 1] / dirs[..., 2]
    fx, fy = 1.0 / (x[0, 1] - x[0, 0]), 1.0 / (y[1, 0] - y[0, 0])
    cx, cy = 0.5 - x[0, 0] * fx, 0.5 - y[0, 0] * fy
    K = torch.eye(3, dtype=dirs.dtype, device=dirs.device)
    K[0, 0], K[1, 1], K[0, 2], K[1, 2] = fx, fy, cx, cy
    return K


def install(weight, start):
    import torch
    import threedgrut.trainer as T
    from grut_prior_train import normals_from_z
    from mv_geo import mv_geo_loss, mv_photo_loss, neighbours
    state = {"nb": None, "fallback": 0, "stats": [], "first": None, "t_last": None, "dt_before": [], "dt_after": []}
    orig = T.Trainer3DGRUT.get_losses

    def item(self, idx):
        d = self.train_dataset[idx]
        b = {"data": d["data"].unsqueeze(0), "pose": d["pose"].unsqueeze(0), "intr": torch.tensor([d["intr"]]),
             "camera_idx": torch.tensor([d["camera_idx"]]), "frame_idx": torch.tensor([idx])}
        return self.train_dataset.get_gpu_batch_with_intrinsics(b)

    def depth_alpha(out, dirs):
        op = out["pred_opacity"][0, ..., 0]
        return out["pred_dist"][0, ..., 0] / op.clamp(min=1e-6) * dirs[..., 2], op

    def get_losses(self, gpu_batch, outputs):
        losses = orig(self, gpu_batch, outputs)
        now = time.time()
        if state["t_last"] is not None and torch.is_grad_enabled():
            (state["dt_after"] if self.global_step > start else state["dt_before"]).append(now - state["t_last"])
        state["t_last"] = now
        if not torch.is_grad_enabled() or self.global_step < start or not weight:
            return losses
        if state["nb"] is None:
            poses = torch.tensor(np.asarray(self.train_dataset.poses), dtype=torch.float32)
            state["nb"], state["fallback"] = neighbours(poses)
        ref = int(gpu_batch.frame_idx)
        nbr = state["nb"][ref][int(torch.randint(len(state["nb"][ref]), (1,)))]
        nb = item(self, nbr)
        model = self.model
        live = model.get_density
        model.get_density = lambda preactivation=False: live(preactivation).detach()
        try:
            out_r = model(gpu_batch, train=False)
        finally:
            model.get_density = live
        with torch.no_grad():
            out_n = model(nb, train=False)
        dir_r = torch.nn.functional.normalize(gpu_batch.rays_dir[0], dim=-1)
        dir_n = torch.nn.functional.normalize(nb.rays_dir[0], dim=-1)
        d_r, a_r = depth_alpha(out_r, dir_r)
        d_n, a_n = depth_alpha(out_n, dir_n)
        K_r, K_n = k_from_rays(dir_r), k_from_rays(dir_n)
        c_r, c_n = gpu_batch.T_to_world[0].float(), nb.T_to_world[0].float()
        with torch.no_grad():
            _, gst, wgt = mv_geo_loss(d_r.detach(), a_r.detach(), K_r, c_r, d_n, a_n, K_n, c_n, with_weight=True)
        n_w = (normals_from_z(d_r, dir_r) @ c_r[:3, :3].T).detach()
        gray_r, gray_n = gpu_batch.rgb_gt[0].mean(-1), nb.rgb_gt[0].mean(-1)
        lp, pst = mv_photo_loss(gray_r, gray_n, d_r, n_w, wgt, K_r, c_r, K_n, c_n)
        if state["first"] is None:  # plumbing check, once
            m = self.model
            gd, gp = torch.autograd.grad(lp, [m.density, m.positions], retain_graph=True, allow_unused=True)
            d_live = depth_alpha(outputs, dir_r)[0].detach()
            both = (a_r.detach() > 0.5) & (outputs["pred_opacity"][0, ..., 0].detach() > 0.5)
            state["first"] = {"step": self.global_step,
                              "density_grad_abs_max": 0.0 if gd is None else float(gd.abs().max()),
                              "position_grad_abs_max": 0.0 if gp is None else float(gp.abs().max()),
                              "second_render_depth_gap_median_m": float((d_r.detach() - d_live)[both].abs().median()) if both.any() else None,
                              "gaussians": int(m.positions.shape[0])}
            print("[mv first]", json.dumps(state["first"]), flush=True)
        losses["mv_photo_loss"] = weight * lp
        losses["total_loss"] = losses["total_loss"] + weight * lp
        state["stats"].append({**gst, **pst})
        if self.global_step % 100 == 0:
            s = state["stats"]
            chk = {"step": self.global_step, "neighbour_fallbacks": state["fallback"], "first": state["first"],
                   "photo_pixels": float(np.mean([x["photo_pixels"] for x in s])),
                   "sec_per_step_before": float(np.median(state["dt_before"])) if state["dt_before"] else None,
                   "sec_per_step_after": float(np.median(state["dt_after"])) if state["dt_after"] else None,
                   "gaussians": int(self.model.positions.shape[0]),
                   "valid_share": float(np.mean([x["valid_share"] for x in s])),
                   "gated_share": float(np.mean([x["gated_share"] for x in s])),
                   "phi_median": float(np.nanmedian([x["phi_median"] for x in s])),
                   "ncc_mean": float(np.nanmean([x["ncc_mean"] for x in s])), "photo_loss": float(lp)}
            print("[mv]", json.dumps(chk), flush=True)
            run_dir = getattr(getattr(self, "tracking", None), "output_dir", None) or self.conf.out_dir
            json.dump(chk, open(os.path.join(run_dir, "mv_check.json"), "w"))
            state["stats"] = []
        return losses

    T.Trainer3DGRUT.get_losses = get_losses


def main():
    weight, start = float(sys.argv[1]), int(sys.argv[2])
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    install(weight, start)
    script = os.path.abspath("train.py")
    sys.argv = [script] + sys.argv[3:]
    sys.path.insert(0, os.getcwd())
    import runpy
    runpy.run_path(script, run_name="__main__")


def selfcheck():
    import torch
    h, w = 40, 60
    K = torch.tensor([[50.0, 0, 31.0], [0, 52.0, 19.5], [0, 0, 1]])
    v, u = torch.meshgrid(torch.arange(h) + 0.5, torch.arange(w) + 0.5, indexing="ij")
    d = torch.nn.functional.normalize(torch.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], torch.ones_like(u)], -1), dim=-1)
    assert torch.allclose(k_from_rays(d), K, atol=1e-3), k_from_rays(d)
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
