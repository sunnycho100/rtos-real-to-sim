# Noise floor for the positive control, and a pixel-level fit of the product against 3DGRUT's ISP-off and PPISP renders
# with a radial residual (the trained vignetting should show if the graph runs).
import numpy as np, json, os
from PIL import Image
R = os.path.expanduser('~/recon/run/')
L = lambda p: np.asarray(Image.open(R + p).convert('RGB'), dtype=np.float64)
ps = lambda a, b: 10 * np.log10(255**2 / np.mean((a - b)**2))
out = {}
a0, c0, p0 = L('c34/isaac/authored_0.png'), L('c34/isaac/card31_0.png'), L('c34/isaac/posctl_0.png')
out['floor_authored_vs_card31_view0'] = round(float(np.abs(a0 - c0).mean()), 3)
out['floor_frac_gt2'] = round(float((np.abs(a0 - c0) > 2).mean()), 4)
out['posctl_vs_authored'] = round(float(np.abs(p0 - a0).mean()), 3)
out['posctl_vs_card31'] = round(float(np.abs(p0 - c0).mean()), 3)
G = np.arange(0.3, 4.001, 0.02)
for i in range(6):
    a = L(f'c34/isaac/authored_{i}.png')
    mask = a.max(2) < 250  # unclipped pixels only
    row = {}
    for ref in ('off', 'on'):
        r = L(f'r5_ppisp_off/cap3m_ppisp/{ref}/render_{i}.png')
        rn = np.clip(r / 255, 1e-4, 1)
        best = max((ps(a[mask], 255 * rn[mask]**g), g) for g in G)
        g = best[1]; fit = 255 * rn**g
        h, w = a.shape[:2]; yy, xx = np.mgrid[:h, :w]
        rad = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)) / np.sqrt(2)
        res = (a - fit).mean(2)
        bins = [float(res[mask & (rad >= lo) & (rad < lo + 0.2)].mean()) for lo in (0, 0.2, 0.4, 0.6, 0.8)]
        row[ref] = dict(power=round(g, 2), psnr_unclipped=round(best[0], 2), radial_residual_by_fifth=[round(b, 2) for b in bins])
    out[i] = row
print(json.dumps(out, indent=1))
