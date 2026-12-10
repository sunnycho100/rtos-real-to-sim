# Isaac's product against 3DGRUT's ISP-off render (raw radiance clipped to 1, no encode): does the sRGB encode of Isaac's
# value give the radiance back, against a plain power 1/2.2? Unclipped pixels only.
import numpy as np, json, os
from PIL import Image
R = os.path.expanduser('~/recon/run/')
L = lambda p: np.asarray(Image.open(R + p).convert('RGB'), dtype=np.float64) / 255
ps = lambda a, b: float(10 * np.log10(1 / np.mean((a - b)**2)))
enc = lambda x: np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)
out = {}
for i in range(6):
    a, off = L(f'c34/isaac/authored_{i}.png'), L(f'r5_ppisp_off/cap3m_ppisp/off/render_{i}.png')
    m = (a.max(2) < 250 / 255) & (off.max(2) < 250 / 255)
    out[i] = {"psnr_srgb_encode": round(ps(enc(a)[m], off[m]), 2), "psnr_power_1_over_2.2": round(ps(a[m] ** (1 / 2.2), off[m]), 2),
              "psnr_raw": round(ps(a[m], off[m]), 2)}
print(json.dumps(out))
