# Copied unchanged from the R&D division: sim/rnd/gs2d/mv_geo.py at 0ea0a60e (hand-off of rnd card 20261208-16).
"""Multi-view geometric consistency loss, written from the PGSR paper (Chen et al., "PGSR: Planar-based Gaussian
Splatting for Efficient and High-Fidelity Surface Reconstruction", arXiv 2406.06521, Sec. IV-B2, Eqs. 7-10), not from
its code (zju3dv/PGSR LICENSE.md: educational, research and non-profit use only).

A reference pixel p_r goes to the neighbour view through its own rendered surface and comes back through the
neighbour's rendered surface: phi(p_r) = || p_r - H_nr H_rn p_r ||, in pixels. For the centre pixel the plane-induced
homography H_rn = K_n (R_rn - T_rn n_r^T / d_r) K_r^-1 maps p_r exactly where projecting its back-projected point does
(that point lies on its own plane by construction, d_r = n_r . X_r), so this module reprojects points from the rendered
depth instead of forming 3x3 homographies; the same holds on the way back with the neighbour's depth, sampled
bilinearly at the forward hit. Weight w = exp(-phi) where phi < 1 px, else 0 (PGSR's occlusion gate), detached.
Loss = mean over valid pixels of w * phi; valid = both alphas > 0.5, the hit inside the neighbour image, both depths > 0.

Pixel convention: gsplat intrinsics put pixel centres at +0.5, which is grid_sample's align_corners=False convention.

  python mv_geo.py selftest       (CPU, toy plane scene: zero error when consistent, gated and correctly signed otherwise)
"""
import math

import torch
import torch.nn.functional as F


def _pix(h, w, dev, dtype=torch.float32):
    v, u = torch.meshgrid(torch.arange(h, device=dev, dtype=dtype) + 0.5, torch.arange(w, device=dev, dtype=dtype) + 0.5,
                          indexing="ij")
    return u, v


def _to_world(u, v, d, K, c2w):
    X = torch.stack([(u - K[0, 2]) / K[0, 0] * d, (v - K[1, 2]) / K[1, 1] * d, d], -1)
    return X @ c2w[:3, :3].T + c2w[:3, 3]


def _project(Xw, K, c2w):
    Xc = (Xw - c2w[:3, 3]) @ c2w[:3, :3]
    z = Xc[..., 2]
    zs = torch.where(z.abs() < 1e-6, torch.full_like(z, 1e-6), z)
    return Xc[..., 0] / zs * K[0, 0] + K[0, 2], Xc[..., 1] / zs * K[1, 1] + K[1, 2], z


def _sample(img, u, v):
    h, w = img.shape
    g = torch.stack([2 * u / w - 1, 2 * v / h - 1], -1)[None]
    return F.grid_sample(img[None, None], g, mode="bilinear", padding_mode="zeros", align_corners=False)[0, 0]


def mv_geo_loss(depth_r, alpha_r, K_r, c2w_r, depth_n, alpha_n, K_n, c2w_n, with_weight=False):
    """depth_*: [H, W] rendered z-depth; alpha_*: [H, W]; K_*: [3, 3]; c2w_*: [4, 4]. Returns (loss, stats), plus the
    detached per-pixel weight w (0 outside valid pixels) when with_weight, for the photometric term's gate."""
    h, w = depth_r.shape
    u, v = _pix(h, w, depth_r.device, depth_r.dtype)
    un, vn, zn = _project(_to_world(u, v, depth_r, K_r, c2w_r), K_n, c2w_n)
    hn, wn = depth_n.shape
    inside = (un > 0.5) & (un < wn - 0.5) & (vn > 0.5) & (vn < hn - 0.5) & (zn > 0)
    dn = _sample(depth_n, un, vn)
    an = _sample(alpha_n, un, vn)
    ub, vb, zb = _project(_to_world(un, vn, dn, K_n, c2w_n), K_r, c2w_r)
    phi = torch.sqrt((ub - u) ** 2 + (vb - v) ** 2 + 1e-12)
    valid = inside & (alpha_r > 0.5) & (an > 0.5) & (depth_r > 0) & (dn > 0) & (zb > 0)
    wgt = torch.where(phi < 1, torch.exp(-phi), torch.zeros_like(phi)).detach()
    n = int(valid.sum())
    loss = (wgt * phi)[valid].mean() if n else depth_r.sum() * 0
    with torch.no_grad():
        stats = {"valid_share": n / (h * w), "gated_share": float((valid & (phi < 1)).sum()) / max(n, 1),
                 "phi_median": float(phi[valid].median()) if n else float("nan")}
    if with_weight:
        return loss, stats, torch.where(valid, wgt, torch.zeros_like(wgt))
    return loss, stats


