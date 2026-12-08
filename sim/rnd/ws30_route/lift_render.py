"""WS30 splat-route probe (rnd card 20261208-01-ws30-lift-route).

Lift the IN-camera frame to 3D with MoGe-2 metric depth (scale fixed to the calibrated floor), render it at the OUT
camera pose with a z-buffer, and score against the real OUT frame. A control lifts the OUT frame and renders it back
at the OUT pose. Scores follow scores() in sim/sunny-scene-recon/colab/compare_eval.py (LPIPS alex normalize=True on
the full frame, unrendered pixels black; psnr_hit over rendered pixels; coverage).

  python lift_render.py IN_MP4 OUT_MP4 CAMERAS_JSON OUT_DIR [--times 1 25 40]

Writes OUT_DIR/metrics.json and OUT_DIR/evidence/ (one sheet per time step: real OUT | IN lifted to OUT | real IN).
"""
import argparse
import hashlib
import json
import os
import subprocess

import cv2
import numpy as np
import torch

FLOOR_PATCH = (15.4, 18.6, 2.05, 3.75)  # clear belt patch x0 x1 y0 y1 (depth_scale.json), plant frame


def frame(mp4, t):
    cap = cv2.VideoCapture(mp4)
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * 30)))
    ok, bgr = cap.read()
    assert ok, (mp4, t)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def rays(K, R, w, h):
    """Unit-depth camera rays (z = 1) per pixel and the same rays in the plant frame."""
    uu, vv = np.meshgrid(np.arange(w), np.arange(h))
    d_cam = np.stack([uu, vv, np.ones_like(uu)], -1).reshape(-1, 3) @ np.linalg.inv(K).T
    return d_cam, d_cam @ R  # x_cam = R X + T  ->  X = R^T x_cam + C, so a row vector times R


def lift(rgb, cam, model, dev):
    """Metric points in the plant frame (h*w, 3) and a validity mask, depth scaled so the clear belt lies at z = 0."""
    h, w = rgb.shape[:2]
    K, R, C = (np.array(cam[k], np.float64) for k in ("K", "R", "C"))
    fov_x = np.degrees(2 * np.arctan(w / 2 / K[0, 0]))
    with torch.no_grad():
        out = model.infer(torch.tensor(rgb / 255.0, dtype=torch.float32, device=dev).permute(2, 0, 1), fov_x=fov_x, use_fp16=False)
    z = out["depth"].cpu().numpy().reshape(-1).astype(np.float64)
    ok = out["mask"].cpu().numpy().reshape(-1) & np.isfinite(z) & (z > 0)
    d_cam, d_w = rays(K, R, w, h)
    # Depth (z) at which each ray meets the floor z = 0; pixels whose floor hit is in the clear patch fix the scale.
    z_floor = np.where(d_w[:, 2] < 0, -C[2] / d_w[:, 2], np.inf)
    F = C + z_floor[:, None] * d_w
    patch = ok & np.isfinite(z_floor) & (F[:, 0] > FLOOR_PATCH[0]) & (F[:, 0] < FLOOR_PATCH[1]) \
        & (F[:, 1] > FLOOR_PATCH[2]) & (F[:, 1] < FLOOR_PATCH[3])
    s = np.median(z_floor[patch] / z[patch])
    on_floor = patch & (np.abs(s * z - z_floor) < 0.05 * z_floor)  # refit on pixels that really are floor
    s = np.median(z_floor[on_floor] / z[on_floor])
    P = C + (s * z)[:, None] * d_w
    return P, ok, {"scale": float(s), "floor_px": int(on_floor.sum()),
                   "floor_z_abs_median_m": float(np.median(np.abs(P[on_floor, 2])))}


def render(P, colors, ok, cam, w, h, radius=1):
    """Z-buffered point splat (square of side 2*radius+1) of plant-frame points into a camera."""
    K, R, T = (np.array(cam[k], np.float64) for k in ("K", "R", "T"))
    x = P[ok] @ R.T + T
    c = colors[ok]
    front = x[:, 2] > 0.05
    x, c = x[front], c[front]
    u = np.round(x[:, 0] / x[:, 2] * K[0, 0] + K[0, 2]).astype(int)
    v = np.round(x[:, 1] / x[:, 2] * K[1, 1] + K[1, 2]).astype(int)
    img, zbuf = np.zeros((h, w, 3), np.float32), np.full((h, w), np.inf)
    order = np.argsort(-x[:, 2])  # far first, near points overwrite
    u, v, zz, c = u[order], v[order], x[order, 2], c[order]
    for du in range(-radius, radius + 1):
        for dv in range(-radius, radius + 1):
            uu, vv = u + du, v + dv
            m = (uu >= 0) & (uu < w) & (vv >= 0) & (vv < h)
            uu, vv, z_, c_ = uu[m], vv[m], zz[m], c[m]
            # later (nearer) writes win in numpy fancy assignment; keep only those nearer than the buffer
            near = z_ < zbuf[vv, uu]
            img[vv[near], uu[near]], zbuf[vv[near], uu[near]] = c_[near], z_[near]
    return img, np.isfinite(zbuf)


