"""Card 39: bundle adjustment with taped marker distances as constraints, card 38's folds (CPU).

    python c39.py RUN_DIR OUT.json [SCENE]      one scene per container (both scenes when SCENE is omitted)
    python c39.py merge SUMMARY.json A.json B.json   summary over the folds of both scenes
    SMOKE=1 python c39.py ...      one B and one B0 solve per scene: solver status, reprojection RMS, time; no ratios

Same stand-ins, folds, noise and oracle as card 38 (c37.py). Arms per held-out length: B, ba_markers.ba with the
three constraining distances; B0, the same BA with no marker distances (the end cameras' distance holds the scale),
then one uniform scale from the three lengths; C, U, O recomputed exactly as card 38 (a gate checks they match
card 38's summary). B and B0 start from card 33's K1 solve scaled by U's ratio, with N_POINTS of its 3D points
(track of 3 or more, seed 39). Noise-free pass for every arm; noisy pass (card 38's first N_DRAW_BA draws) for B.
"""
import json
import os
import sys
import time

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(here, "..", "colab"), here, "/s/c39/code"]
from ba_markers import ba, read_points, selftest as ba_selftest  # noqa: E402
from c37 import N_DRAW, RULE, SCENES, ate, noisy, oracle, stand_ins  # noqa: E402
from marker_scale import centre, moved, read_model, selftest as ms_selftest, solve, triangulate  # noqa: E402

N_POINTS, N_DRAW_BA, ATE_LIMIT, CONSTRAIN_LIMIT = 12000, 5, 1.1, 0.001


def held_ratio(M, mk, h):
    l = next(x for x in mk["lengths"] if x["id"] == h)
    return l["taped_m"] / np.linalg.norm(M[l["b"]] - M[l["a"]])


def run_b(sol, X, obs, mk, h, distances=True, markers=True):
    """B (distances=True): BA with the three constraining distances. B0: BA with none, then one uniform scale from
    the three lengths on B0's own markers. B0_plain (markers=False): BA with no marker terms at all, markers
    triangulated from its cameras afterwards. All start from the solve at U's uniform scale."""
    used = [l for l in mk["lengths"] if l["id"] != h]
    _, (nm, Cu) = solve(sol, dict(mk, heldout=h), "U")
    scale = float(np.linalg.norm(Cu) / np.linalg.norm(np.array([centre(sol[n]) for n in nm])))  # U scales about the origin
    out, _, M, info = ba(moved(sol, nm, Cu), scale * X, obs, mk if markers else {"markers": {}}, used if distances else [])
    if not markers:
        M = {m: triangulate(out, v["obs"]) for m, v in mk["markers"].items()}
    return out, M, info


def uniform(M, used):
    return float(np.mean([l["taped_m"] / np.linalg.norm(M[l["b"]] - M[l["a"]]) for l in used]))


