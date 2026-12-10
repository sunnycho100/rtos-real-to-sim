"""Card 37: marker-constrained scale with one held-out taped length (CPU).

    python marker_scale.py MODEL_DIR MARKERS.json OUT.json [OUT_MODEL_DIR]
    python marker_scale.py --selftest

MODEL_DIR is poses.sh's sparse/0 (PINHOLE cameras.txt, images.txt, points3D.txt). MARKERS.json:
  {"markers": {"A": {"obs": {"<image name>": [u, v], ...}}, ...},       marker centres in the undistorted images
   "lengths": [{"id": "L1", "a": "A", "b": "B", "taped_m": 5.012}, ...],
   "heldout": "L4"}
Markers are triangulated (linear, all observations) from the solved cameras. Every length but the held-out one
gives a ratio r = taped / solved. Arm C: the scale along the walk is the piecewise-linear interpolation of those
ratios over arc length (anchored at the mean arc position of the frames that observe the length's markers, constant past the end anchors; walk
order = sorted image names); camera centres are re-integrated with it, rotations kept, markers re-triangulated
from the moved cameras, and the anchor ratios refined (N_REFINE times) until the constraining lengths match their
tapes (card 37: 5 passes left forest 5.2e-4 off; 50 reach 1e-9). Arm U: one uniform scale, the mean of the constraining ratios. Points are re-triangulated from their tracks.
OUT.json: the held-out ratio for C and U (each should be 1 within 0.2 percent). Exits 3 if C's is outside 0.2
percent; OUT_MODEL_DIR, if given, gets C's model either way.
"""
import json
import os
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scale_drift import q2R  # noqa: E402

N_REFINE, RULE = 50, 0.002


def read_model(d, sub=""):
    c = [l.split() for l in open(f"{d}/cameras.txt") if l.strip() and not l.startswith("#")]
    K = {int(p[0]): np.array([[float(p[4]), 0, float(p[6])], [0, float(p[5]), float(p[7])], [0, 0, 1]]) for p in c}
    wh = {int(p[0]): (int(p[2]), int(p[3])) for p in c}
    lines = [l for l in open(f"{d}/images.txt") if not l.startswith("#")]
    cams = {}
    for i in range(0, len(lines), 2):
        p = lines[i].split()
        if len(p) < 10 or sub not in p[9]:
            continue
        R, t = q2R(*map(float, p[1:5])), np.array(list(map(float, p[5:8])))
        assert p[9].split("/")[-1] not in cams, f"image file name {p[9]} is not unique"
        cams[p[9].split("/")[-1]] = {"R": R, "t": t, "K": K[int(p[8])], "wh": wh[int(p[8])], "line": i}
    return cams, lines


def centre(c):
    return -c["R"].T @ c["t"]


def moved(cams, names, Cn):
    """The same cameras with new centres, rotations kept."""
    out = dict(cams)
    for n, c in zip(names, Cn):
        out[n] = dict(cams[n], t=-cams[n]["R"] @ c)
    return out


def triangulate(cams, obs):
    """Linear (DLT) triangulation of one point from {image name: (u, v)}."""
    A = []
    for n, (u, v) in obs.items():
        c = cams[n]
        P = c["K"] @ np.c_[c["R"], c["t"]]
        A += [u * P[2] - P[0], v * P[2] - P[1]]
    X = np.linalg.svd(np.array(A))[2][-1]
    return X[:3] / X[3]


def scale_field(C, anchors):
    """Re-integrated centres. C: centres in walk order; anchors: [(camera index, ratio)]."""
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    a = sorted(anchors)
    s = np.interp(t, [t[i] for i, _ in a], [r for _, r in a])
    Cn = np.empty_like(C)
    Cn[0] = s[0] * C[0]
    for i in range(1, len(C)):
        Cn[i] = Cn[i - 1] + 0.5 * (s[i] + s[i - 1]) * (C[i] - C[i - 1])
    return Cn