def mv_photo_loss(gray_r, gray_n, depth_r, normal_w_r, weight, K_r, c2w_r, K_n, c2w_n, n_samples=8192, half=3):
    """PGSR Eq. 11: (1 - NCC) between a 7x7 grayscale patch of the reference image and its warp into the neighbour image
    by the plane-induced homography of the reference pixel's rendered plane, weighted by the geometric gate w (detached).
    The paper sums over all pixels; this samples n_samples gated pixels per step (not stated in the paper).
    gray_*: [H, W] ground-truth images in [0, 1]; normal_w_r: [H, W, 3] rendered world-frame normal; weight: [H, W]."""
    h, w = depth_r.shape
    idx = torch.nonzero(weight > 0)
    if len(idx) == 0:
        return depth_r.sum() * 0, {"photo_pixels": 0, "ncc_mean": float("nan")}
    idx = idx[torch.randint(len(idx), (min(n_samples, len(idx)),), device=idx.device)]
    vi, ui = idx[:, 0], idx[:, 1]
    d = depth_r[vi, ui]
    R_r, t_r, R_n, t_n = c2w_r[:3, :3], c2w_r[:3, 3], c2w_n[:3, :3], c2w_n[:3, 3]
    n_c = normal_w_r[vi, ui] @ R_r                                   # world -> reference camera
    u0, v0 = ui.to(d.dtype) + 0.5, vi.to(d.dtype) + 0.5
    X = torch.stack([(u0 - K_r[0, 2]) / K_r[0, 0] * d, (v0 - K_r[1, 2]) / K_r[1, 1] * d, d], -1)
    dist = (n_c * X).sum(-1)                                          # plane n.X = dist through the pixel's own point
    ok = dist.abs() > 1e-4
    R = R_n.T @ R_r                                                   # X_n = R X_r + t
    t = R_n.T @ (t_r - t_n)
    H = K_n @ (R[None] + t[None, :, None] * n_c[:, None, :] / dist[:, None, None].clamp_min(1e-4).where(dist[:, None, None] > 0,
        dist[:, None, None].clamp_max(-1e-4))) @ torch.linalg.inv(K_r)
    o = torch.arange(-half, half + 1, device=d.device, dtype=d.dtype)
    oy, ox = torch.meshgrid(o, o, indexing="ij")
    pu, pv = u0[:, None] + ox.reshape(1, -1), v0[:, None] + oy.reshape(1, -1)  # [S, 49] patch pixel centres
    ref = _sample(gray_r, pu, pv)
    q = torch.stack([pu, pv, torch.ones_like(pu)], -1) @ H.transpose(1, 2)  # [S, 49, 3]
    qz = q[..., 2]
    qz = torch.where(qz.abs() < 1e-6, torch.full_like(qz, 1e-6), qz)
    qu, qv = q[..., 0] / qz, q[..., 1] / qz
    nb = _sample(gray_n, qu, qv)
    hn, wn = gray_n.shape
    full = ((pu > 0.5) & (pu < w - 0.5) & (pv > 0.5) & (pv < h - 0.5) & (qz > 0)  # whole patch inside both images
            & (qu > 0.5) & (qu < wn - 0.5) & (qv > 0.5) & (qv < hn - 0.5)).all(1)
    ok = ok & full
    rc, nc = ref - ref.mean(1, keepdim=True), nb - nb.mean(1, keepdim=True)
    ncc = (rc * nc).sum(1) / torch.sqrt((rc ** 2).sum(1) * (nc ** 2).sum(1) + 1e-8)
    wv = weight[vi, ui] * ok
    loss = (wv * (1 - ncc)).sum() / wv.sum().clamp_min(1e-8)
    return loss, {"photo_pixels": int(ok.sum()), "ncc_mean": float(ncc.detach()[ok].mean()) if ok.any() else float("nan")}


def neighbours(c2ws, max_angle=30.0, min_dist=0.01, max_dist=1.5, k=8):
    """PGSR supplement I-A: sort by relative angle then distance, keep at most k within the angle and distance limits.
    c2ws: [N, 4, 4]. Views with none inside the limits fall back to their 2 smallest-angle views (logged by the caller)."""
    z = c2ws[:, :3, 2]
    c = c2ws[:, :3, 3]
    ang = torch.rad2deg(torch.acos((z @ z.T).clamp(-1, 1)))
    dist = torch.cdist(c, c)
    out, fallback = [], 0
    for i in range(len(c2ws)):
        ok = [j for j in range(len(c2ws)) if j != i and ang[i, j] <= max_angle and min_dist <= dist[i, j] <= max_dist]
        ok.sort(key=lambda j: (float(ang[i, j]), float(dist[i, j])))
        if not ok:
            fallback += 1
            ok = sorted((j for j in range(len(c2ws)) if j != i), key=lambda j: float(ang[i, j]))[:2]
        out.append(ok[:k])
    return out, fallback


