"""Card 27 diagnostic: Isaac's render of cap3m.usdz against 3DGRUT's render of the same Gaussians, per held-out view:
raw PSNR, PSNR after a per-channel cubic tone fit (Isaac -> 3DGRUT, fitted per view), and the best shift within 8 px.
Run from ~/recon/run with any python that has numpy and PIL:  python isaac_vs_grut.py  -> c27/isaac_vs_grut.json"""
import json
import numpy as np
from PIL import Image

L = lambda p: np.asarray(Image.open(p).convert("RGB"), np.float64) / 255
ps = lambda a, b: -10 * np.log10(((a - b) ** 2).mean())
out = []
for i in range(6):
    g, s = L(f"r5_cap3m/heldout/render_{i}.png"), L(f"c27/isaac_r/ldr_{i}.png")
    f = np.stack([np.polyval(np.polyfit(s[..., c].ravel()[::7], g[..., c].ravel()[::7], 3), s[..., c]) for c in range(3)], -1)
    best = max((ps(f[8 + dy:-8 + dy or None, 8 + dx:-8 + dx or None], g[8:-8, 8:-8]), dy, dx)
               for dy in range(-8, 9, 2) for dx in range(-8, 9, 2))
    out.append({"view": i, "isaac_vs_grut_psnr": round(ps(s, g), 2), "after_tone_fit": round(ps(f, g), 2), "best_shift": best[1:],
                "after_shift": round(best[0], 2), "mean_isaac": round(s.mean(), 3), "mean_grut": round(g.mean(), 3)})
    print(out[-1])
json.dump(out, open("c27/isaac_vs_grut.json", "w"), indent=1)