def solve(cams, markers, mode="C"):
    """mode C (scale field), U (uniform) or none (measure as is). Returns (result, (names, corrected centres))."""
    names = sorted(cams)
    C = np.array([centre(cams[n]) for n in names])
    tri = lambda cm: {m: triangulate(cm, v["obs"]) for m, v in markers["markers"].items()}
    length = lambda M, l: np.linalg.norm(M[l["b"]] - M[l["a"]])
    held = next(l for l in markers["lengths"] if l["id"] == markers["heldout"])
    used = [l for l in markers["lengths"] if l["id"] != held["id"]]
    M = tri(cams)
    ratio = {l["id"]: l["taped_m"] / length(M, l) for l in used}
    Cn = C
    if mode == "U":
        Cn = float(np.mean(list(ratio.values()))) * C
        M = tri(moved(cams, names, Cn))
    elif mode == "C":
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        idx = {n: i for i, n in enumerate(names)}
        seen = lambda l: [idx[n] for m in (l["a"], l["b"]) for n in markers["markers"][m]["obs"]]
        anchor = {l["id"]: int(np.argmin(np.abs(t - t[seen(l)].mean()))) for l in used}  # mean arc of the observing frames
        r = dict(ratio)
        for _ in range(N_REFINE + 1):
            Cn = scale_field(C, [(anchor[k], v) for k, v in r.items()])
            M = tri(moved(cams, names, Cn))
            r = {l["id"]: r[l["id"]] * l["taped_m"] / length(M, l) for l in used}
    out = {"heldout": held["id"], "ratio_heldout": float(held["taped_m"] / length(M, held)),
           "constraining_err_max": float(max(abs(l["taped_m"] / length(M, l) - 1) for l in used))}
    return out, (names, Cn)


def write_model(src, dst, cams, lines, names, Cn):
    """C's model: moved cameras, points re-triangulated from their tracks, other files copied."""
    shutil.copytree(src, dst, dirs_exist_ok=True)
    new = moved(cams, names, Cn)
    out, by_id = list(lines), {}
    for n in names:
        i, c = cams[n]["line"], new[n]
        p = out[i].split()
        p[5:8] = [repr(float(x)) for x in c["t"]]
        out[i] = " ".join(p) + "\n"
        xy = out[i + 1].split()
        by_id[p[0]] = (n, [(float(xy[k]), float(xy[k + 1])) for k in range(0, len(xy), 3)])
    open(f"{dst}/images.txt", "w").writelines(out)
    pts = []
    for l in open(f"{src}/points3D.txt"):
        p = l.split()
        if l.startswith("#") or len(p) < 8:
            pts.append(l)
            continue
        track = p[8:]
        obs = {by_id[track[k]][0]: by_id[track[k]][1][int(track[k + 1])] for k in range(0, len(track), 2) if track[k] in by_id}
        if len(obs) >= 2:
            p[1:4] = [repr(float(x)) for x in triangulate(new, obs)]
        pts.append(" ".join(p) + "\n")
    open(f"{dst}/points3D.txt", "w").writelines(pts)