def _plane_depth(K, c2w, h, w, plane_z):
    # analytic z-depth of the world plane z = plane_z seen from camera c2w
    u, v = _pix(h, w, K.device, K.dtype)
    ray_c = torch.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], torch.ones_like(u)], -1)
    ray_w = ray_c @ c2w[:3, :3].T
    s = (plane_z - c2w[2, 3]) / ray_w[..., 2]
    return s  # ray_c has z = 1, so the parameter s is the camera z-depth


def _cam(x, yaw_deg):
    a = math.radians(yaw_deg)
    c2w = torch.eye(4, dtype=torch.float64)
    c2w[:3, :3] = torch.tensor([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]], dtype=torch.float64)
    c2w[0, 3] = x
    return c2w


def selftest():
    torch.manual_seed(0)
    h, w = 48, 64
    K = torch.tensor([[60.0, 0, 32], [0, 60.0, 24], [0, 0, 1]], dtype=torch.float64)
    cr, cn = _cam(0.0, 0.0), _cam(0.4, -8.0)
    dr, dn = _plane_depth(K, cr, h, w, 4.0), _plane_depth(K, cn, h, w, 4.0)
    one = torch.ones(h, w, dtype=torch.float64)
    loss, st = mv_geo_loss(dr, one, K, cr, dn, one, K, cn)
    assert st["valid_share"] > 0.5 and st["phi_median"] < 1e-4 and float(loss) < 1e-4, (loss, st)
    # a small bump on the reference depth gives sub-pixel phi > 0 there; its gradient pushes the depth back
    bump = dr.clone()
    bump[20:28, 20:28] += 0.15
    bump.requires_grad_(True)
    loss, st = mv_geo_loss(bump, one, K, cr, dn, one, K, cn)
    loss.backward()
    g = bump.grad[20:28, 20:28]
    assert float(loss) > 1e-4 and st["gated_share"] == 1.0, (float(loss), st)  # bump error is sub-pixel, so not gated out
    assert float((g > 0).float().mean()) > 0.9, "gradient does not push the bumped depth back toward the plane"
    # a large error is gated out (phi >= 1 px gets weight 0), so it adds nothing
    far = dr.clone()
    far[20:28, 20:28] += 2.0
    loss_far, _ = mv_geo_loss(far, one, K, cr, dn, one, K, cn)
    assert float(loss_far) < 1e-4, float(loss_far)
    # neighbour table: the rotated camera is a neighbour, a camera facing away is not
    nb, fb = neighbours(torch.stack([cr, cn, _cam(0.2, 180.0)]).float())
    assert nb[0][0] == 1 and 2 not in nb[0] and fb == 1, (nb, fb)
    # photometric term: a textured plane seen by both cameras; NCC ~ 1 at the true surface, worse when the surface is off
    def tex(c2w):
        u, v = _pix(h, w, K.device, K.dtype)
        Xw = _to_world(u, v, _plane_depth(K, c2w, h, w, 4.0), K, c2w)
        return 0.5 + 0.25 * torch.sin(9 * Xw[..., 0]) * torch.cos(7 * Xw[..., 1])
    gr, gn = tex(cr), tex(cn)
    nw = torch.zeros(h, w, 3, dtype=torch.float64)
    nw[..., 2] = -1.0                                                 # plane z = 4 faces the cameras
    _, _, wgt = mv_geo_loss(dr, one, K, cr, dn, one, K, cn, with_weight=True)
    torch.manual_seed(1)
    l_true, ps = mv_photo_loss(gr, gn, dr, nw, wgt, K, cr, K, cn, n_samples=400)
    torch.manual_seed(1)
    l_far, _ = mv_photo_loss(gr, gn, dr * 1.08, nw, wgt, K, cr, K, cn, n_samples=400)
    torch.manual_seed(1)
    l_near, _ = mv_photo_loss(gr, gn, dr * 0.92, nw, wgt, K, cr, K, cn, n_samples=400)
    assert ps["ncc_mean"] > 0.98 and float(l_true) < 0.02, (float(l_true), ps)
    assert float(l_far) > float(l_true) + 0.01 and float(l_near) > float(l_true) + 0.01, (float(l_true), float(l_far), float(l_near))
    # its gradient on the depth of an offset surface points back toward the plane
    dd = (dr * 1.04).clone().requires_grad_(True)
    torch.manual_seed(1)
    lp, _ = mv_photo_loss(gr, gn, dd, nw, wgt, K, cr, K, cn, n_samples=400)
    lp.backward()
    gsel = dd.grad[dd.grad != 0]
    assert len(gsel) > 50 and float((gsel > 0).float().mean()) > 0.8, float((gsel > 0).float().mean())
    print("selftest ok", st, "photo", round(float(l_true), 4), round(float(l_far), 4), round(float(l_near), 4))


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["selftest"]:
        selftest()
