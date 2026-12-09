"""Per-seed release analysis of an isaac_t1.py run against a baseline run on the same seeds; adds the numbers to metrics.json.

  python sim/manip/release_stats.py experiments/manip/<run> --baseline experiments/manip/<baseline run>

Uses trials.jsonl only: final_xy_err_m per seed in both runs, and the run's release record (TCP at the open command,
cube at rest). Release height is the TCP height at the open command above the cube's resting centre.
"""
import argparse
import json
import os
import statistics as st


def ranks(v):
    order = sorted(range(len(v)), key=v.__getitem__)
    r = [0] * len(v)
    for i, k in enumerate(order):
        r[k] = i
    return r


def stats(run, base):
    b = {t["seed"]: t["final_xy_err_m"] for t in base}
    run = [t for t in run if t["seed"] in b and t.get("release")]
    new, old = [t["final_xy_err_m"] for t in run], [b[t["seed"]] for t in run]
    aim, slide = [t["release"]["tcp_aim_err_m"] for t in run], [t["release"]["slide_m"] for t in run]
    height = [t["release"]["tcp_at_open"][2] - t["release"]["cube_rest"][2] for t in run]
    diff = [n - o for n, o in zip(new, old)]
    r = lambda x, y: round(st.correlation(x, y), 3)
    return {"paired_n": len(run), "paired_err_diff_mean_m": round(st.mean(diff), 4), "paired_err_diff_sd_m": round(st.stdev(diff), 4),
            "baseline_mean_final_xy_err_m": round(st.mean(old), 4), "spearman_err_vs_baseline": r(ranks(new), ranks(old)),
            "pearson_err_vs_aim": r(new, aim), "pearson_err_vs_slide": r(new, slide),
            "pearson_aim_vs_release_height": r(aim, height),
            "release_height_m_by_seed": {str(t["seed"]): round(h, 4) for t, h in zip(run, height)},
            "final_xy_err_m_by_seed": {str(t["seed"]): [n, o] for t, n, o in zip(run, new, old)},  # [run, baseline]
            **({"pearson_err_vs_rise": r(new, [t["release"]["cube_move_in_rise_m"] for t in run])}
               if all("cube_move_in_rise_m" in t["release"] for t in run) else {})}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--baseline", required=True)
    a = ap.parse_args()
    load = lambda d: [json.loads(x) for x in open(os.path.join(d, "trials.jsonl")) if x.strip()]
    s = stats(load(a.run), load(a.baseline))
    s["baseline_run"] = os.path.basename(os.path.abspath(a.baseline))
    p = os.path.join(a.run, "metrics.json")
    m = json.load(open(p))
    m["release_stats"] = s
    json.dump(m, open(p, "w"), indent=1)
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    if os.environ.get("SELFCHECK"):
        t = lambda s, e, z: {"seed": s, "final_xy_err_m": e, "release": {"tcp_aim_err_m": e / 2, "slide_m": e,
                             "tcp_at_open": [0, 0, 0.775 + z], "cube_rest": [0, 0, 0.775]}}
        out = stats([t(0, 0.01, 0.01), t(1, 0.03, 0.05), t(2, 0.02, 0.02)], [t(0, 0.02, 0), t(1, 0.04, 0), t(2, 0.03, 0)])
        assert out["paired_err_diff_mean_m"] == -0.01 and out["spearman_err_vs_baseline"] == 1.0, out
        assert out["release_height_m_by_seed"]["1"] == 0.05 and out["pearson_err_vs_aim"] == 1.0, out
        assert out["final_xy_err_m_by_seed"]["1"] == [0.03, 0.04] and "pearson_err_vs_rise" not in out, out
        print("ok")
    else:
        main()
