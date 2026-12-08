"""Is the splat's offset from the laser a readout artifact? (card 20261208-18; a diagnostic, not a scorer)

    python readout_check.py CKPT SCAN_DIR OUT.json [RAYS_PER_VIEW]     (3dgrut venv, from the 3dgrut repo root; GPU)
    python readout_check.py                                            self-check (torch on CPU)

For a random sample of pixels in every training view (the rays splat_vs_collider.py casts: train dataset, stride 4),
the Gaussians are composited along each ray by hand, as 3DGUT evaluates them in 3D: per particle, the point of peak
response along the ray t* and the response exp(-d2/2) at it (dropped under the config's minimum response), alpha =
min(0.99, density * response), front to back by t* until transmittance falls under the config's minimum. Three
readouts per ray: expected (sum w t / sum w, what splat_vs_collider.py reads from pred_dist / opacity), median (t
where the accumulated opacity first reaches 0.5) and peak (t of the largest weight). The tracer's own pred_dist /
opacity at the same pixels checks the hand compositing: report their median gap and the share within 1 cm. Each
readout's share within 5 cm of the laser (splat_vs_collider.laser_depth, sealed), signed median offset, over pixels
whose opacity is over 0.5 and laser depth exists.
"""
import json
import math
import sys

import numpy as np


def composite(o, d, mu, R, s, dens, min_resp, min_T=1e-4, chunk=32):
    """o, d: [N, 3] ray origins and unit directions; mu [M, 3], R [M, 3, 3] (columns = particle axes), s [M, 3] scales,
    dens [M]. Returns per ray (expected t, median t, peak t, opacity), torch tensors [N]."""
    import torch
    out = []
    d2max = -2 * math.log(min_resp)
    for i in range(0, len(o), chunk):
        oc, dc = o[i:i + chunk], d[i:i + chunk]                                  # [C, 3]
        op = torch.einsum("mji,cmj->cmi", R, oc[:, None, :] - mu[None]) / s[None]  # canonical origin [C, M, 3]
        dp = torch.einsum("mji,cj->cmi", R, dc) / s[None]                          # canonical direction
        dd = (dp * dp).sum(-1).clamp(min=1e-12)
        t = -(op * dp).sum(-1) / dd
        q = op + t[..., None] * dp
        d2 = (q * q).sum(-1)
        a = torch.where((d2 <= d2max) & (t > 0), (dens[None] * torch.exp(-0.5 * d2)).clamp(max=0.99), torch.zeros_like(d2))
        tt = torch.where(a > 0, t, torch.full_like(t, float("inf")))
        ts, idx = torch.sort(tt, dim=1)
        as_ = torch.gather(a, 1, idx)
        T = torch.cumprod(torch.cat([torch.ones_like(as_[:, :1]), 1 - as_[:, :-1]], 1), 1)
        live = T >= min_T
        w = torch.where(live, T * as_, torch.zeros_like(as_))
        tsf = torch.where(torch.isfinite(ts), ts, torch.zeros_like(ts))
        opac = w.sum(1)
        exp_t = (w * tsf).sum(1) / opac.clamp(min=1e-6)
        acc = torch.cumsum(w, 1)
        k = torch.argmax((acc >= 0.5).to(torch.int8), 1)
        med = torch.where(acc[:, -1] >= 0.5, tsf.gather(1, k[:, None])[:, 0], torch.full_like(opac, float("nan")))
        peak = tsf.gather(1, torch.argmax(w, 1)[:, None])[:, 0]
        out.append(torch.stack([exp_t, med, peak, opac], 1))
    return torch.cat(out).unbind(1)


