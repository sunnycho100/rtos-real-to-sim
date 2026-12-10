"""Card 40: a chain of taped lengths covering the whole walk, as constraints in card 39's bundle adjustment (CPU).

    python c40.py RUN_DIR OUT.json SCENE        one scene per job
    python c40.py merge SUMMARY.json A.json B.json
    SMOKE=1 python c40.py ...                   gates, one B and one B0 solve with the first interior segment held out

Card 39's four disjoint lengths left gaps between them and past both ends, and its held-out error stayed over 0.2
percent. Here K + 1 stand-in markers sit at arc fractions 0, 1/K, ..., 1 of the ground-truth walk (each AHEAD m
ahead of and BELOW m below a ground-truth camera, moved along the walk, backward for the last, until seen in MIN_OBS
frames), and segment k runs
from marker k to marker k + 1, so the K tapes share markers and cover the walk end to end. Each interior segment
(not the first or last, as the protocol holds out an interior length) is held out in turn; the other K - 1 constrain
B (ba_markers.ba, as card 39), and C, U and O use them as card 38 did. B0 is card 39's BA with no distances, then a
uniform scale from the K - 1 tapes; B0_plain the same without marker terms.
"""
import json
import os
import sys
import time

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(here, "..", "colab"), here]
import ba_markers  # noqa: E402
from ba_markers import read_points, selftest as ba_selftest  # noqa: E402
from c37 import AHEAD, BELOW, MIN_OBS, N_DRAW, RULE, SCENES, SEEN_M, ate, noisy, oracle  # noqa: E402
from c39 import ATE_LIMIT, CONSTRAIN_LIMIT, N_DRAW_BA, N_POINTS, held_ratio, run_b, uniform  # noqa: E402
from marker_scale import centre, read_model, selftest as ms_selftest, solve, triangulate  # noqa: E402

K, SIGMA_TAPE_M = 6, 0.00025  # card 39's 0.5 mm left forest's 1.1 m segment at 0.098 percent, at the 0.1 percent gate


def chain(gt, names, k=K):
    """K + 1 markers at arc fractions i / K, K segments between neighbours. Returns (positions, obs, lengths)."""
    C = np.array([centre(gt[n]) for n in names])
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]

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
    for i in range(k + 1):
        j0 = int(np.argmin(np.abs(arc - arc[-1] * i / k)))
        step = -1 if i == k else 1  # the last marker moves back along the walk, the others forward
        for j in range(j0, -1 if step < 0 else len(names), step):
            X[f"M{i}"], obs[f"M{i}"] = place(j)
            if len(obs[f"M{i}"]) >= MIN_OBS:
                break
    lengths = [{"id": f"S{i + 1}", "a": f"M{i}", "b": f"M{i + 1}",
                "taped_m": float(np.linalg.norm(X[f"M{i + 1}"] - X[f"M{i}"]))} for i in range(k)]
    return X, obs, lengths


