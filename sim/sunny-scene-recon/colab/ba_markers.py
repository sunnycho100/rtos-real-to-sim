"""Card 39: bundle adjustment with taped marker distances as constraints (CPU, scipy).

    python ba_markers.py --selftest

ba(cams, pts, markers, used, ...) refines camera rotations and centres, the solve's 3D points and the marker
centres together. Residuals: point reprojection over SIGMA_PX (intrinsics fixed), marker reprojection over
SIGMA_MARK_PX, and for every constraining length (|Ma - Mb| - taped) over SIGMA_TAPE_M. The first camera (sorted
name) is held fixed; the distances fix the scale. With used=[] a single term holds the distance between the first
and last camera at its start value instead (arm B0, no marker distances). Jacobian by grouped finite differences
on its sparsity pattern.
"""
import numpy as np
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix

SIGMA_PX, SIGMA_MARK_PX, SIGMA_TAPE_M = 1.0, 0.5, 0.0005


def rodrigues(w):
    """Rotation matrices from rotation vectors, shape (n, 3) to (n, 3, 3)."""
    th = np.linalg.norm(w, axis=1)[:, None, None]
    k = w / np.maximum(th[:, :, 0], 1e-12)
    Kx = np.zeros((len(w), 3, 3))
    Kx[:, 0, 1], Kx[:, 0, 2], Kx[:, 1, 2] = -k[:, 2], k[:, 1], -k[:, 0]
    Kx -= Kx.transpose(0, 2, 1)
    return np.eye(3) + np.sin(th) * Kx + (1 - np.cos(th)) * Kx @ Kx


def read_points(model_dir, cams, max_points, rng, min_track=3):
    """Subsampled 3D points with their observations: (X (p,3), obs list of (camera name, point index, u, v))."""
    lines = [l for l in open(f"{model_dir}/images.txt") if not l.startswith("#")]
    by_id = {}
    for i in range(0, len(lines), 2):
        p = lines[i].split()
        if len(p) < 10:
            continue
        xy = lines[i + 1].split()
        by_id[p[0]] = (p[9].split("/")[-1], [(float(xy[k]), float(xy[k + 1])) for k in range(0, len(xy), 3)])
    rows = []
    for l in open(f"{model_dir}/points3D.txt"):
        p = l.split()
        if l.startswith("#") or len(p) < 8:
            continue
        tr = [(by_id[p[k]][0], by_id[p[k]][1][int(p[k + 1])]) for k in range(8, len(p), 2) if p[k] in by_id and by_id[p[k]][0] in cams]
        if len(tr) >= min_track:
            rows.append((np.array(list(map(float, p[1:4]))), tr))
    pick = rng.choice(len(rows), size=min(max_points, len(rows)), replace=False)
    X = np.array([rows[i][0] for i in pick])
    obs = [(n, j, u, v) for j, i in enumerate(pick) for n, (u, v) in rows[i][1]]
    return X, obs


