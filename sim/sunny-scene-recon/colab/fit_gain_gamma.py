"""Card 26 oracle arm: one global gain * x**gamma from a render folder's render_<i>.png to real_<i>.png (all views
pooled, 400k random pixels, least squares in [0, 1]). Fitted on the held-out photos themselves, so it is an upper bound
for any 2-parameter static tone map, not a deployable one.  Usage: fit_gain_gamma.py DIR  -> prints GAIN,GAMMA."""
import glob, os, sys
import numpy as np
from PIL import Image
from scipy.optimize import least_squares


def fit(x, y):
    r = least_squares(lambda p: p[0] * np.clip(x, 1e-6, None) ** p[1] - y, [1.0, 1.0], bounds=([0.05, 0.1], [20.0, 5.0]))
    return r.x


def main(d):
    rng, xs, ys = np.random.default_rng(0), [], []
    for f in sorted(glob.glob(os.path.join(d, "render_*.png"))):
        x = np.asarray(Image.open(f), np.float64).reshape(-1) / 255
        y = np.asarray(Image.open(f.replace("render_", "real_")), np.float64).reshape(-1) / 255
        i = rng.choice(x.size, 400000 // 6, replace=False); xs.append(x[i]); ys.append(y[i])
    g, gamma = fit(np.concatenate(xs), np.concatenate(ys))
    print(f"{g:.4f},{gamma:.4f}")


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:  # self-check: recovers a known curve
        x = np.random.default_rng(1).uniform(0.01, 1, 50000); g, gamma = fit(x, 1.7 * x ** 0.6)
        assert abs(g - 1.7) < 1e-3 and abs(gamma - 0.6) < 1e-3, (g, gamma); print("ok", round(g, 4), round(gamma, 4))
    else:
        main(sys.argv[1])
