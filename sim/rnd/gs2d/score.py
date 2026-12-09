"""Metrics for an rnd 2DGS run on delivery_area: geometry from the ETH3D evaluator, appearance from the sealed scorer.

  python score.py WORK CARD_DIR_NAME COMPARE_EVAL_DIR

Geometry: ETH3D multi-view evaluator output (WORK/eval_mesh_points.txt, tolerances 0.02 and 0.05) on the TSDF mesh
vertices. Appearance: scores() imported unchanged from sim/sunny-scene-recon/colab/compare_eval.py (sealed), on the
6 held-out views (gsplat test_every=8), mask = rendered alpha > 0.5. Also copies gsplat's own val stats.
Writes WORK/metrics.json and WORK/evidence/heldout_sheet.jpg (real | render | median depth for each held-out view).
"""
import glob
import json
import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

work, run_id, ce_dir = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
sys.path.insert(0, ce_dir)
from compare_eval import eth3d, scores  # sealed  # noqa: E402
import torch  # noqa: E402
from torchmetrics.image import LearnedPerceptualImagePatchSimilarity, StructuralSimilarityIndexMeasure  # noqa: E402

m = {"ssim": StructuralSimilarityIndexMeasure(data_range=1.0).cuda(),
     "lpips": LearnedPerceptualImagePatchSimilarity(net_type="alex", normalize=True).cuda()}
rows, tiles = [], []
n = len(glob.glob(str(work / "heldout" / "real_*.png")))
for i in range(n):
    gt = cv2.cvtColor(cv2.imread(str(work / "heldout" / f"real_{i}.png")), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    pr = cv2.cvtColor(cv2.imread(str(work / "heldout" / f"render_{i}.png")), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    a = np.load(work / "heldout" / f"alpha_{i}.npy")
    rows.append(scores(pr, gt, a > 0.5, m))
    med = np.load(work / "heldout" / f"median_{i}.npy").astype(np.float32)
    dv = np.clip(med / 12.0, 0, 1)  # 0 to 12 m
    dcol = cv2.cvtColor(cv2.applyColorMap((dv * 255).astype(np.uint8), cv2.COLORMAP_TURBO), cv2.COLOR_BGR2RGB)
    dcol[a < 0.5] = 0
    tiles.append(np.concatenate([(gt * 255).astype(np.uint8), (pr * 255).astype(np.uint8), dcol], 1))
ev = work / "evidence"
ev.mkdir(exist_ok=True)
tiles = [cv2.resize(t, None, fx=900 / t.shape[1], fy=900 / t.shape[1]) for t in tiles]  # card 20: terrace views differ by a few pixels in width
w0 = min(t.shape[1] for t in tiles)
sheet = np.concatenate([t[:, :w0] for t in tiles], 0)
cv2.imwrite(str(ev / "heldout_sheet.jpg"), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])

g = eth3d(work / "eval_mesh_points.txt")  # tolerances 0.02, 0.05
stats = sorted(glob.glob(str(work / "stats" / "val_step*.json")))
own = json.load(open(stats[-1])) if stats else {}
sc = json.load(open(work / "depth_selfcheck.json"))
prior = json.load(open(work / "prior_check.json")) if (work / "prior_check.json").exists() else None
mean = lambda k: float(np.mean([r[k] for r in rows]))
out = {"run_id": run_id, "script": "sim/rnd/gs2d/score.py", "scene": "eth3d_" + os.environ.get("SCENE", "delivery_area"),
       "split": "gsplat test_every=8: 38 train, 6 held-out" if os.environ.get("SCENE", "delivery_area") == "delivery_area" else f"gsplat test_every=8: {n} held-out", "n_trials": n, "seeds": [0],
       "commit": os.environ.get("RND_COMMIT", ""),
       "f1_2cm": g["f1"][0], "f1_5cm": g["f1"][1], "accuracy_2cm": g["accuracy"][0], "accuracy_5cm": g["accuracy"][1],
       "completeness_2cm": g["completeness"][0], "completeness_5cm": g["completeness"][1],
       "psnr": mean("psnr"), "psnr_hit": mean("psnr_hit"), "ssim": mean("ssim"), "lpips_alex": mean("lpips"),
       "coverage": mean("coverage"), "per_view": rows,
       "gsplat_val": {k: own.get(k) for k in ("psnr", "ssim", "lpips", "num_GS", "ellipse_time")},
       "depth_selfcheck": sc, "prior_check": prior,
       "train_seconds": float(open(work / "train_seconds.txt").read()) if (work / "train_seconds.txt").exists() else None,
       "gpu": subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True,
                             text=True).stdout.strip()}
json.dump(out, open(work / "metrics.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if not isinstance(v, (list, dict))}, indent=1))
