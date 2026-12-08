"""MoGe-2 depth per image, scaled to measured depth (11-26 plan Task 3, with docs/research/critic_depth_prior.md fixes).

    python prior_depth.py CAPTURE ANCHOR_DIR OUT [--max-images N]    (a venv with torch and moge; GPU)
    python prior_depth.py                                            self-check (numpy, scipy)

CAPTURE has sparse/0/{cameras,images}.txt (PINHOLE) and images/. ANCHOR_DIR holds measured z-depth per image as
<stem>.png (uint16 mm, 0 = none), e.g. recon.sh's OUT/tsdf/depth (PatchMatch geometric depth at the dense
resolution). Each image: MoGe-2 (Ruicheng/moge-2-vitl-normal, MIT) with fov_x from the COLMAP fx and fp32; anchors
are the measured depth eroded 2 px; one global scale s0 = exp(median log(z_ref / z_prior)) over anchors that pass
the conflict test; then an anchored local log scale on a 1/8 grid, clamped to +-0.15 around log s0, filled outward
from cells with anchors. No shift in z (it bends planes). Images with under 0.5% anchors take the median scale of
the others (never 1.0 on a non-metric solve).

Writes OUT/<stem>.npz (z: float32 scaled prior depth at the anchor resolution, inf where MoGe masks it; normal;
s0; scale_map; anchor_dist_px; n_support; scale_source) and OUT/summary.json with the critic's Task 3 numbers per
image and overall: fill error on hidden anchors (10% of anchor pixels hidden in 64 and 256 px blocks, global and
local scale), error within 30 px of an anchor, seam step on the first ring of filled pixels, within-image IQR of the
log ratio, slope of log ratio against log depth, and the inverse-depth affine diagnostic.
"""
import json
import os
import sys

import numpy as np
from scipy import ndimage

GRID, CLAMP, CONFLICT, MIN_SHARE = 8, 0.15, 0.10, 0.005


def valid(z):
    return np.isfinite(z) & (z > 0)


def fit_scale(z_prior, z_ref):
    """Global scale exp(median log(z_ref / z_prior)) over pixels where both are finite and positive; (scale, count)."""
    m = valid(z_prior) & valid(z_ref)
    if not m.any():
        return None, 0
    return float(np.exp(np.median(np.log(z_ref[m] / z_prior[m])))), int(m.sum())