def main(run, out_path, scenes=SCENES):
    ms_selftest()
    ba_selftest()  # gates
    smoke = bool(os.environ.get("SMOKE"))
    ref = None if smoke else json.load(open(f"{run}/c38/c38_summary.json"))
    out = {"params": {"n_points": N_POINTS, "n_draw_ba": N_DRAW_BA, "ate_limit": ATE_LIMIT}}
    for sc in scenes:
        gt, _ = read_model(f"{run}/rig/{sc}/rig_calibration_undistorted", "cam4")
        sol, _ = read_model(f"{run}/c33/{sc}/K1/sparse/0")
        names = sorted(set(gt) & set(sol))
        gt, sol = {n: gt[n] for n in names}, {n: sol[n] for n in names}
        _, mobs, lengths, _ = stand_ins(gt, names)
        assert min(len(o) for o in mobs.values()) >= 10, f"GATE {sc}: marker views"
        Xp, pobs = read_points(f"{run}/c33/{sc}/K1/sparse/0", sol, N_POINTS, np.random.default_rng(39))
        mk = {"markers": {m: {"obs": o} for m, o in mobs.items()}, "lengths": lengths}
        Cg = np.array([centre(gt[n]) for n in names])
        rec = {"n_points": len(Xp), "n_point_obs": len(pobs),
               "ate_uncorrected_m": ate(np.array([centre(sol[n]) for n in names]), Cg), "folds": {}}
        if smoke:
            for dist in (True, False):
                t0 = time.time()
                info = run_b(sol, Xp, pobs, mk, "L2", dist)[2]
                assert info["status"] > 0, f"GATE {sc} smoke: solver status {info['status']}"
                rec[f"smoke_{'B' if dist else 'B0'}"] = dict(info, seconds=round(time.time() - t0, 1))
            out[sc] = rec
            continue
        orc = oracle(sol, gt, names)
        rng = np.random.default_rng(37)
        draws = [noisy(mobs, lengths, rng) for _ in range(N_DRAW)][:N_DRAW_BA]
        # B0 has no distances, so its BA is the same for every fold (the start scale cancels in the ratio and the ATE)
        b0, M0, info0 = run_b(sol, Xp, pobs, mk, "L1", False)
        assert info0["status"] > 0, f"GATE {sc} B0: solver status {info0['status']}"
        rec["ate_B0_m"], rec["B0_info"] = ate(np.array([centre(b0[n]) for n in names]), Cg), info0
        assert rec["ate_B0_m"] <= ATE_LIMIT * rec["ate_uncorrected_m"], f"GATE {sc}: the BA alone (B0) worsens the path: {rec['ate_B0_m']}"
        bp, Mp, infop = run_b(sol, Xp, pobs, mk, "L1", False, False)  # descriptive, no gate on its ATE
        assert infop["status"] > 0, f"GATE {sc} B0_plain: solver status {infop['status']}"
        rec["ate_B0_plain_m"], rec["B0_plain_info"] = ate(np.array([centre(bp[n]) for n in names]), Cg), infop
        for l in lengths:
            h = l["id"]
            used = [x for x in lengths if x["id"] != h]
            f = {"end_fold": h in ("L1", "L4")}
            for arm, cams, mode in (("C", sol, "C"), ("U", sol, "U"), ("O", orc, "none")):
                f[f"{arm}_exact"] = solve(cams, dict(mk, heldout=h), mode)[0]["ratio_heldout"] - 1
                assert abs(f[f"{arm}_exact"] - ref[sc]["folds"][h][f"{arm}_exact"]) < 1e-9, f"GATE {sc} {h} {arm}: card 38 not reproduced"
            f["B0_exact"] = held_ratio(M0, mk, h) / uniform(M0, used) - 1
            f["B0_plain_exact"] = held_ratio(Mp, mk, h) / uniform(Mp, used) - 1
            ob, Mb, info = run_b(sol, Xp, pobs, mk, h)
            assert info["status"] > 0, f"GATE {sc} {h} B: solver status {info['status']}"
            assert info["constraining_err_max"] <= CONSTRAIN_LIMIT, f"GATE {sc} {h} B: constraining lengths not held: {info['constraining_err_max']}"
            f["B_exact"], f["ate_B_m"], f["B_info"] = held_ratio(Mb, mk, h) - 1, ate(np.array([centre(ob[n]) for n in names]), Cg), info
            eb = []
            for d in draws:
                _, Mn, infon = run_b(sol, Xp, pobs, d, h)
                assert infon["status"] > 0, f"GATE {sc} {h} B noisy: solver status {infon['status']}"
                eb.append(held_ratio(Mn, d, h) - 1)
            eb = np.array(eb)
            f["B_noisy_median_abs"] = float(np.median(np.abs(eb)))
            f["B_noisy_within_rule_share"] = float((np.abs(eb) <= RULE).mean())
            for arm in ("C", "U"):  # the same 5 draws, paired with B
                e = np.array([solve(sol, dict(d, heldout=h), arm)[0]["ratio_heldout"] - 1 for d in draws])
                f[f"{arm}_noisy5_median_abs"] = float(np.median(np.abs(e)))
            rec["folds"][h] = f
            print(sc, h, "done", flush=True)
        out[sc] = rec
    json.dump(out, open(out_path, "w"), indent=1, default=float)
    if smoke:
        print(json.dumps({sc: {k: v for k, v in out[sc].items() if k != "folds"} for sc in scenes}, default=float))


