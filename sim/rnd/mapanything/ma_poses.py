"""MapAnything (facebook/map-anything-apache, Apache-2.0) poses and metric scale on ETH3D delivery_area rig video,
scored against ETH3D's rig poses (rnd card 20261208-04-mapanything-rig).

  python ma_poses.py SCENE_DIR OUT_DIR [--max_views 150] [--commit SHA] [--intrinsics]

Images only (no poses given; with --intrinsics, ETH3D's pinhole intrinsics for the camera are passed too): one rig camera's frames in time order, strided to at most max_views.
Score: Sim3 (Umeyama, with scale) from predicted camera centres to ETH3D centres; median and RMSE centre error after
alignment, scale_error = |s - 1| (s maps MapAnything metres to ETH3D metres, so 0 means metric scale is right),
median rotation error after the alignment rotation. Writes OUT_DIR/metrics.json, OUT_DIR/evidence/trajectory.png.
"""
import argparse
import json
import os
from pathlib import Path

import numpy as np


def read_images_txt(path):
    """ETH3D/COLMAP images.txt -> {name: (camera_id, c2w 4x4)}."""
    from scipy.spatial.transform import Rotation
    out = {}
    lines = [l for l in Path(path).read_text().splitlines() if l and not l.startswith("#")]
    for line in lines[::2]:
        f = line.split()
        qw, qx, qy, qz, tx, ty, tz = map(float, f[1:8])
        R = Rotation.from_quat([qx, qy, qz, qw]).as_matrix()
        c2w = np.eye(4)
        c2w[:3, :3], c2w[:3, 3] = R.T, -R.T @ np.array([tx, ty, tz])
        out[f[9]] = (int(f[8]), c2w)
    return out


def read_pinhole(path, cam):
    """fx, fy, cx, cy of one camera from an ETH3D/COLMAP cameras.txt (PINHOLE model)."""
    for l in Path(path).read_text().splitlines():
        f = l.split()
        if f and not l.startswith("#") and int(f[0]) == cam:
            assert f[1] == "PINHOLE", f[1]
            return [float(x) for x in f[4:8]]
    raise KeyError(cam)