def local_log_scale(z_prior, z_ref, s0, grid=GRID, clamp=CLAMP, min_px=20):
    """Per-pixel log scale: median log ratio per cell of a (h/grid, w/grid) lattice where a cell has min_px anchors,
    clamped to log s0 +- clamp, empty cells taking the nearest filled cell, upsampled bilinearly."""
    h, w = z_prior.shape
    m = valid(z_prior) & valid(z_ref)
    lr = np.where(m, np.log(np.where(m, z_ref, 1) / np.where(m, z_prior, 1)), np.nan)
    gh, gw = max(1, h // grid), max(1, w // grid)
    ys, xs = np.linspace(0, h, gh + 1).astype(int), np.linspace(0, w, gw + 1).astype(int)
    cell = np.full((gh, gw), np.nan)
    for i in range(gh):
        for j in range(gw):
            blk = lr[ys[i]:ys[i + 1], xs[j]:xs[j + 1]]
            blk = blk[np.isfinite(blk)]
            if len(blk) >= min_px:
                cell[i, j] = np.median(blk)
    ls0 = np.log(s0)
    if np.isnan(cell).all():
        return np.full((h, w), ls0)
    cell = np.clip(cell, ls0 - clamp, ls0 + clamp)
    idx = ndimage.distance_transform_edt(np.isnan(cell), return_distances=False, return_indices=True)
    cell = cell[tuple(idx)]
    zoom = ndimage.zoom(cell, (h / gh, w / gw), order=1)
    return zoom[:h, :w] if zoom.shape[0] >= h and zoom.shape[1] >= w else np.pad(zoom, ((0, h - zoom.shape[0]), (0, w - zoom.shape[1])), mode="edge")


def anchors_from(z_meas, erode_px=2):
    m = valid(z_meas)
    if erode_px:
        m = ndimage.binary_erosion(m, iterations=erode_px)
    return np.where(m, z_meas, 0.0)


def conflict_free(z_prior, z_ref, s0, tol=CONFLICT):
    """Anchors whose log ratio is within tol of log s0 (the rest are reflections, glass or PatchMatch outliers)."""
    m = valid(z_prior) & valid(z_ref)
    out = np.zeros_like(z_ref)
    ok = m.copy()
    ok[m] = np.abs(np.log(z_ref[m] / z_prior[m]) - np.log(s0)) <= tol
    out[ok] = z_ref[ok]
    return out, float(1 - ok.sum() / max(m.sum(), 1))


def scale_image(z_prior, z_meas):
    """(scaled z, s0, log scale map, anchor distance px, n_support, conflict share) or None when support is too low."""
    z_ref = anchors_from(z_meas)
    s0, n = fit_scale(z_prior, z_ref)
    if s0 is None or n < MIN_SHARE * z_prior.size:
        return None
    z_ok, conflict = conflict_free(z_prior, z_ref, s0)
    s0, n = fit_scale(z_prior, z_ok)
    ls = local_log_scale(z_prior, z_ok, s0)
    dist = ndimage.distance_transform_edt(~valid(z_ok))
    return np.where(valid(z_prior), z_prior * np.exp(ls), np.inf), s0, ls, dist, n, conflict


def hidden_blocks(shape, rng, share=0.10, sizes=(64, 256)):
    """Mask hiding about `share` of the image in square blocks of the given sizes."""
    h, w = shape
    hide = np.zeros(shape, bool)
    while hide.mean() < share:
        s = sizes[rng.integers(len(sizes))]
        y, x = rng.integers(0, max(1, h - s)), rng.integers(0, max(1, w - s))
        hide[y:y + s, x:x + s] = True
    return hide


def task3_numbers(z_prior, z_meas, rng):
    """The critic's Task 3 checks for one image (relative errors as fractions, distances in metres)."""
    z_ref = anchors_from(z_meas)
    hide = hidden_blocks(z_prior.shape, rng)
    target = valid(z_ref) & hide & valid(z_prior)
    r = scale_image(z_prior, np.where(hide, 0.0, z_meas))
    if r is None or not target.any():
        return None
    z_loc, s0, ls, dist, n, conflict = r
    rel = lambda z: np.abs(z[target] - z_ref[target]) / z_ref[target]
    near = target & (dist <= 30)
    full = scale_image(z_prior, z_meas)
    zf = full[0]
    filled = valid(zf) & ~valid(z_ref)
    ring = filled & ndimage.binary_dilation(valid(z_ref), iterations=1)
    nb = ndimage.grey_dilation(np.where(valid(z_ref), z_ref, 0), size=3)
    m = valid(z_prior) & valid(z_ref)
    lr = np.log(z_ref[m] / z_prior[m])
    slope = float(np.polyfit(np.log(z_prior[m]), lr, 1)[0]) if m.sum() > 10 else None
    inv = np.c_[1 / z_prior[m], np.ones(m.sum())]
    ab = np.linalg.lstsq(inv, 1 / z_ref[m], rcond=None)[0]
    res_affine = np.median(np.abs(1 / (inv @ ab) - z_ref[m]) / z_ref[m])
    res_scale = np.median(np.abs(full[1] * z_prior[m] - z_ref[m]) / z_ref[m])
    return {"s0": full[1], "n_support": int(full[4]), "support_share": round(float(m.mean()), 4),
            "conflict_share": round(full[5], 4),
            "hidden_rel_err_global": float(np.median(np.abs(s0 * z_prior[target] - z_ref[target]) / z_ref[target])),
            "hidden_rel_err_local": float(np.median(rel(z_loc))),
            "hidden_abs_err_near30px_m": float(np.median(np.abs(z_loc[near] - z_ref[near]))) if near.any() else None,
            "seam_step_m": float(np.median(np.abs(zf[ring] - nb[ring]))) if ring.any() else None,
            "log_ratio_iqr": float(np.subtract(*np.percentile(lr, [75, 25]))),
            "log_ratio_slope": slope,
            "inverse_affine_residual_cut": float(1 - res_affine / max(res_scale, 1e-9))}


def read_pinhole(sparse):
    cams, imgs = {}, []
    for l in open(os.path.join(sparse, "cameras.txt")):
        if l.strip() and not l.startswith("#"):
            c = l.split()
            cams[c[0]] = (int(c[2]), int(c[3]), *map(float, c[4:8]))
    lines = [l for l in open(os.path.join(sparse, "images.txt")).read().rstrip("\n").splitlines() if not l.startswith("#")]
    for l in lines[::2]:
        f = l.split()
        imgs.append((f[9], cams[f[8]]))
    return imgs


def main():
    import torch
    from PIL import Image
    from moge.model.v2 import MoGeModel
    cap, anchor_dir, out = sys.argv[1:4]
    lim = int(sys.argv[sys.argv.index("--max-images") + 1]) if "--max-images" in sys.argv else None
    os.makedirs(out, exist_ok=True)
    model = MoGeModel.from_pretrained("Ruicheng/moge-2-vitl-normal").cuda().eval()
    rng = np.random.default_rng(0)
    per, pending = {}, []
    for name, (w, h, fx, fy, cx, cy) in read_pinhole(os.path.join(cap, "sparse/0"))[:lim]:
        stem = os.path.splitext(os.path.basename(name))[0]
        zp = os.path.join(anchor_dir, stem + ".png")
        if not os.path.exists(zp):
            continue
        z_meas = np.asarray(Image.open(zp), np.float32) / 1000.0
        img = Image.open(os.path.join(cap, "images", name)).convert("RGB").resize(z_meas.shape[::-1], Image.LANCZOS)
        assert abs(cx - w / 2) < 0.01 * w and abs(cy - h / 2) < 0.01 * w, f"{name}: principal point off centre"
        fov_x = float(np.degrees(2 * np.arctan(w / (2 * fx))))
        x = torch.tensor(np.asarray(img) / 255.0, dtype=torch.float32).permute(2, 0, 1).cuda()
        with torch.no_grad():
            o = model.infer(x, fov_x=fov_x, use_fp16=False)
        z_prior = o["depth"].cpu().numpy().astype(np.float32)
        z_prior[~o["mask"].cpu().numpy().astype(bool)] = np.inf
        normal = o["normal"].cpu().numpy().astype(np.float32) if "normal" in o else None
        nums = task3_numbers(z_prior, z_meas, rng)
        r = scale_image(z_prior, z_meas)
        if r is None:
            pending.append((stem, z_prior, normal))
            per[stem] = {"scale_source": "median_of_others", "task3": None}
            continue
        z, s0, ls, dist, n, conflict = r
        np.savez_compressed(os.path.join(out, stem + ".npz"), z=z.astype(np.float32), normal=normal, s0=s0,
                            scale_map=np.exp(ls).astype(np.float32), anchor_dist_px=dist.astype(np.float32),
                            n_support=n, scale_source="patchmatch")
        per[stem] = {"scale_source": "patchmatch", "s0": s0, "fov_x": fov_x, "task3": nums}
        print(stem, json.dumps(per[stem]), flush=True)
    s_med = float(np.median([v["s0"] for v in per.values() if "s0" in v]))
    for stem, z_prior, normal in pending:
        np.savez_compressed(os.path.join(out, stem + ".npz"), z=(z_prior * s_med).astype(np.float32), normal=normal,
                            s0=s_med, n_support=0, scale_source="median_of_others")
    rows = [v["task3"] for v in per.values() if v.get("task3")]
    agg = lambda k: float(np.median([r[k] for r in rows if r.get(k) is not None])) if rows else None
    s = np.array([v["s0"] for v in per.values() if "s0" in v])
    summary = {"n_images": len(per), "n_low_support": len(pending), "scale_median": s_med,
               "scale_cv": float(s.std() / s.mean()), "scales": {k: v.get("s0") for k, v in per.items()},
               **{f"median_{k}": agg(k) for k in ("hidden_rel_err_global", "hidden_rel_err_local",
                                                  "hidden_abs_err_near30px_m", "seam_step_m", "log_ratio_iqr",
                                                  "log_ratio_slope", "inverse_affine_residual_cut", "conflict_share")},
               "per_image": per}
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("per_image", "scales")}))