def ba(cams, X, obs, markers, used, max_nfev=1000):
    """Returns (cams with refined R, t), refined points, refined marker centres {name: xyz}, solver info."""
    names = sorted(cams)
    ci = {n: i for i, n in enumerate(names)}
    nc, npt = len(names), len(X)
    mnames = sorted(markers["markers"])
    mi = {m: i for i, m in enumerate(mnames)}
    nm = len(mnames)
    R0 = np.array([cams[n]["R"] for n in names])
    C0 = np.array([-cams[n]["R"].T @ cams[n]["t"] for n in names])
    K = np.array([cams[n]["K"] for n in names])
    from marker_scale import triangulate
    M0 = np.array([triangulate(cams, markers["markers"][m]["obs"]) for m in mnames])
    oc = np.array([ci[o[0]] for o in obs]); op = np.array([o[1] for o in obs]); ouv = np.array([o[2:] for o in obs])
    mo = [(ci[n], mi[m], u, v) for m in mnames for n, (u, v) in markers["markers"][m]["obs"].items()]
    mc = np.array([o[0] for o in mo], dtype=int); mm = np.array([o[1] for o in mo], dtype=int)
    muv = np.array([o[2:] for o in mo]).reshape(-1, 2)  # empty when markers={} (arm B0_plain)
    L = [(mi[l["a"]], mi[l["b"]], l["taped_m"]) for l in used]
    hold = (0, nc - 1, float(np.linalg.norm(C0[-1] - C0[0]))) if not used else None
    nfree = nc - 1  # camera 0 fixed
    ncp = 6 * nfree

    def unpack(x):
        w = np.vstack([np.zeros(3), x[:ncp].reshape(nfree, 6)[:, :3]])
        C = np.vstack([C0[0], x[:ncp].reshape(nfree, 6)[:, 3:]])
        R = rodrigues(w) @ R0
        P = x[ncp:ncp + 3 * npt].reshape(npt, 3)
        M = x[ncp + 3 * npt:].reshape(nm, 3)
        return R, C, P, M

    def proj(R, C, Kc, Xw):
        xc = np.einsum("nij,nj->ni", R, Xw - C)
        uv = np.einsum("nij,nj->ni", Kc, xc)
        return uv[:, :2] / uv[:, 2:3]

    def resid(x):
        R, C, P, M = unpack(x)
        r = [((proj(R[oc], C[oc], K[oc], P[op]) - ouv) / SIGMA_PX).ravel(),
             ((proj(R[mc], C[mc], K[mc], M[mm]) - muv) / SIGMA_MARK_PX).ravel()]
        if L:
            r.append(np.array([(np.linalg.norm(M[a] - M[b]) - d) / SIGMA_TAPE_M for a, b, d in L]))
        else:
            r.append(np.array([(np.linalg.norm(C[hold[1]] - C[hold[0]]) - hold[2]) / SIGMA_TAPE_M]))
        return np.concatenate(r)

    nres = 2 * len(obs) + 2 * len(mo) + max(len(L), 1)
    S = lil_matrix((nres, ncp + 3 * npt + 3 * nm), dtype=int)
    camcols = lambda c: range(6 * (c - 1), 6 * c) if c > 0 else range(0)
    row = 0
    for c, p in zip(oc, op):
        for rr in (row, row + 1):
            for k in camcols(c):
                S[rr, k] = 1
            for k in range(ncp + 3 * p, ncp + 3 * p + 3):
                S[rr, k] = 1
        row += 2
    for c, m in zip(mc, mm):
        for rr in (row, row + 1):
            for k in camcols(c):
                S[rr, k] = 1
            for k in range(ncp + 3 * npt + 3 * m, ncp + 3 * npt + 3 * m + 3):
                S[rr, k] = 1
        row += 2
    if L:
        for a, b, _ in L:
            for m in (a, b):
                for k in range(ncp + 3 * npt + 3 * m, ncp + 3 * npt + 3 * m + 3):
                    S[row, k] = 1
            row += 1
    else:
        for c in (hold[0], hold[1]):
            for k in camcols(c):
                S[row, k] = 1
    x0 = np.concatenate([np.hstack([np.zeros((nfree, 3)), C0[1:]]).ravel(), X.ravel(), M0.ravel()])
    r0 = resid(x0)
    sol = least_squares(resid, x0, jac_sparsity=S.tocsr(), method="trf", x_scale="jac", max_nfev=max_nfev)
    R, C, P, M = unpack(sol.x)
    out = {n: dict(cams[n], R=R[i], t=-R[i] @ C[i]) for i, n in enumerate(names)}
    npx = 2 * len(obs)
    info = {"status": int(sol.status), "nfev": int(sol.nfev),
            "reproj_rms_px_start": float(np.sqrt((r0[:npx] ** 2).mean()) * SIGMA_PX),
            "reproj_rms_px_end": float(np.sqrt((sol.fun[:npx] ** 2).mean()) * SIGMA_PX),
            "tape_resid_max_m": float(np.abs(sol.fun[2 * len(obs) + 2 * len(mo):]).max() * SIGMA_TAPE_M) if L else None,
            "constraining_err_max": float(max(abs(d / np.linalg.norm(M[a] - M[b]) - 1) for a, b, d in L)) if L else None}
    return out, P, dict(zip(mnames, M)), info