def summary(out):
    folds = [(sc, v) for sc in SCENES for v in out[sc]["folds"].values()]
    med = lambda k, sel=lambda v: True: float(np.median([abs(v[k]) for _, v in folds if sel(v)]))
    return {
        **{f"{a}_exact_median_abs": med(f"{a}_exact") for a in ("B", "B0", "B0_plain", "C", "U", "O")},
        **{f"{a}_exact_median_abs_interior": med(f"{a}_exact", lambda v: not v["end_fold"]) for a in ("B", "B0", "C", "U")},
        "B_below_C_folds": sum(abs(v["B_exact"]) < abs(v["C_exact"]) for _, v in folds),
        "B_below_U_folds": sum(abs(v["B_exact"]) < abs(v["U_exact"]) for _, v in folds),
        "B_below_B0_folds": sum(abs(v["B_exact"]) < abs(v["B0_exact"]) for _, v in folds),
        "B0_below_C_folds": sum(abs(v["B0_exact"]) < abs(v["C_exact"]) for _, v in folds),
        "B0_plain_below_C_folds": sum(abs(v["B0_plain_exact"]) < abs(v["C_exact"]) for _, v in folds),
        "B_exact_folds_within_rule": sum(abs(v["B_exact"]) <= RULE for _, v in folds),
        "B_interior_folds_within_rule": sum(abs(v["B_exact"]) <= RULE for _, v in folds if not v["end_fold"]),
        "B0_exact_folds_within_rule": sum(abs(v["B0_exact"]) <= RULE for _, v in folds),
        "B_noisy_within_rule_share_mean": float(np.mean([v["B_noisy_within_rule_share"] for _, v in folds])),
        **{f"{a}_noisy5_median_abs_mean": float(np.mean([v[f"{a}_noisy5_median_abs"] for _, v in folds])) for a in ("C", "U")},
        "B_noisy_median_abs_mean": float(np.mean([v["B_noisy_median_abs"] for _, v in folds])),
        "ate_B_over_uncorrected_max": max(v["ate_B_m"] / out[sc]["ate_uncorrected_m"] for sc, v in folds),
        "ate_B0_over_uncorrected_max": max(out[sc]["ate_B0_m"] / out[sc]["ate_uncorrected_m"] for sc in SCENES),
        "ate_B0_plain_over_uncorrected_max": max(out[sc]["ate_B0_plain_m"] / out[sc]["ate_uncorrected_m"] for sc in SCENES),
        "ate_B_over_B0_max": max(v["ate_B_m"] / out[sc]["ate_B0_m"] for sc, v in folds),
        "tape_resid_max_m": max(v["B_info"]["tape_resid_max_m"] for _, v in folds),
        "constraining_err_max": max(v["B_info"]["constraining_err_max"] for _, v in folds)}


if __name__ == "__main__":
    if sys.argv[1] == "merge":
        out = {}
        for f in sys.argv[3:]:
            d = json.load(open(f))
            assert out.setdefault("params", d["params"]) == d["params"], "params differ between scene files"
            out.update({k: v for k, v in d.items() if k in SCENES})
        assert set(SCENES) <= set(out), f"missing scenes: {set(SCENES) - set(out)}"
        out["summary"] = summary(out)
        json.dump(out, open(sys.argv[2], "w"), indent=1, default=float)
        print(json.dumps(out["summary"]))
    else:
        main(sys.argv[1], sys.argv[2], sys.argv[3:] or SCENES)