def selfcheck():
    rng = np.random.default_rng(1)
    h, w = 240, 320
    v, u = np.mgrid[0:h, 0:w]
    z_true = 2.0 + 0.01 * u + 0.005 * v                    # a tilted plane, 2 to 6.4 m
    z_prior = z_true / 2.5
    z_ref = np.where(rng.random((h, w)) < 0.3, z_true, 0.0)
    out = rng.random((h, w)) < 0.05
    z_ref = np.where(out & (z_ref > 0), z_ref * 3, z_ref)  # 5% outliers among anchors
    s, n = fit_scale(z_prior, z_ref)
    assert abs(s - 2.5) / 2.5 < 0.01 and n > 0, s
    zp_inf = z_prior.copy()
    zp_inf[:, :40] = np.inf                                # MoGe-masked pixels must not count
    s2, n2 = fit_scale(zp_inf, z_ref)
    assert abs(s2 - 2.5) / 2.5 < 0.01 and n2 < n, (s2, n2, n)
    assert fit_scale(z_prior, np.zeros((h, w))) == (None, 0)
    # anchors only on the left half: the right half fills at the global scale, seam continuous
    z_left = np.where(u < w // 2, z_true, 0.0)
    r = scale_image(z_prior, z_left)
    zf = r[0]
    assert np.median(np.abs(zf[:, w // 2:] - z_true[:, w // 2:]) / z_true[:, w // 2:]) < 0.01
    # a smooth shape error (prior 10% too deep on the right): the local scale absorbs it near anchors
    bend = z_prior * (1 + 0.1 * u / w)
    nums = task3_numbers(bend, z_true, rng)
    assert nums["hidden_rel_err_local"] < nums["hidden_rel_err_global"], nums
    assert nums["seam_step_m"] is None or nums["seam_step_m"] < 0.05, nums
    assert scale_image(z_prior, np.zeros((h, w))) is None  # no support -> median of the others in main()
    print("ok")


if __name__ == "__main__":
    selfcheck() if len(sys.argv) == 1 else main()