def selftest():
    import tempfile
    K = np.array([[500.0, 0, 400], [0, 500, 300], [0, 0, 1]])
    R = np.array([[0.0, -1, 0], [0, 0, -1], [1, 0, 0]])  # looking along +x, camera y down = world -z
    u = np.linspace(0, 12, 121)
    G = np.c_[u, np.zeros_like(u), np.zeros_like(u)]
    names = [f"{i:04d}.png" for i in range(len(u))]
    cams_of = lambda C: {n: {"R": R, "t": -R @ c, "K": K, "wh": (800, 600), "line": 0} for n, c in zip(names, C)}
    proj = lambda X, c: tuple((K @ (R @ (X - c)))[:2] / (R @ (X - c))[2])
    gt = cams_of(G)
    xs = [0.5, 2.5, 3.5, 5.5, 6.5, 8.5, 9.5, 11.0]  # four lengths, one per quarter
    Xg = {chr(65 + i): np.array([x + 1.5, 0.3, -0.9]) for i, x in enumerate(xs)}
    obs = lambda X: {n: proj(X, c) for n, c in zip(names, G) if 0.3 < (X - c)[0] and np.linalg.norm(X - c) < 2.5}
    mk = {"markers": {m: {"obs": obs(X)} for m, X in Xg.items()},
          "lengths": [{"id": f"L{k + 1}", "a": chr(65 + 2 * k), "b": chr(66 + 2 * k),
                       "taped_m": float(np.linalg.norm(Xg[chr(66 + 2 * k)] - Xg[chr(65 + 2 * k)]))} for k in range(4)]}
    assert all(len(v["obs"]) >= 10 for v in mk["markers"].values())
    assert max(np.linalg.norm(triangulate(gt, v["obs"]) - Xg[m]) for m, v in mk["markers"].items()) < 1e-6
    sim = cams_of(0.4 * G + 1)  # a solve that is one similarity: both arms make it metric
    for h in ("L1", "L3"):
        for mode in ("C", "U"):
            r, _ = solve(sim, dict(mk, heldout=h), mode)
            assert abs(r["ratio_heldout"] - 1) < 1e-9 and r["constraining_err_max"] < 1e-9, (mode, r)
    # a solve that drifts linearly (scale 1 percent smaller over the walk): C beats U on interior held-out lengths
    P = np.r_[0, np.cumsum(np.diff(u) * (1 - 0.01 * u[1:] / 12))]
    Cs = np.c_[P, np.zeros_like(P), np.zeros_like(P)]
    sol = cams_of(Cs)
    for h in ("L2", "L3"):
        c, _ = solve(sol, dict(mk, heldout=h), "C")
        uu, _ = solve(sol, dict(mk, heldout=h), "U")
        assert abs(c["ratio_heldout"] - 1) < 0.5 * abs(uu["ratio_heldout"] - 1) and c["constraining_err_max"] < 1e-4, (h, c, uu)
    # write_model: cameras moved, points re-triangulated from their tracks, extra files kept
    d = tempfile.mkdtemp()
    open(f"{d}/cameras.txt", "w").write("1 PINHOLE 800 600 500 500 400 300\n")
    open(f"{d}/rigs.txt", "w").write("# kept\n")
    X0 = Xg["C"]
    seen = [i for i, c in enumerate(Cs) if 0.3 < (X0 - c)[0] < 2.5]
    with open(f"{d}/images.txt", "w") as f:
        for i, (n, c) in enumerate(zip(names, Cs)):
            f.write(f"{i + 1} 0.5 0.5 -0.5 0.5 {' '.join(map(str, -R @ c))} 1 {n}\n")
            f.write("%.12f %.12f 1\n" % proj(X0, c) if i in seen else "\n")
    open(f"{d}/points3D.txt", "w").write("1 0 0 0 0 0 0 0 " + " ".join(f"{i + 1} 0" for i in seen) + "\n")
    cams, lines = read_model(d)
    assert max(np.abs(cams[n]["R"] - R).max() for n in names) < 1e-12
    _, (nm, Cn) = solve(cams, dict(mk, heldout="L4"), "C")
    write_model(d, d + "/out", cams, lines, nm, Cn)
    back, _ = read_model(d + "/out")
    assert max(np.linalg.norm(centre(back[n]) - c) for n, c in zip(nm, Cn)) < 1e-9
    Xp = np.array(list(map(float, open(d + "/out/points3D.txt").read().split()[1:4])))
    assert np.linalg.norm(Xp - triangulate(moved(cams, nm, Cn), {names[i]: proj(X0, Cs[i]) for i in seen})) < 1e-9
    assert os.path.exists(d + "/out/rigs.txt")
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    else:
        model, mpath, out = sys.argv[1:4]
        cams, lines = read_model(model)
        mk = json.load(open(mpath))
        c, (nm, Cn) = solve(cams, mk, "C")
        u, _ = solve(cams, mk, "U")
        r = {"C": c, "U": u, "within_rule": {k: abs(v["ratio_heldout"] - 1) <= RULE for k, v in (("C", c), ("U", u))}}
        json.dump(r, open(out, "w"), indent=1)
        print(json.dumps(r))
        if len(sys.argv) > 4:
            write_model(model, sys.argv[4], cams, lines, nm, Cn)
        sys.exit(0 if r["within_rule"]["C"] else 3)