def umeyama(src, dst):
    """s, R, t minimising |dst - (s R src + t)|^2."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    U, S, Vt = np.linalg.svd(xd.T @ xs / len(src))
    D = np.eye(3)
    if np.linalg.det(U @ Vt) < 0:
        D[2, 2] = -1
    R = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / xs.var(0).sum()
    return s, R, mu_d - s * R @ mu_s


def score(pred_c2w, gt_c2w):
    s, R, t = umeyama(pred_c2w[:, :3, 3], gt_c2w[:, :3, 3])
    aligned = (s * (R @ pred_c2w[:, :3, 3].T)).T + t
    err = np.linalg.norm(aligned - gt_c2w[:, :3, 3], axis=1)
    rot = [np.degrees(np.arccos(np.clip((np.trace(g[:3, :3].T @ R @ p[:3, :3]) - 1) / 2, -1, 1)))
           for p, g in zip(pred_c2w, gt_c2w)]
    path = float(np.linalg.norm(np.diff(gt_c2w[:, :3, 3], axis=0), axis=1).sum())
    return {"center_err_median_m": float(np.median(err)), "center_err_rmse_m": float(np.sqrt((err ** 2).mean())),
            "center_err_p90_m": float(np.percentile(err, 90)), "sim3_scale": float(s), "scale_error": float(abs(s - 1)),
            "rot_err_median_deg": float(np.median(rot)), "gt_path_length_m": path}, aligned


def selftest():
    rng = np.random.default_rng(0)
    from scipy.spatial.transform import Rotation
    gt = np.stack([np.eye(4)] * 20)
    gt[:, :3, 3] = rng.normal(size=(20, 3)) * 3
    gt[:, :3, :3] = Rotation.random(20, random_state=1).as_matrix()
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = Rotation.random(random_state=2).as_matrix(), [1, 2, 3]
    pred = np.einsum("ij,njk->nik", np.linalg.inv(T), gt)
    pred[:, :3, 3] /= 1.25  # predicted metres too small by 1.25
    m, _ = score(pred, gt)
    assert abs(m["sim3_scale"] - 1.25) < 1e-6 and m["center_err_median_m"] < 1e-6 and m["rot_err_median_deg"] < 1e-4, m
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene")
    ap.add_argument("out")
    ap.add_argument("--max_views", type=int, default=150)
    ap.add_argument("--commit", default="")
    ap.add_argument("--intrinsics", action="store_true", help="pass the camera's ETH3D intrinsics to MapAnything")
    a = ap.parse_args()
    os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
    import torch
    from mapanything.models import MapAnything
    from mapanything.utils.image import load_images
    scene, out = Path(a.scene), Path(a.out)
    (out / "evidence").mkdir(parents=True, exist_ok=True)
    gt = read_images_txt(scene / "rig_calibration_undistorted" / "images.txt")
    cam = min(c for c, _ in gt.values())
    names = sorted(n for n, (c, _) in gt.items() if c == cam)
    stride = int(np.ceil(len(names) / a.max_views))
    names = names[::stride]
    paths = [str(scene / "images" / n) for n in names]
    model = MapAnything.from_pretrained("facebook/map-anything-apache").to("cuda").eval()
    if a.intrinsics:
        from PIL import Image
        from mapanything.utils.image import preprocess_inputs
        fx, fy, cx, cy = read_pinhole(scene / "rig_calibration_undistorted" / "cameras.txt", cam)
        K = torch.tensor([[fx, 0, cx], [0, fy, cy], [0, 0, 1]], dtype=torch.float32)
        views = preprocess_inputs([{"img": torch.from_numpy(np.array(Image.open(p).convert("RGB"))), "intrinsics": K}
                                   for p in paths])
    else:
        views = load_images(paths)
    torch.cuda.reset_peak_memory_stats()
    with torch.no_grad():
        preds = model.infer(views, memory_efficient_inference=True, use_amp=True, amp_dtype="bf16",
                            apply_mask=True, mask_edges=True, apply_confidence_mask=False)
    pred = np.stack([p["camera_poses"][0].float().cpu().numpy() for p in preds])
    gtm = np.stack([gt[n][1] for n in names])
    m, aligned = score(pred, gtm)
    m.update({"run_id": out.name, "script": "sim/rnd/mapanything/ma_poses.py", "commit": a.commit,
              "scene": "eth3d_delivery_area_rig", "split": f"rig camera {cam}, every {stride} frame(s)",
              "n_trials": 1, "seeds": [0], "n_views": len(names), "camera_id": cam, "stride": stride,
              "peak_vram_gb": torch.cuda.max_memory_allocated() / 2 ** 30,
              "gpu": torch.cuda.get_device_name(0), "model": "facebook/map-anything-apache",
              "inputs": "images + intrinsics" if a.intrinsics else "images only"})
    json.dump(m, open(out / "metrics.json", "w"), indent=1)
    np.savez(out / "poses.npz", names=np.array(names), pred_c2w=pred, gt_c2w=gtm, aligned_centres=aligned)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    g = gtm[:, :3, 3]
    ax = int(np.argmin(g.std(0)))  # drop the axis with the least spread for a top-down view
    k = [i for i in range(3) if i != ax]
    plt.figure(figsize=(7, 6))
    plt.plot(g[:, k[0]], g[:, k[1]], "k.-", ms=3, label="ETH3D rig poses")
    plt.plot(aligned[:, k[0]], aligned[:, k[1]], "r.-", ms=3, alpha=0.7, label="MapAnything, Sim3-aligned")
    plt.axis("equal")
    plt.legend()
    plt.title(f"median centre error {m['center_err_median_m']:.3f} m, Sim3 scale {m['sim3_scale']:.3f}")
    plt.savefig(out / "evidence" / "trajectory.png", dpi=110, bbox_inches="tight")
    print(json.dumps(m, indent=1))


if __name__ == "__main__":
    import sys
    selftest() if sys.argv[1:] == ["selftest"] else main()
