"""Card 32: scale drift of a single-camera SfM solve of a walked sequence against ground-truth poses (CPU).

    python scale_drift.py GT_IMAGES.txt SOLVED_IMAGES.txt CAM_SUBSTR OUT.json
    python scale_drift.py --selftest

Frames are matched by image name (CAM_SUBSTR, e.g. cam4, picks one rig camera from the ground truth). Camera centres
of the solve are aligned to the ground truth by one similarity (Umeyama) for the global scale and ATE. The walk is cut
into thirds by ground-truth arc length; each third gets its own similarity fit, and the local scales' spread
(max minus min over mean) is the drift. Noise null: sigma per axis from the RMS residual of the per-third fits,
then the same spread on ground truth plus normal noise of that sigma, N_NULL times; its 95th percentile is the
floor a scene must clear. Reported only: per third, the distance between the mean centres of its first and last
10 frames, ground truth over solved after the global scale, and that ratio's spread.
"""
import json
import sys

import numpy as np


def q2R(w, x, y, z):
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def centres(path, sub=""):
    """{image name: camera centre} from a COLMAP images.txt (every other non-comment line is a pose)."""
    out = {}
    lines = [l for l in open(path) if not l.startswith("#")]
    for l in lines[::2]:
        p = l.split()
        if len(p) < 10 or sub not in p[9]:
            continue
        q, t = list(map(float, p[1:5])), np.array(list(map(float, p[5:8])))
        out[p[9].split("/")[-1]] = -q2R(*q).T @ t
    return out


def umeyama(src, dst):
    """Scale s, rotation R, translation t with dst ~ s R src + t."""
    ms, md = src.mean(0), dst.mean(0)
    a, b = src - ms, dst - md
    U, S, Vt = np.linalg.svd(b.T @ a / len(src))
    D = np.eye(3)
    D[2, 2] = np.sign(np.linalg.det(U @ Vt))
    R = U @ D @ Vt
    s = float(np.trace(np.diag(S) @ D) / (a ** 2).sum(1).mean())
    return s, R, md - s * R @ ms


N_NULL = 1000


def drift(gt, sol, n_seg=3, null=True):
    names = sorted(set(gt) & set(sol))  # rig image names are timestamps: sorted = walk order
    assert len({len(n) for n in names}) == 1, "names differ in length: sorting is not time order"
    G, P = np.array([gt[n] for n in names]), np.array([sol[n] for n in names])
    s, R, t = umeyama(P, G)
    err = np.linalg.norm(s * P @ R.T + t - G, axis=1)
    ate, med = float(np.sqrt((err ** 2).mean())), float(np.median(err))
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=1))]
    seg = np.minimum((arc / arc[-1] * n_seg).astype(int), n_seg - 1)
    local, ends, res = [], [], []
    for k in range(n_seg):
        i = np.where(seg == k)[0]
        sk, Rk, tk = umeyama(P[i], G[i])
        local.append(sk / s)
        res.append(sk * P[i] @ Rk.T + tk - G[i])
        a, b = G[i[:10]].mean(0) - G[i[-10:]].mean(0), s * (P[i[:10]].mean(0) - P[i[-10:]].mean(0))
        ends.append({"gt_m": round(float(np.linalg.norm(a)), 4), "ratio": float(np.linalg.norm(a) / np.linalg.norm(b))})
    spread = lambda x: float((max(x) - min(x)) / np.mean(x))
    sigma = float(np.sqrt((np.concatenate(res) ** 2).sum(1).mean() / 3))  # per axis
    out = {"n_matched": len(names), "path_m": round(float(arc[-1]), 3), "global_scale": s, "ate_m": ate, "median_err_m": med,
           "local_scales": local, "local_scale_spread": spread(local), "sigma_m": sigma,
           "ends": ends, "end_ratio_spread": spread([e["ratio"] for e in ends])}
    if null:
        rng = np.random.default_rng(0)
        g = dict(zip(names, G))
        nl = [drift(g, {n: c + rng.normal(0, sigma, 3) for n, c in g.items()}, n_seg, False)["local_scale_spread"]
              for _ in range(N_NULL)]
        out["null_p50"], out["null_p95"] = float(np.percentile(nl, 50)), float(np.percentile(nl, 95))
    return out


def selftest():
    rng = np.random.default_rng(0)
    u = np.linspace(0, 10, 200)
    G = np.c_[u, 0.3 * np.sin(u), np.zeros_like(u)]
    gt = {f"{i:04d}.png": g for i, g in enumerate(G)}
    R = q2R(*(np.array([0.9, 0.1, 0.3, 0.2]) / np.linalg.norm([0.9, 0.1, 0.3, 0.2])))
    sol = {k: 0.37 * R @ g + 5 for k, g in gt.items()}  # one similarity: no drift
    r = drift(gt, sol, null=False)
    assert abs(r["global_scale"] - 1 / 0.37) < 1e-6 and r["local_scale_spread"] < 1e-9 and r["ate_m"] < 1e-9, r
    w = 1 + 0.01 * (u / 10)  # scale grows 1 percent along the walk: the integral of the local scale
    Gd = np.c_[np.r_[0, np.cumsum(np.diff(u) * w[1:])], 0.3 * np.sin(u), np.zeros_like(u)]
    r = drift(gt, {k: g for k, g in zip(gt, Gd)})
    assert 0.004 < r["local_scale_spread"] < 0.01 and r["local_scale_spread"] > r["null_p95"], r
    noisy = {k: g + rng.normal(0, 0.005, 3) for k, g in gt.items()}  # 5 mm centre noise, no drift
    r = drift(gt, noisy)
    assert abs(r["sigma_m"] - 0.005) < 0.001 and r["null_p95"] > 0.0005, r  # sigma recovered, null widens
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    else:
        gt_path, sol_path, sub, out = sys.argv[1:5]
        r = drift(centres(gt_path, sub), centres(sol_path))
        r["n_gt"] = len(centres(gt_path, sub))
        json.dump(r, open(out, "w"), indent=1)
        print(json.dumps({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items() if k not in ("ends", "local_scales")}))
