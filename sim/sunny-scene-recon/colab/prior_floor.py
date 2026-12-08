"""MoGe-2 floor fill as a declared guess (card 20261208-15, critic_floor_fill.md section 6).

    python prior_floor.py moge IMAGES.txt IMAGE_DIR OUT_DIR [WIDTH]     MoGe-2 depth per training photo (torch, moge;
                                                                         GPU if present, else CPU)
    RASTER=vertex FILL_CELL=0.02 REACH=blind STEP_GUARD=signed \
    python prior_floor.py fill BASE.ply IMAGES.txt T_JSON MOGE_DIR DEPTH_DIR OUT_DIR    the guess, both controls, both
                                                                         scale arms (numpy, scipy, trimesh; no laser)
    python prior_floor.py                                                self-check (numpy, scipy)

moge: every training photo (every 8th by name held out, as recon.sh) resized to WIDTH (default 1600) px, MoGe-2
(Ruicheng/moge-2-vitl-normal, MIT) with fov_x from the COLMAP fx, fp32; writes OUT_DIR/<stem>.npz with z (metric depth
as MoGe gives it, unscaled; inf where MoGe masks it) and fov_x.

fill: card 11's floor fill (floor_fill.plan), then floor_fill.evidence() with each training view's MoGe depth scaled to
its PatchMatch geometric depth (prior_depth.scale_image: global scale plus the clamped local log scale; arm "global"
uses the global scale only) in place of measured depth. Before trusting it, two controls from training data only:
positive, strips of measured floor 0.3 m wide hidden (cells emptied, their PatchMatch anchors removed from every view,
the prior rescaled without them) at the wide holes' range from the cameras: fill rate and height error against the
measured floor; negative, measured non-floor cells (wall feet, kerbs, box edges) next to floor hidden the same way:
the share filled is the false-fill rate. Writes OUT_DIR/prior_report.json, prior_cells_<arm>.npz (twin xy, z, cell:
for scoring) and prior_floor_<arm>.ply (recon frame, a separate mesh: never merged into the collider).
"""
import json
import os
import sys

import numpy as np


def training_names(images_txt):
    names = [l.split()[9] for l in open(images_txt).read().rstrip("\n").splitlines() if not l.startswith("#")][::2]
    held = set(sorted(names)[::8])
    return [n for n in names if n not in held]


def fov_x_deg(images_txt, name):
    """fov_x from the PINHOLE camera of this image (cameras.txt beside images.txt)."""
    cams = {}
    for l in open(os.path.join(os.path.dirname(images_txt), "cameras.txt")):
        if l.strip() and not l.startswith("#"):
            f = l.split()
            cams[f[0]] = (float(f[2]), float(f[4]))  # width, fx
    for l in open(images_txt).read().rstrip("\n").splitlines():
        f = l.split()
        if not l.startswith("#") and len(f) >= 10 and f[9] == name:
            w, fx = cams[f[8]]
            return float(np.degrees(2 * np.arctan(w / (2 * fx))))
    raise KeyError(name)


def moge(images_txt, image_dir, out, width=1600):
    import torch
    from PIL import Image
    from moge.model.v2 import MoGeModel
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = MoGeModel.from_pretrained("Ruicheng/moge-2-vitl-normal").to(dev).eval()
    os.makedirs(out, exist_ok=True)
    for name in training_names(images_txt):
        stem = os.path.splitext(os.path.basename(name))[0]
        dst = os.path.join(out, stem + ".npz")
        if os.path.exists(dst):
            continue
        img = Image.open(os.path.join(image_dir, os.path.basename(name))).convert("RGB")
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
        x = torch.tensor(np.asarray(img) / 255.0, dtype=torch.float32).permute(2, 0, 1).to(dev)
        fov = fov_x_deg(images_txt, name)
        with torch.no_grad():
            o = model.infer(x, fov_x=fov, use_fp16=False)
        z = o["depth"].cpu().numpy().astype(np.float32)
        z[~o["mask"].cpu().numpy().astype(bool)] = np.inf
        np.savez_compressed(dst, z=z, fov_x=fov)
        print(stem, z.shape, round(float(np.median(z[np.isfinite(z)])), 2), flush=True)


def resample(D, shape):
    """Nearest-pixel resample of a depth map to shape (h, w)."""
    r = np.minimum((np.arange(shape[0]) + 0.5) * D.shape[0] / shape[0], D.shape[0] - 1).astype(int)
    c = np.minimum((np.arange(shape[1]) + 0.5) * D.shape[1] / shape[1], D.shape[1] - 1).astype(int)
    return D[np.ix_(r, c)]


