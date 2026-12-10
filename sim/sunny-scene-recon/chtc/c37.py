"""Card 37: marker-constrained scale with a held-out taped length, on card 33's K1 solves (CPU).

    python c37.py RUN_DIR OUT.json        RUN_DIR holds c33/<scene>/K1/sparse/0 and rig/<scene>/...
    SMOKE=1 python c37.py ...             stand-in geometry, gates and noise floor only (ground truth, no solve)

ETH3D has no taped markers, so each scene gets stand-ins from ground truth: the walk is cut into quarters by
ground-truth arc length; length k runs between two floor points AHEAD m ahead of and BELOW m below the
ground-truth camera at the start and at the end of quarter k (moved inward a frame at a time until the marker is
seen in MIN_OBS frames). A marker is observed in every ground-truth frame that sees it in front, within SEEN_M and
inside the image. Arms per held-out length (marker_scale.py): C scale field, U uniform scale, O oracle (camera
centres at ground truth, solved rotations kept). Noise-free
pass: exact observations and tapes (method bias). Noisy pass: N_DRAW draws of PX px on every observation and TAPE
m on every tape (what a capture would read). Floor: the noisy draws measured on the ground-truth cameras.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "colab"))
sys.path.insert(0, "/s/c37/code")
from marker_scale import centre, read_model, selftest, solve, triangulate  # noqa: E402
from scale_drift import umeyama  # noqa: E402

N_DRAW, PX, TAPE, AHEAD, BELOW, SEEN_M, MIN_OBS, RULE = 200, 0.5, 0.0015, 2.0, 0.6, 2.5, 10, 0.002
SCENES = ("delivery_area", "forest")


def stand_ins(gt, names):
    C = np.array([centre(gt[n]) for n in names])
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    q = np.minimum((arc / arc[-1] * 4).astype(int), 3)

    def place(j):
        Xm = C[j] + gt[names[j]]["R"].T @ np.array([0.0, BELOW, AHEAD])
        o = {}
        for n in names:
            g = gt[n]
            x = g["K"] @ (g["R"] @ Xm + g["t"])
            if x[2] > 0.3 and np.linalg.norm(Xm - centre(g)) < SEEN_M:
                u, v = x[:2] / x[2]
                if 0 <= u < g["wh"][0] and 0 <= v < g["wh"][1]:
                    o[n] = (u, v)
        return Xm, o

    X, obs = {}, {}
    for k in range(4):
        i = np.where(q == k)[0]
        for m, order in ((chr(65 + 2 * k), i), (chr(66 + 2 * k), i[::-1])):
            for j in order:  # quarter's first (or last) frame, moved inward until the marker is seen MIN_OBS times
                X[m], obs[m] = place(j)
                if len(obs[m]) >= MIN_OBS:
                    break
    lengths = [{"id": f"L{k + 1}", "a": chr(65 + 2 * k), "b": chr(66 + 2 * k),
                "taped_m": float(np.linalg.norm(X[chr(66 + 2 * k)] - X[chr(65 + 2 * k)]))} for k in range(4)]
    return X, obs, lengths, float(arc[-1])


def noisy(obs, lengths, rng):
    return {"markers": {m: {"obs": {n: (u + rng.normal(0, PX), v + rng.normal(0, PX)) for n, (u, v) in o.items()}}
                        for m, o in obs.items()},
            "lengths": [dict(l, taped_m=l["taped_m"] + rng.normal(0, TAPE)) for l in lengths]}


def oracle(sol, gt, names):
    """Solved rotations carried into the ground-truth frame by one similarity, centres set to ground truth."""
    P, G = np.array([centre(sol[n]) for n in names]), np.array([centre(gt[n]) for n in names])
    _, Rs, _ = umeyama(P, G)
    out = {}
    for n, g in zip(names, G):
        R = sol[n]["R"] @ Rs.T
        out[n] = dict(sol[n], R=R, t=-R @ g)
    return out


def ate(Cs, Cg):
    s, R, t = umeyama(Cs, Cg)
    return float(np.sqrt(((s * Cs @ R.T + t - Cg) ** 2).sum(1).mean()))


def main(run, out_path):
    smoke = bool(os.environ.get("SMOKE"))
    selftest()  # gate
    out = {"params": {"n_draw": N_DRAW, "px": PX, "tape_m": TAPE, "ahead_m": AHEAD, "below_m": BELOW,
                      "seen_m": SEEN_M, "min_obs": MIN_OBS}}
    for sc in SCENES:
        gt, _ = read_model(f"{run}/rig/{sc}/rig_calibration_undistorted", "cam4")
        sol = None if smoke else read_model(f"{run}/c33/{sc}/K1/sparse/0")[0]
        names = sorted(set(gt) & set(sol)) if sol else sorted(gt)
        assert len({len(n) for n in names}) == 1 and len(names) >= 0.9 * len(gt), "frames"
        gt = {n: gt[n] for n in names}
        X, obs, lengths, path = stand_ins(gt, names)
        nobs = {m: len(o) for m, o in obs.items()}
        assert min(nobs.values()) >= MIN_OBS, f"GATE {sc}: a marker is seen in fewer than {MIN_OBS} frames: {nobs}"
        exact = max(float(np.linalg.norm(triangulate(gt, o) - X[m])) for m, o in obs.items())
        assert exact < 1e-6, f"GATE {sc}: ground-truth triangulation off by {exact} m"
        rec = {"path_m": round(path, 3), "n_frames": len(names), "obs_per_marker": nobs,
               "taped_m": {l["id"]: round(l["taped_m"], 4) for l in lengths}, "gt_triangulation_err_m_max": exact,
               "folds": {}}
        rng = np.random.default_rng(37)
        draws = [noisy(obs, lengths, rng) for _ in range(N_DRAW)]
        exact_mk = {"markers": {m: {"obs": o} for m, o in obs.items()}, "lengths": lengths}
        if sol:
            sol = {n: sol[n] for n in names}
            orc = oracle(sol, gt, names)
            Cg = np.array([centre(gt[n]) for n in names])
            rec["ate_uncorrected_m"] = ate(np.array([centre(sol[n]) for n in names]), Cg)
        for l in lengths:
            h = l["id"]
            f = {"end_fold": h in ("L1", "L4"),
                 "floor_p95_abs": float(np.percentile([abs(solve(gt, dict(d, heldout=h), "none")[0]["ratio_heldout"] - 1)
                                                       for d in draws], 95))}
            if sol:
                errs = {}
                for arm, cams, mode in (("C", sol, "C"), ("U", sol, "U"), ("O", orc, "none")):
                    r, (nm, Cn) = solve(cams, dict(exact_mk, heldout=h), mode)
                    f[f"{arm}_exact"] = r["ratio_heldout"] - 1
                    if arm == "C":
                        f["C_constraining_err_max"] = r["constraining_err_max"]
                        assert r["constraining_err_max"] < 1e-4, f"GATE {sc} {h}: constraining lengths off by {r['constraining_err_max']}"
                        f["ate_C_m"] = ate(Cn, Cg)
                    e = np.array([solve(cams, dict(d, heldout=h), mode)[0]["ratio_heldout"] - 1 for d in draws])
                    f[f"{arm}_noisy_median_abs"] = float(np.median(np.abs(e)))
                    f[f"{arm}_noisy_within_rule_share"] = float((np.abs(e) <= RULE).mean())
                    errs[arm] = e
                f["C_minus_U_noisy_median"] = float(np.median(np.abs(errs["C"]) - np.abs(errs["U"])))
            rec["folds"][h] = f
        out[sc] = rec
    folds = [(sc, v) for sc in SCENES for v in out[sc]["folds"].values()]
    out["summary"] = {"floor_p95_abs": {f"{sc}_{k}": v["floor_p95_abs"] for sc in SCENES for k, v in out[sc]["folds"].items()}}
    if not smoke:
        med = lambda key, sel=lambda v: True: float(np.median([abs(v[key]) for _, v in folds if sel(v)]))
        out["summary"].update({
            "C_exact_median_abs": med("C_exact"), "U_exact_median_abs": med("U_exact"), "O_exact_median_abs": med("O_exact"),
            "C_exact_median_abs_interior": med("C_exact", lambda v: not v["end_fold"]),
            "U_exact_median_abs_interior": med("U_exact", lambda v: not v["end_fold"]),
            "C_below_U_exact_folds": sum(abs(v["C_exact"]) < abs(v["U_exact"]) for _, v in folds),
            "C_exact_folds_within_rule": sum(abs(v["C_exact"]) <= RULE for _, v in folds),
            "C_noisy_median_abs": med("C_noisy_median_abs"), "U_noisy_median_abs": med("U_noisy_median_abs"),
            "C_noisy_within_rule_share_mean": float(np.mean([v["C_noisy_within_rule_share"] for _, v in folds])),
            "U_noisy_within_rule_share_mean": float(np.mean([v["U_noisy_within_rule_share"] for _, v in folds])),
            "C_constraining_err_max": max(v["C_constraining_err_max"] for _, v in folds),
            "ate_C_over_uncorrected_max": max(v["ate_C_m"] / out[sc]["ate_uncorrected_m"] for sc, v in folds)})
    json.dump(out, open(out_path, "w"), indent=1)
    print(json.dumps(out["summary"]))
    for sc in SCENES:
        print(sc, json.dumps({k: out[sc][k] for k in ("path_m", "obs_per_marker", "taped_m", "gt_triangulation_err_m_max")}))


if __name__ == "__main__":
    main(*sys.argv[1:3])
