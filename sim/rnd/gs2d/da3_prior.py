"""Depth Anything 3 Metric-Large (Apache-2.0) depth for every image of a scene, saved for the 2DGS trainer's --prior_dir.

  python da3_prior.py IMAGE_DIR OUT_DIR       (own venv: depth_anything_3 pins numpy<2, gsplat needs numpy 2)

One image per inference call (monocular), the model's raw output saved as OUT_DIR/<stem>.npz (key depth, float16, at the
model's processing resolution). The trainer resizes it to the training resolution and fits its scale to each view's SfM
points, exactly as for MoGe-2, so DA3's focal/300 metric factor is not needed.
"""
import sys
from pathlib import Path

import numpy as np
import torch
from depth_anything_3.api import DepthAnything3

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
dev = "cuda" if torch.cuda.is_available() else "cpu"  # CPU is fine for 44 images; keeps the shared GPU lock short
model = DepthAnything3.from_pretrained("depth-anything/DA3METRIC-LARGE").to(dev).eval()
files = sorted(p for p in src.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
for p in files:
    with torch.no_grad():
        pred = model.inference([str(p)])
    d = np.asarray(pred.depth[0], dtype=np.float32)
    np.savez(out / f"{p.stem}.npz", depth=d.astype(np.float16))
    print(p.name, d.shape, float(np.median(d)), flush=True)
print("DA3_DONE", len(files))