def hide_anchors(D, M, K, w, h, hidden, lo, cell):
    """Zero the depth pixels whose back-projected point (twin frame) falls in a hidden raster cell."""
    hh, ww = D.shape
    u, v = np.meshgrid((np.arange(ww) + 0.5) * w / ww, (np.arange(hh) + 0.5) * h / hh)
    ray = np.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], np.ones_like(u)], -1)
    X = (ray * D[..., None]) @ M[:3, :3].T + M[:3, 3]
    ij = np.floor((X[..., :2] - lo) / cell).astype(int)
    ok = (D > 0) & (ij[..., 0] >= 0) & (ij[..., 1] >= 0) & (ij[..., 0] < hidden.shape[0]) & (ij[..., 1] < hidden.shape[1])
    out = D.copy()
    sel = np.zeros(D.shape, bool)
    sel[ok] = hidden[ij[..., 0][ok], ij[..., 1][ok]]
    out[sel] = 0
    return out


def scaled_views(priors, meas, cams, arm, hidden=None, lo=None, cell=None):
    """[(scaled prior depth, 0 where none, c2w, K, w, h)] per training view; priors and meas at the prior's resolution."""
    from prior_depth import scale_image
    out, s = [], []
    for zp, zm, (M, K, w, h) in zip(priors, meas, cams):
        if hidden is not None:
            zm = hide_anchors(zm, M, K, w, h, hidden, lo, cell)
        r = scale_image(zp, zm)
        if r is None:
            continue
        z, s0 = r[0], r[1]
        z = zp * s0 if arm == "global" else z
        out.append((np.where(np.isfinite(z), z, 0.0).astype(np.float32), M, K, w, h))
        s.append(s0)
    return out, s


