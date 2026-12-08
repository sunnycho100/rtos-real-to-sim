"""Render gap (milestone R2): the same held-out photos scored against 3DGRUT's own render and the Isaac Sim render.

    python heldout_gap.py HELDOUT_DIR ISAAC_DIR OUT_DIR METRICS.json     (3dgrut venv: torch, torchmetrics, cuda)
    python heldout_gap.py                                                 self-check (numpy only)

HELDOUT_DIR is grut_heldout.py output (real_<i>.png, render_<i>.png), ISAAC_DIR is isaac_heldout.py output
(isaac_<i>.png). Both renders are scored against the same photo by compare_eval.scores (sealed: torchmetrics LPIPS
AlexNet normalize=True, SSIM data_range 1). Also reports, per view, the Isaac image's shift against the native render
(phase correlation, pixels; a camera or intrinsics mismatch shows here, not a look difference) and the per-channel
mean ratio Isaac over native (an exposure or tone mapping difference shows here). Writes OUT_DIR/gap_sheet.jpg
(real | native | Isaac per row) and METRICS.json.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def shift_px(a, b):
    """(dy, dx) that best aligns grey image b to a, by phase correlation (integer pixels)."""
    ga, gb = a.mean(-1), b.mean(-1)
    F = np.fft.fft2(ga - ga.mean()) * np.conj(np.fft.fft2(gb - gb.mean()))
    r = np.fft.ifft2(F / (np.abs(F) + 1e-9)).real
    dy, dx = np.unravel_index(np.argmax(r), r.shape)
    h, w = r.shape
    return int(dy - h if dy > h // 2 else dy), int(dx - w if dx > w // 2 else dx)


def main():
    import compare_eval  # sealed scorer
    from torchmetrics.image import StructuralSimilarityIndexMeasure
    from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity
    hd, idir, out, mpath = sys.argv[1:5]
    os.makedirs(out, exist_ok=True)
    metrics = {"ssim": StructuralSimilarityIndexMeasure(data_range=1.0).cuda(),
               "lpips": LearnedPerceptualImagePatchSimilarity(net_type="alex", normalize=True).cuda()}
    idx = sorted(int(f[6:-4]) for f in os.listdir(idir) if f.startswith("isaac_") and f.endswith(".png"))
    rows, sheet = [], []
    for i in idx:
        load = lambda p: np.asarray(Image.open(p).convert("RGB"), np.float32) / 255.0
        real, nat, isa = load(f"{hd}/real_{i}.png"), load(f"{hd}/render_{i}.png"), load(f"{idir}/isaac_{i}.png")
        assert real.shape == nat.shape == isa.shape, (real.shape, nat.shape, isa.shape)
        ones = np.ones(real.shape[:2], bool)
        sn, si = compare_eval.scores(nat, real, ones, metrics), compare_eval.scores(isa, real, ones, metrics)
        dy, dx = shift_px(nat, isa)
        ratio = (isa.reshape(-1, 3).mean(0) / np.maximum(nat.reshape(-1, 3).mean(0), 1e-6)).round(3).tolist()
        rows.append({"view": i, "native": sn, "isaac": si, "isaac_shift_px": [dy, dx], "isaac_over_native_mean_rgb": ratio})
        print(json.dumps(rows[-1]), flush=True)
        small = lambda x: np.asarray(Image.fromarray((x * 255).astype(np.uint8)).resize((x.shape[1] // 3, x.shape[0] // 3)))
        sheet.append(np.concatenate([small(real), small(nat), small(isa)], 1))
    Image.fromarray(np.concatenate(sheet, 0)).save(os.path.join(out, "gap_sheet.jpg"), quality=90)
    mean = lambda side, k: float(np.mean([r[side][k] for r in rows]))
    m = {"lpips_alex_native": round(mean("native", "lpips"), 4), "lpips_alex_isaac": round(mean("isaac", "lpips"), 4),
         "psnr_native": round(mean("native", "psnr"), 3), "psnr_isaac": round(mean("isaac", "psnr"), 3),
         "ssim_native": round(mean("native", "ssim"), 4), "ssim_isaac": round(mean("isaac", "ssim"), 4),
         "isaac_max_shift_px": int(max(max(abs(a) for a in r["isaac_shift_px"]) for r in rows)),
         "n_views": len(rows)}
    m["lpips_gap_isaac_minus_native"] = round(m["lpips_alex_isaac"] - m["lpips_alex_native"], 4)
    json.dump({**m, "views": rows}, open(os.path.join(out, "gap.json"), "w"), indent=1)
    json.dump(m, open(mpath, "w"), indent=1)
    print(json.dumps(m))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        rng = np.random.default_rng(0)
        a = rng.random((120, 160, 3))
        b = np.roll(a, (5, -7), (0, 1))
        assert shift_px(b, a) == (5, -7), shift_px(b, a)
        assert shift_px(a, a) == (0, 0)
        print("ok")
    else:
        main()