def main(run, out_path, sc):
    ms_selftest()
    ba_markers.SIGMA_TAPE_M = SIGMA_TAPE_M
    ba_selftest()  # at this card's tape sigma
    smoke = bool(os.environ.get("SMOKE"))
    gt, _ = read_model(f"{run}/rig/{sc}/rig_calibration_undistorted", "cam4")
    sol, _ = read_model(f"{run}/c33/{sc}/K1/sparse/0")
    names = sorted(set(gt) & set(sol))
    gt, sol = {n: gt[n] for n in names}, {n: sol[n] for n in names}
    X, mobs, lengths = chain(gt, names)
    assert min(len(o) for o in mobs.values()) >= MIN_OBS, f"GATE {sc}: marker views"
    exact = max(float(np.linalg.norm(triangulate(gt, o) - X[m])) for m, o in mobs.items())
    assert exact < 1e-6, f"GATE {sc}: ground-truth triangulation off by {exact} m"
    Xp, pobs = read_points(f"{run}/c33/{sc}/K1/sparse/0", sol, N_POINTS, np.random.default_rng(39))
    mk = {"markers": {m: {"obs": o} for m, o in mobs.items()}, "lengths": lengths}
    Cg = np.array([centre(gt[n]) for n in names])
    rec = {"k": K, "sigma_tape_m": SIGMA_TAPE_M, "lengths": lengths, "marker_views": {m: len(o) for m, o in mobs.items()},
           "n_points": len(Xp), "ate_uncorrected_m": ate(np.array([centre(sol[n]) for n in names]), Cg), "folds": {}}
    interior = [l["id"] for l in lengths[1:-1]]
    if smoke:
        for dist in (True, False):
            t0 = time.time()
            info = run_b(sol, Xp, pobs, mk, interior[0], dist)[2]
            assert info["status"] > 0, f"GATE {sc} smoke: solver status {info['status']}"
            rec[f"smoke_{'B' if dist else 'B0'}"] = dict(info, seconds=round(time.time() - t0, 1))
        rec["smoke_C"] = solve(sol, dict(mk, heldout=interior[0]), "C")[0]  # its constraint error only, no ratio read
        rec["smoke_C"].pop("ratio_heldout")
        json.dump({sc: rec}, open(out_path, "w"), indent=1, default=float)
        return
    orc = oracle(sol, gt, names)
    rng = np.random.default_rng(40)
    draws = [noisy(mobs, lengths, rng) for _ in range(N_DRAW)][:N_DRAW_BA]
    b0, M0, info0 = run_b(sol, Xp, pobs, mk, interior[0], False)  # no distances: one BA serves every fold
    assert info0["status"] > 0, f"GATE {sc} B0: solver status {info0['status']}"
    rec["ate_B0_m"], rec["B0_info"] = ate(np.array([centre(b0[n]) for n in names]), Cg), info0
    assert rec["ate_B0_m"] <= ATE_LIMIT * rec["ate_uncorrected_m"], f"GATE {sc}: the BA alone (B0) worsens the path"
    bp, Mp, infop = run_b(sol, Xp, pobs, mk, interior[0], False, False)  # B0_plain: no marker terms
    assert infop["status"] > 0, f"GATE {sc} B0_plain: solver status {infop['status']}"
    rec["ate_B0_plain_m"], rec["B0_plain_info"] = ate(np.array([centre(bp[n]) for n in names]), Cg), infop
    floor_draws = [noisy(mobs, lengths, rng) for _ in range(N_DRAW)]  # separate draws for the floor on ground truth
    for h in interior:
        used = [x for x in lengths if x["id"] != h]
        f = {}
        for arm, cams, mode in (("C", sol, "C"), ("U", sol, "U"), ("O", orc, "none")):
            r, (nm, Cn) = solve(cams, dict(mk, heldout=h), mode)
            f[f"{arm}_exact"] = r["ratio_heldout"] - 1
            if arm == "C":
                f["C_constraining_err_max"], f["ate_C_m"] = r["constraining_err_max"], ate(Cn, Cg)
        f["B0_exact"] = held_ratio(M0, mk, h) / uniform(M0, used) - 1
        f["B0_plain_exact"] = held_ratio(Mp, mk, h) / uniform(Mp, used) - 1
        f["floor_p95_abs"] = float(np.percentile([abs(solve(gt, dict(d, heldout=h), "none")[0]["ratio_heldout"] - 1)
                                                  for d in floor_draws], 95))
        ob, Mb, info = run_b(sol, Xp, pobs, mk, h)
        assert info["status"] > 0, f"GATE {sc} {h} B: solver status {info['status']}"
        assert info["constraining_err_max"] <= CONSTRAIN_LIMIT, f"GATE {sc} {h} B: constraining lengths not held"
        f["B_exact"], f["ate_B_m"], f["B_info"] = held_ratio(Mb, mk, h) - 1, ate(np.array([centre(ob[n]) for n in names]), Cg), info
        eb = []
        for d in draws:
            _, Mn, infon = run_b(sol, Xp, pobs, d, h)
            assert infon["status"] > 0, f"GATE {sc} {h} B noisy: solver status {infon['status']}"
            eb.append(held_ratio(Mn, d, h) - 1)
        f["B_noisy_median_abs"] = float(np.median(np.abs(eb)))
        f["B_noisy_within_rule_share"] = float((np.abs(np.array(eb)) <= RULE).mean())
        for arm in ("C", "U"):
            e = np.abs([solve(sol, dict(d, heldout=h), arm)[0]["ratio_heldout"] - 1 for d in draws])
            f[f"{arm}_noisy5_median_abs"], f[f"{arm}_noisy5_within_rule_share"] = float(np.median(e)), float((e <= RULE).mean())
        rec["folds"][h] = f
        print(sc, h, "done", flush=True)
    json.dump({sc: rec}, open(out_path, "w"), indent=1, default=float)