def selftest():
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from marker_scale import centre
    rng = np.random.default_rng(0)
    K = np.array([[500.0, 0, 400], [0, 500, 300], [0, 0, 1]])
    R = np.array([[0.0, -1, 0], [0, 0, -1], [1, 0, 0]])
    u = np.linspace(0, 8, 41)
    G = np.c_[u, 0.2 * np.sin(u), np.zeros_like(u)]
    names = [f"{i:04d}.png" for i in range(len(u))]
    gt = {n: {"R": R, "t": -R @ c, "K": K, "wh": (800, 600)} for n, c in zip(names, G)}
    Xw = np.c_[rng.uniform(0, 10, 600), rng.uniform(-2, 2, 600), rng.uniform(-1.2, 1.5, 600)]

    def obs_of(X, maxd=4.0):
        o = {}
        for n, c in zip(names, G):
            xc = R @ (X - c)
            if xc[2] > 0.3 and np.linalg.norm(X - c) < maxd:
                uv = (K @ xc)[:2] / xc[2]
                if 0 <= uv[0] < 800 and 0 <= uv[1] < 600:
                    o[n] = (uv[0], uv[1])
        return o

    pts = [(X, obs_of(X)) for X in Xw]
    pts = [(X, o) for X, o in pts if len(o) >= 3]
    Xm = {chr(65 + i): np.array([x + 1.5, 0.3, -0.4]) for i, x in enumerate([0.3, 1.8, 2.3, 3.8, 4.3, 5.8, 6.0, 7.0])}
    mk = {"markers": {m: {"obs": obs_of(X, 2.5)} for m, X in Xm.items()},
          "lengths": [{"id": f"L{k + 1}", "a": chr(65 + 2 * k), "b": chr(66 + 2 * k),
                       "taped_m": float(np.linalg.norm(Xm[chr(66 + 2 * k)] - Xm[chr(65 + 2 * k)]))} for k in range(4)]}
    assert all(len(v["obs"]) >= 5 for v in mk["markers"].values())
    # start: the world stretched along the walk (1 percent per 4 m) at its mean scale (c39 starts B at U's uniform
    # scale), plus 1 cm noise on centres and 0.01 rad on every rotation but the fixed first camera's
    warp = lambda P: np.c_[P[:, 0] * (1 + 0.0025 * (P[:, 0] - 4)), P[:, 1:]]
    Cs = warp(G) + rng.normal(0, 0.01, G.shape)
    Rs = rodrigues(np.vstack([np.zeros(3), rng.normal(0, 0.01, (len(G) - 1, 3))])) @ R
    start = {n: {"R": r, "t": -r @ c, "K": K, "wh": (800, 600)} for n, r, c in zip(names, Rs, Cs)}
    X0 = warp(np.array([X for X, _ in pts]))
    obs = [(n, j, uv[0], uv[1]) for j, (_, o) in enumerate(pts) for n, uv in o.items()]
    used = [l for l in mk["lengths"] if l["id"] != "L3"]
    out, P, M, info = ba(start, X0, obs, mk, used)
    assert info["status"] > 0 and info["reproj_rms_px_end"] < 1e-3 and info["tape_resid_max_m"] < 1e-5, info
    held = mk["lengths"][2]
    r = held["taped_m"] / np.linalg.norm(M[held["b"]] - M[held["a"]])
    assert abs(r - 1) < 1e-4, r
    Cb = np.array([centre(out[n]) for n in names])
    assert np.abs(np.linalg.norm(Cb[-1] - Cb[0]) - np.linalg.norm(G[-1] - G[0])) < 1e-3
    out0, _, M0, info0 = ba(start, X0, obs, mk, [])  # B0: no distances, scale held by the end cameras
    assert info0["status"] > 0 and info0["reproj_rms_px_end"] < 1e-3
    _, _, _, infop = ba(start, X0, obs, {"markers": {}}, [])  # B0_plain: no markers at all
    assert infop["status"] > 0 and infop["reproj_rms_px_end"] < 1e-3, infop
    print("selftest ok", {k: (round(v, 6) if isinstance(v, float) else v) for k, v in info.items()})


if __name__ == "__main__":
    selftest()