def main():
    import torch
    from threedgrut.render import Renderer
    import threedgrut.datasets as datasets
    from splat_vs_collider import laser_depth, load_scans
    ckpt, scan_dir, out = sys.argv[1:4]
    per_view = int(sys.argv[4]) if len(sys.argv) > 4 else 3000
    L = load_scans(scan_dir)
    renderer = Renderer.from_checkpoint(ckpt, "/tmp/readout_render", computes_extra_metrics=False)
    m = renderer.model
    conf = renderer.conf
    min_resp = float(conf.render.particle_kernel_min_response)
    assert int(conf.render.particle_kernel_degree) == 2, "the hand compositing assumes a Gaussian kernel"
    with torch.no_grad():
        mu, s, dens = m.get_positions(), m.get_scale(), m.get_density()[:, 0]
        qr = m.get_rotation()  # w, x, y, z
        w_, x, y, z = qr.unbind(1)
        R = torch.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w_ * z), 2 * (x * z + w_ * y),
                         2 * (x * y + w_ * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w_ * x),
                         2 * (x * z - w_ * y), 2 * (y * z + w_ * x), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)
    train, _ = datasets.make(name=conf.dataset.type, config=conf, ray_jitter=None)
    loader = torch.utils.data.DataLoader(train, batch_size=1, shuffle=False, num_workers=0)
    rng = np.random.default_rng(0)
    rows = []
    with torch.no_grad():
        for batch in loader:
            b = train.get_gpu_batch_with_intrinsics(batch)
            o = m(b)
            alpha = o["pred_opacity"][0, ::4, ::4, 0].reshape(-1)
            t_tr = (o["pred_dist"][0, ::4, ::4, 0].reshape(-1) / alpha.clamp(min=1e-6))
            c2w = b.T_to_world[0]
            dirs = torch.nn.functional.normalize(b.rays_dir[0, ::4, ::4], dim=-1).reshape(-1, 3) @ c2w[:3, :3].T
            ori = b.rays_ori[0, ::4, ::4].reshape(-1, 3) @ c2w[:3, :3].T + c2w[:3, 3]
            pick = torch.tensor(rng.choice(len(dirs), min(per_view, len(dirs)), replace=False), device=dirs.device)
            # cull to particles in front of the camera within the view cone (generous), for speed
            rel = mu - c2w[:3, 3]
            fwd = c2w[:3, 2]
            keep = (rel @ fwd > -3 * s.max(1).values) & (dens > 1e-3)
            e, md, pk, op = composite(ori[pick], dirs[pick], mu[keep], R[keep], s[keep], dens[keep], min_resp)
            tl = laser_depth(L, c2w[:3, 3].cpu().numpy(), dirs[pick].cpu().numpy())
            rows.append(np.c_[t_tr[pick].cpu().numpy(), alpha[pick].cpu().numpy(), e.cpu().numpy(), md.cpu().numpy(),
                              pk.cpu().numpy(), op.cpu().numpy(), tl])
            print(len(rows), flush=True)
    A = np.concatenate(rows)
    t_tr, a_tr, e, md, pk, op, tl = A.T
    ok = (a_tr > 0.5) & (t_tr < 30)
    has = ok & np.isfinite(tl)
    gap = np.abs(e - t_tr)[ok]
    res = {"rays": int(len(A)), "opaque_rays": int(ok.sum()), "laser_rays": int(has.sum()),
           "hand_vs_tracer_expected": {"median_abs_gap_m": round(float(np.median(gap)), 4), "within_1cm": round(float((gap <= 0.01).mean()), 4),
                                       "opacity_median_abs_gap": round(float(np.median(np.abs(op - a_tr)[ok])), 4)}}
    for name, t in (("tracer_expected", t_tr), ("expected", e), ("median", md), ("peak", pk)):
        sel = has & np.isfinite(t)
        res[name] = {"within_5cm_laser": round(float((np.abs(t[sel] - tl[sel]) <= 0.05).mean()), 4),
                     "median_minus_laser_m": round(float(np.median(t[sel] - tl[sel])), 4), "rays": int(sel.sum())}
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res, indent=1))


def selfcheck():
    import torch
    torch.manual_seed(0)
    # two thin sheets of particles across the ray: one at t = 2 (density 0.6), one at t = 5 (density 0.9)
    mu = torch.tensor([[0.0, 0.0, 2.0], [0.0, 0.0, 5.0]])
    R = torch.eye(3).repeat(2, 1, 1)
    s = torch.tensor([[1.0, 1.0, 0.01], [1.0, 1.0, 0.01]])
    dens = torch.tensor([0.6, 0.9])
    o, d = torch.zeros(1, 3), torch.tensor([[0.0, 0.0, 1.0]])
    e, md, pk, op = composite(o, d, mu, R, s, dens, 0.0113)
    w1, w2 = 0.6, 0.4 * 0.9
    assert abs(float(op) - (w1 + w2)) < 1e-5
    assert abs(float(e) - (2 * w1 + 5 * w2) / (w1 + w2)) < 1e-4    # expected depth sits between the sheets
    assert abs(float(md) - 2.0) < 1e-4 and abs(float(pk) - 2.0) < 1e-4  # median and peak read the first sheet
    # a rotated, offset particle: peak response at the foot of the perpendicular in its own metric
    ang = 0.3
    Rz = torch.tensor([[math.cos(ang), -math.sin(ang), 0], [math.sin(ang), math.cos(ang), 0], [0, 0, 1.0]])
    e2, _, _, op2 = composite(o, d, torch.tensor([[0.05, 0.0, 3.0]]), Rz[None], torch.tensor([[0.1, 0.2, 0.3]]), torch.tensor([0.5]), 0.0113)
    assert abs(float(e2) - 3.0) < 1e-4 and 0.4 < float(op2) < 0.5, (float(e2), float(op2))
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