def summary(out):
    folds = [(sc, v) for sc in SCENES for v in out[sc]["folds"].values()]
    med = lambda k: float(np.median([abs(v[k]) for _, v in folds]))
    below = lambda a, b: sum(abs(v[f"{a}_exact"]) < abs(v[f"{b}_exact"]) for _, v in folds)
    within = lambda a: sum(abs(v[f"{a}_exact"]) <= RULE for _, v in folds)
    return {**{f"{a}_exact_median_abs": med(f"{a}_exact") for a in ("B", "B0", "B0_plain", "C", "U", "O")},
            "n_folds": len(folds),
            "B_below_C_folds": below("B", "C"), "B_below_B0_folds": below("B", "B0"),
            **{f"{a}_exact_folds_within_rule": within(a) for a in ("B", "B0", "B0_plain", "C", "U")},
            **{f"{a}_noisy5_within_rule_share_mean": float(np.mean([v[f"{a}_noisy5_within_rule_share"] for _, v in folds])) for a in ("C", "U")},
            "floor_p95_abs_median": float(np.median([v["floor_p95_abs"] for _, v in folds])),
            "C_constraining_err_max": max(v["C_constraining_err_max"] for _, v in folds),
            "ate_C_over_uncorrected_max": max(v["ate_C_m"] / out[sc]["ate_uncorrected_m"] for sc, v in folds),
            "ate_B_over_B0_max": max(v["ate_B_m"] / out[sc]["ate_B0_m"] for sc, v in folds),
            "tape_resid_max_m": max(v["B_info"]["tape_resid_max_m"] for _, v in folds),
            "B_noisy_within_rule_share_mean": float(np.mean([v["B_noisy_within_rule_share"] for _, v in folds])),
            **{f"{a}_noisy_median_abs_mean": float(np.mean([v[f"{a}_noisy{'' if a == 'B' else '5'}_median_abs"] for _, v in folds]))
               for a in ("B", "C", "U")},
            "ate_B_over_uncorrected_max": max(v["ate_B_m"] / out[sc]["ate_uncorrected_m"] for sc, v in folds),
            "ate_B0_over_uncorrected_max": max(out[sc]["ate_B0_m"] / out[sc]["ate_uncorrected_m"] for sc in SCENES),
            "ate_B0_plain_over_uncorrected_max": max(out[sc]["ate_B0_plain_m"] / out[sc]["ate_uncorrected_m"] for sc in SCENES),
            "constraining_err_max": max(v["B_info"]["constraining_err_max"] for _, v in folds)}


if __name__ == "__main__":
    if sys.argv[1] == "merge":
        out = {}
        for p in sys.argv[3:]:
            out.update(json.load(open(p)))
        assert set(SCENES) <= set(out), f"missing scenes: {set(SCENES) - set(out)}"
        assert all(out[sc]["k"] == K and out[sc]["sigma_tape_m"] == SIGMA_TAPE_M and len(out[sc]["folds"]) == K - 2 for sc in SCENES), "not a full run at this card's settings"
        out["summary"] = summary(out)
        json.dump(out, open(sys.argv[2], "w"), indent=1, default=float)
        print(json.dumps(out["summary"]))
    else:
        main(sys.argv[1], sys.argv[2], sys.argv[3])