def scores(pred, gt, mask, metrics):
    """compare_eval.py scores(), on CPU."""
    p, g = (torch.tensor(x, dtype=torch.float32).permute(2, 0, 1)[None] for x in (pred, gt))
    mse_hit = ((pred - gt) ** 2)[mask].mean() if mask.any() else np.nan
    return {"psnr": float(-10 * np.log10(((pred - gt) ** 2).mean())), "psnr_hit": float(-10 * np.log10(mse_hit)),
            "ssim": float(metrics["ssim"](p, g)), "lpips": float(metrics["lpips"](p, g)), "coverage": float(mask.mean())}


def label(img, text):
    img = (np.clip(img, 0, 1) * 255).astype(np.uint8).copy()
    cv2.putText(img, text, (16, 44), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (255, 255, 0), 3, cv2.LINE_AA)
    return img


def main():
    ap = argparse.ArgumentParser()
    for k in ("in_mp4", "out_mp4", "cams", "out_dir"):
        ap.add_argument(k)
    ap.add_argument("--times", type=float, nargs="+", default=[1, 25, 40])
    a = ap.parse_args()
    from moge.model.v2 import MoGeModel
    from torchmetrics.image import LearnedPerceptualImagePatchSimilarity, StructuralSimilarityIndexMeasure
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    model = MoGeModel.from_pretrained("Ruicheng/moge-2-vitl-normal").to(dev).eval()
    metrics = {"ssim": StructuralSimilarityIndexMeasure(data_range=1.0),
               "lpips": LearnedPerceptualImagePatchSimilarity(net_type="alex", normalize=True)}
    cams = json.load(open(a.cams))["cams"]
    w, h = cams["out"]["size"]
    ev = os.path.join(a.out_dir, "evidence")
    os.makedirs(ev, exist_ok=True)
    rows, ctrl, scale = [], [], {}
    for t in a.times:
        rin, rout = frame(a.in_mp4, t), frame(a.out_mp4, t)
        gt = rout.astype(np.float32) / 255
        P, ok, si = lift(rin, cams["in"], model, dev)
        img, m = render(P, rin.reshape(-1, 3).astype(np.float32) / 255, ok, cams["out"], w, h)
        rows.append(scores(img, gt, m, metrics))
        Po, oko, so = lift(rout, cams["out"], model, dev)
        imgc, mc = render(Po, gt.reshape(-1, 3), oko, cams["out"], w, h)
        ctrl.append(scores(imgc, gt, mc, metrics))
        scale[f"in_{t:g}"], scale[f"out_{t:g}"] = si, so
        r = rows[-1]
        sheet = np.concatenate([label(gt, f"real OUT t={t:g}s"),
                                label(img, f"IN lifted to OUT  lpips {r['lpips']:.3f} cov {r['coverage']:.2f}"),
                                label(rin.astype(np.float32) / 255, "real IN (source)")], 1)
        cv2.imwrite(os.path.join(ev, f"sheet_t{t:02g}.jpg"), cv2.cvtColor(cv2.resize(sheet, None, fx=0.5, fy=0.5),
                                                                          cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
        print(f"t={t:g} route {r}  control {ctrl[-1]}", flush=True)
    mean = lambda L, k: float(np.mean([x[k] for x in L]))
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    out = {"run_id": os.path.basename(os.path.normpath(a.out_dir)), "script": "sim/rnd/ws30_route/lift_render.py",
           "commit": commit, "scene": "carda_ws30_cycle003", "split": "t=" + ",".join(f"{t:g}" for t in a.times),
           "n_trials": len(a.times), "seeds": a.times,
           "input_sha256": {os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()
                            for p in (a.in_mp4, a.out_mp4, a.cams)}}
    for k in ("lpips", "coverage", "psnr_hit", "psnr", "ssim"):
        out[k] = mean(rows, k)
        out[f"control_{k}"] = mean(ctrl, k)
    out["per_time"] = {f"{t:g}": {"route": r, "control": c} for t, r, c in zip(a.times, rows, ctrl)}
    out["depth_scale"] = scale
    json.dump(out, open(os.path.join(a.out_dir, "metrics.json"), "w"), indent=1)
    print(json.dumps({k: out[k] for k in out if not isinstance(out[k], dict)}, indent=1))


if __name__ == "__main__":
    main()