def strips(mask, width_cells, length_cells, rng, n, allowed):
    """Up to n axis-aligned width x length rectangles of cells lying wholly in mask, centred where allowed."""
    hide = np.zeros(mask.shape, bool)
    cand = np.argwhere(allowed)
    rng.shuffle(cand)
    k = 0
    for i, j in cand:
        a, b = (width_cells, length_cells) if k % 2 else (length_cells, width_cells)
        sl = (slice(i - a // 2, i - a // 2 + a), slice(j - b // 2, j - b // 2 + b))
        if sl[0].start < 0 or sl[1].start < 0 or sl[0].stop > mask.shape[0] or sl[1].stop > mask.shape[1]:
            continue
        if mask[sl].all() and not hide[sl].any():
            hide[sl] = True
            k += 1
            if k == n:
                break
    return hide


def fill(base, images, tjson, moge_dir, depth_dir, out):
    import trimesh
    from scipy import ndimage
    import floor_fill as F
    os.makedirs(out, exist_ok=True)
    T = np.asarray(json.load(open(tjson))["frame"]["T_twin_from_recon"], float)
    assert np.allclose(T[:3, :3].T @ T[:3, :3], np.eye(3), atol=1e-6)
    mesh = trimesh.load(base, force="mesh")
    v_t = mesh.vertices @ T[:3, :3].T + T[:3, 3]
    names_all = [l.split()[9] for l in open(images).read().rstrip("\n").splitlines() if not l.startswith("#")][::2]
    cam_all = dict(zip(names_all, [(T @ M, K, w, h) for M, K, w, h in F.cameras(images)]))
    cams_xy = np.array([c[0][:2, 3] for c in cam_all.values()])
    radii = [F.blind_radius(*c) for c in cam_all.values()] if F.REACH == "blind" else None
    ras = {}
    cells, lo, _ = F.plan(v_t, cams_xy, radii, None, ras)
    names = training_names(images)
    priors, meas, cams = [], [], []
    for nm in names:
        stem = os.path.splitext(os.path.basename(nm))[0]
        zp = np.load(os.path.join(moge_dir, stem + ".npz"))["z"]
        priors.append(zp)
        meas.append(resample(F.read_depth(os.path.join(depth_dir, f"{nm}.geometric.bin")), zp.shape))
        cams.append(cam_all[nm])
    rng = np.random.default_rng(0)
    occ, flo = ras["occ"], ras["flo"]
    gx, gy = ras["gx"], ras["gy"]
    tc = np.array([c[0][:3, 3] for c in cams])
    dist = np.full(gx.shape, np.inf)
    for cx, cy, _ in tc:
        dist = np.minimum(dist, np.hypot(gx - cx, gy - cy))
    band = (dist >= 3.0) & (dist <= 10.0)  # the wide holes sit 3 to 10 m from the nearest camera
    rep = {"views": len(cams), "band_m": [3.0, 10.0]}
    w3, l10 = int(round(0.3 / F.CELL)), int(round(1.0 / F.CELL))
    pos_hide = strips(flo & ~ndimage.binary_dilation(~flo, iterations=int(round(0.5 / F.CELL))), w3, l10, rng, 40, band)
    nonfloor = occ & ~flo & ndimage.binary_dilation(flo, iterations=2) & band
    lab, n = ndimage.label(nonfloor, structure=np.ones((3, 3)))
    order = rng.permutation(np.arange(1, n + 1))
    neg_hide = np.zeros(occ.shape, bool)
    for k in order:  # about 5 m2 of non-floor cells, whole components
        neg_hide |= lab == k
        if neg_hide.sum() * F.CELL ** 2 >= 5.0:
            break
    for arm in ("local", "global"):
        r = {}
        for ctl, hide in (("positive", pos_hide), ("negative", neg_hide)):
            ras_c = dict(ras, occ=occ & ~hide, flo=flo & ~hide, fz=np.where(hide, np.nan, ras["fz"]))
            views, _ = scaled_views(priors, meas, cams, arm, hide, lo, F.CELL)
            new, _ = F.evidence(ras_c, cells, views)
            got = np.zeros(occ.shape, bool)
            got[new[:, 0].astype(int), new[:, 1].astype(int)] = True
            share = float((got & hide).sum() / max(hide.sum(), 1))
            r[ctl] = {"hidden_m2": round(hide.sum() * F.CELL ** 2, 2), "filled_share": round(share, 3)}
            if ctl == "positive" and (got & hide).any():
                sel = got[new[:, 0].astype(int), new[:, 1].astype(int)] & hide[new[:, 0].astype(int), new[:, 1].astype(int)]
                err = np.abs(new[sel, 2] - ras["fz"][new[sel, 0].astype(int), new[sel, 1].astype(int)])
                r[ctl]["height_err_p95_m"] = round(float(np.percentile(err, 95)), 4)
        views, scales = scaled_views(priors, meas, cams, arm)
        new, ev = F.evidence(ras, cells, views)
        r["fill"] = ev
        r["scale_median"] = round(float(np.median(scales)), 4)
        xy = np.c_[lo[0] + (new[:, 0] + 0.5) * F.CELL, lo[1] + (new[:, 1] + 0.5) * F.CELL]
        np.savez(os.path.join(out, f"prior_cells_{arm}.npz"), xy=xy, z=new[:, 2], cell=F.CELL)
        if len(new):
            pv, pf = F.patch(new, lo)
            Ti = np.linalg.inv(T)
            trimesh.Trimesh(pv @ Ti[:3, :3].T + Ti[:3, 3], pf, process=False).export(os.path.join(out, f"prior_floor_{arm}.ply"))
        rep[arm] = r
        print(arm, json.dumps(r), flush=True)
    json.dump(rep, open(os.path.join(out, "prior_report.json"), "w"), indent=1)


def selfcheck():
    rng = np.random.default_rng(0)
    m = np.ones((40, 40), bool)
    m[:, 30:] = False
    h = strips(m, 3, 10, rng, 5, m)
    assert h.any() and not (h & ~m).any(), "strips stay inside the mask"
    D = np.full((4, 6), 2.0)
    assert resample(D, (8, 12)).shape == (8, 12) and resample(D, (2, 3)).shape == (2, 3)
    # hide_anchors: a camera 2 m up looking straight down sees the floor; hiding the cells under the image centre
    # zeroes the centre pixels and nothing else
    K = np.array([[100.0, 0, 50], [0, 100.0, 50], [0, 0, 1]])
    M = np.eye(4); M[:3, :3] = np.array([[1.0, 0, 0], [0, -1, 0], [0, 0, -1]]); M[:3, 3] = [0, 0, 2.0]
    D = np.full((100, 100), 2.0)
    lo, cell = np.array([-1.0, -1.0]), 0.1
    hidden = np.zeros((20, 20), bool)
    hidden[9:11, 9:11] = True  # x, y in [-0.1, 0.1)
    out = hide_anchors(D, M, K, 100, 100, hidden, lo, cell)
    assert (out == 0).sum() == 100 and out[50, 50] == 0 and out[0, 0] == 2.0, (out == 0).sum()
    print("ok")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "moge":
        moge(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 1600)
    elif len(sys.argv) > 1 and sys.argv[1] == "fill":
        fill(*sys.argv[2:8])
    else:
        selfcheck()
