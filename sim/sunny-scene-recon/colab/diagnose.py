"""Scout's diagnose.py, copied unchanged from div/scout docs/research/scout/isaac_residual/ (card 31 uses phase_shift).

Split an Isaac-vs-3DGRUT render residual into sub-pixel shift, softening, noise and gain (CPU, no GPU).

    python diagnose.py ISAAC.png GRUT.png [ISAAC.png GRUT.png ...]   per pair and mean
    python diagnose.py --selftest IMAGE                                recovers known degradations of IMAGE

Per pair (same view, same size, both 8-bit sRGB):
  shift_px     sub-pixel offset of Isaac against 3DGRUT (phase correlation, parabolic peak), x and y
  hf_ratio     Isaac's power over 3DGRUT's in three radial bands (fraction of Nyquist 0.25-0.5, 0.5-0.75, 0.75-1.0):
               under 1 at high frequency means Isaac is softer (upscaling, AA), over 1 means added noise or aliasing
  gain         per-channel least-squares gain Isaac -> 3DGRUT
  psnr, lpips  raw; after undoing the shift; after shift and gain (LPIPS alex, normalize=True, as compare_eval)
Card 28's target residual on training views: PSNR 34.71, LPIPS 0.0282.
"""
import json
import sys

import numpy as np
import torch
from PIL import Image

torch.set_grad_enabled(False)
_net = None


def lp(a, b):
    global _net
    if _net is None:
        import lpips
        _net = lpips.LPIPS(net="alex", verbose=False)
    ta, tb = (torch.from_numpy(np.ascontiguousarray(x)).permute(2, 0, 1)[None].float() * 2 - 1 for x in (a, b))
    return float(_net(ta, tb))


def psnr(a, b):
    return float(-10 * np.log10(((a - b) ** 2).mean()))


def gray(x):
    return x @ np.array([0.299, 0.587, 0.114], np.float32)


def phase_shift(a, b, up=100):
    """(dx, dy) such that a(p) ~ b(p - d): phase correlation, refined by an upsampled matrix DFT (Guizar-Sicairos 2008)."""
    ga, gb = gray(a), gray(b)
    win = np.outer(np.hanning(ga.shape[0]), np.hanning(ga.shape[1]))
    R = np.fft.fft2((ga - ga.mean()) * win) * np.conj(np.fft.fft2((gb - gb.mean()) * win))
    R /= np.abs(R) + 1e-12
    r = np.real(np.fft.ifft2(R))
    h, w = r.shape
    iy, ix = np.unravel_index(np.argmax(r), r.shape)
    d0 = np.array([(ix + w / 2) % w - w / 2, (iy + h / 2) % h - h / 2], float)
    g = np.arange(-1.5, 1.5 + 1e-9, 1.0 / up)
    Ex = np.exp(2j * np.pi * np.outer(d0[0] + g, np.fft.fftfreq(w)))
    Ey = np.exp(2j * np.pi * np.outer(d0[1] + g, np.fft.fftfreq(h)))
    c = np.real(Ey @ R @ Ex.T)
    jy, jx = np.unravel_index(np.argmax(c), c.shape)
    return float(d0[0] + g[jx]), float(d0[1] + g[jy])


def move(x, dx, dy):
    """Return x moved by (dx, dy) pixels with a Fourier shift (no resampling blur): out(p) = x(p - d)."""
    h, w = x.shape[:2]
    ph = np.exp(-2j * np.pi * (np.fft.fftfreq(h)[:, None] * dy + np.fft.fftfreq(w)[None, :] * dx))
    return np.stack([np.real(np.fft.ifft2(np.fft.fft2(x[..., k]) * ph)) for k in range(3)], -1).astype(np.float32)


def bands(a, b):
    ga, gb = gray(a), gray(b)
    h, w = ga.shape
    fy, fx = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing="ij")
    rad = np.sqrt(fx ** 2 + fy ** 2) / 0.5
    Pa, Pb = np.abs(np.fft.fft2(ga - ga.mean())) ** 2, np.abs(np.fft.fft2(gb - gb.mean())) ** 2
    return [float(Pa[(rad >= lo) & (rad < hi)].sum() / Pb[(rad >= lo) & (rad < hi)].sum())
            for lo, hi in ((0.25, 0.5), (0.5, 0.75), (0.75, 1.0))]


def diagnose(isaac, grut, m=16):
    dx, dy = phase_shift(isaac, grut)
    back = np.clip(move(isaac, -dx, -dy), 0, 1)
    c = (slice(m, -m), slice(m, -m))  # drop the border the Fourier shift wraps
    gain = [float((back[c][..., k] * grut[c][..., k]).sum() / (back[c][..., k] ** 2).sum()) for k in range(3)]
    fixed = np.clip(back * np.array(gain, np.float32), 0, 1)
    return {"shift_px": [round(dx, 3), round(dy, 3)], "hf_ratio": [round(x, 3) for x in bands(isaac, grut)],
            "gain": [round(g, 4) for g in gain],
            "raw": [round(psnr(isaac[c], grut[c]), 2), round(lp(isaac[c], grut[c]), 4)],
            "shift_undone": [round(psnr(back[c], grut[c]), 2), round(lp(back[c], grut[c]), 4)],
            "shift_gain_undone": [round(psnr(fixed[c], grut[c]), 2), round(lp(fixed[c], grut[c]), 4)]}


def load(p):
    return np.asarray(Image.open(p).convert("RGB")).astype(np.float32) / 255


def selftest(path):
    import signature as S  # the degradations of signature.py
    x = load(path)
    if x.shape[1] > 3000:  # a side-by-side: take the right (render) half
        x = x[:, x.shape[1] // 2:]
    rng = np.random.default_rng(0)
    cases = {"none": x, "shift_+0.5_-0.5": np.clip(move(x, 0.5, -0.5), 0, 1), "shift_+0.25_0": np.clip(move(x, 0.25, 0.0), 0, 1),
             "upscale_from_0.5": S.resample(x, 0.5), "shift_0.5_and_upscale_0.667": S.resample(np.clip(move(x, 0.5, 0.5), 0, 1), 0.667), "upscale_from_0.667": S.resample(x, 0.667),
             "noise_2of255": np.clip(x + rng.normal(0, 2 / 255, x.shape).astype(np.float32), 0, 1),
             "gain_0.97": np.clip(x * 0.97, 0, 1)}
    for k, y in cases.items():
        print(k, json.dumps(diagnose(y, x)), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "--selftest":
        sys.argv = sys.argv[:1] + sys.argv[2:]
        selftest(sys.argv[1])
    else:
        rows = [diagnose(load(a), load(b)) for a, b in zip(sys.argv[1::2], sys.argv[2::2])]
        for a, r in zip(sys.argv[1::2], rows):
            print(a, json.dumps(r))
        keys = ("raw", "shift_undone", "shift_gain_undone")
        print("mean", json.dumps({k: [round(float(np.mean([r[k][i] for r in rows])), 4) for i in (0, 1)] for k in keys}))
