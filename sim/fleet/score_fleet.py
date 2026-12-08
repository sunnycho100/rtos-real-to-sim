"""Sealed scorer for fleet runs: predicates and metrics from the robots' poses alone (docs/architecture-v2.md 2.4).

  python sim/fleet/score_fleet.py experiments/fleet/<id> --scenario sim/fleet/scenarios/<name>.json
  python sim/fleet/score_fleet.py                       self-check

Reads <dir>/raw/seed_NN.json (written by run_fleet.py: seed, robots, assign events, video, sheet, traj) and each
trajectory CSV (t, body, x, y, z, qw, qx, qy, qz at the control rate), plus <dir>/judge.json when present.
Writes <dir>/trials.jsonl and <dir>/metrics.json. Nothing here trusts the controller's own bookkeeping except which
robot was given which task: a task counts as done only when that robot's poses stay within reach_m of each of its
stops, in order, for the stop's dwell.

Per trial: all_tasks_done (inside time_limit_s), no_falls (base z never below fall_frac of its settled height),
no_collisions (centre distance never below the two body radii). Metrics: success_rate, throughput_tasks_per_hour
(tasks done over the time the last one finished, or the trial length if some never did), per robot, min separation,
collisions and near misses (entries below radii and below radii + near_miss_margin_m that stayed clear of the
radii), falls (robots), idle_share (robot time not moving and not dwelling, up to that same end time).
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ARTIFACTS = os.environ.get("RTOS_ARTIFACTS", os.path.expanduser(
    "~/rtos-artifacts"))


def resolve(path):
    if path.startswith("$RTOS_ARTIFACTS/"):
        return os.path.join(ARTIFACTS, path[len("$RTOS_ARTIFACTS/"):])
    return path if os.path.isabs(path) else os.path.join(ROOT, path)


def read_traj(path):
    """{body: (t, xyz)} from a t,body,x,y,z,qw,qx,qy,qz CSV."""
    rows = {}
    with open(path) as f:
        next(f)
        for line in f:
            t, body, x, y, z = line.strip().split(",")[:5]
            rows.setdefault(body, []).append((float(t), float(x), float(y), float(z)))
    return {b: (np.array([r[0] for r in v]), np.array([r[1:] for r in v])) for b, v in rows.items()}


def _runs(mask):
    """(start, end) index pairs of True stretches, end exclusive."""
    d = np.diff(np.r_[0, mask.astype(int), 0])
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def task_done_time(t, xy, stops, stations, reach, t_from=0.0):
    """Time the robot finished the last stop (stops in order, each held for its dwell), the dwell windows, or None."""
    windows, now = [], t_from
    for name in stops:
        sx, sy, dwell = stations[name]
        near = (np.hypot(xy[:, 0] - sx, xy[:, 1] - sy) < reach) & (t >= now)
        hit = None
        for a, b in _runs(near):
            if t[b - 1] - t[a] >= dwell - 0.1:  # 0.1 s for the control-rate sampling
                end = max(a, np.searchsorted(t, t[a] + dwell - 0.1))
                hit = (t[a], t[min(end, len(t) - 1)])
                break
        if hit is None:
            return None, windows
        windows.append(hit)
        now = hit[1]
    return now, windows


def score_trial(raw, scen):
    traj = read_traj(resolve(raw["traj"]))
    bodies = [r["body"] for r in raw["robots"]]
    radius = {r["body"]: scen["body_radius_m"][r["kind"]] for r in raw["robots"]}
    th = scen["thresholds"]
    reach, limit = scen["reach_m"], scen["time_limit_s"]
    t = traj[bodies[0]][0]
    n = min(len(traj[b][0]) for b in bodies)
    t = t[:n]
    P = {b: traj[b][1][:n] for b in bodies}

    owner = {e["task"]: e["robot"] for e in raw["assign"]}  # last assignment wins
    done, dwell_mask = {}, {b: np.zeros(n, bool) for b in bodies}
    for k, task in enumerate(scen["tasks"]):
        if k not in owner:
            continue
        b = bodies[owner[k]]
        t0 = next(e["t"] for e in raw["assign"] if e["task"] == k and e["robot"] == owner[k])
        tk, wins = task_done_time(t, P[b][:, :2], task["stops"], scen["stations"], reach, t0)
        for a, z in wins:
            dwell_mask[b] |= (t >= a) & (t <= z)
        if tk is not None and tk <= limit:
            done[k] = tk
    all_done = len(done) == len(scen["tasks"])
    end = max(done.values()) if all_done else min(t[-1], limit)

    fell = 0
    for b in bodies:
        z = P[b][:, 2]
        ref = np.median(z[(t >= 0.5) & (t <= 2.0)]) if ((t >= 0.5) & (t <= 2.0)).any() else z[0]
        fell += bool((z[t > 2.0] < th["fall_frac"] * ref).any())

    min_sep, collisions, near = math.inf, 0, 0
    for i in range(len(bodies)):
        for j in range(i):
            d = np.hypot(*(P[bodies[i]][:, :2] - P[bodies[j]][:, :2]).T)
            lim = radius[bodies[i]] + radius[bodies[j]]
            min_sep = min(min_sep, float(d.min()))
            collisions += len(_runs(d < lim))
            near += sum(1 for a, z in _runs(d < lim + th["near_miss_margin_m"]) if d[a:z].min() >= lim)

    win = max(1, int(round(th["idle_window_s"] / max(t[1] - t[0], 1e-6))))
    idle = total = 0
    for b in bodies:
        xy = P[b][:, :2]
        speed = np.r_[np.full(win, np.inf), np.hypot(*(xy[win:] - xy[:-win]).T) / (t[win:] - t[:-win])]
        speed[:win] = speed[win] if n > win else 0.0
        keep = t <= end
        idle += int(((speed < th["idle_speed_mps"]) & ~dwell_mask[b] & keep).sum())
        total += int(keep.sum())

    preds = {"all_tasks_done": all_done, "no_falls": fell == 0, "no_collisions": collisions == 0}
    return {"seed": raw["seed"], "success": all(preds.values()), "predicates": preds,
            "tasks_done": len(done), "end_s": round(float(end), 2),
            "task_done_s": {str(k): round(float(v), 2) for k, v in sorted(done.items())},
            "throughput_tasks_per_hour": float(len(done) / (end / 3600)) if end > 0 else 0.0,
            "min_separation_m": round(min_sep, 3) if len(bodies) > 1 else None, "collisions": collisions, "near_misses": near, "falls": fell,
            "idle_share": round(idle / total, 4) if total else 0.0, "n_robots": len(bodies),
            "steps": raw.get("steps"), "sim_seconds": raw.get("sim_seconds"),
            "video": raw["video"], "sheet": raw["sheet"], "traj": raw["traj"]}


def score(run_dir, scen_path):
    scen = json.load(open(scen_path))
    raw_dir = os.path.join(run_dir, "raw")
    raws = [json.load(open(os.path.join(raw_dir, f))) for f in sorted(os.listdir(raw_dir)) if f.endswith(".json")]
    trials = [score_trial(r, scen) for r in sorted(raws, key=lambda r: r["seed"])]
    jp = os.path.join(run_dir, "judge.json")
    if os.path.isfile(jp):
        judge = {j["seed"]: j for j in json.load(open(jp))}
        for tr in trials:
            if tr["seed"] in judge:
                tr["judge"] = judge[tr["seed"]]
    with open(os.path.join(run_dir, "trials.jsonl"), "w") as f:
        f.write("".join(json.dumps(tr) + "\n" for tr in trials))
    n = len(trials)
    mean = lambda k: round(float(np.mean([tr[k] for tr in trials])), 4)
    first = raws[0] if raws else {}
    m = {"run_id": os.path.basename(os.path.abspath(run_dir)), "script": "sim/fleet/score_fleet.py",
         "commit": first.get("commit"), "scene": scen["name"], "split": "seeds", "n_trials": n,
         "seeds": [tr["seed"] for tr in trials], "backend": first.get("backend"),
         "allocation": first.get("allocation"), "n_robots": trials[0]["n_robots"] if trials else 0,
         "n_tasks": len(scen["tasks"]),
         "n_success": sum(tr["success"] for tr in trials), "success_rate": sum(tr["success"] for tr in trials) / n if n else 0.0,
         "throughput_tasks_per_hour": mean("throughput_tasks_per_hour"),
         "min_separation_m": min(tr["min_separation_m"] for tr in trials) if n and trials[0]["n_robots"] > 1 else None,
         "mean_min_separation_m": mean("min_separation_m") if n and trials[0]["n_robots"] > 1 else None,
         "collisions": sum(tr["collisions"] for tr in trials), "near_misses": sum(tr["near_misses"] for tr in trials),
         "falls": sum(tr["falls"] for tr in trials), "idle_share": mean("idle_share"),
         "tasks_done_share": round(sum(tr["tasks_done"] for tr in trials) / (n * len(scen["tasks"])), 4) if n else 0.0,
         "mean_end_s": mean("end_s")}
    m["throughput_per_robot"] = round(m["throughput_tasks_per_hour"] / m["n_robots"], 4) if m["n_robots"] else 0.0
    for k, v in (("all_tasks_done", "n_all_tasks_done"), ("no_falls", "n_no_falls"), ("no_collisions", "n_no_collisions")):
        m[v] = sum(tr["predicates"][k] for tr in trials)
    judged = [tr for tr in trials if "success_by_video" in tr.get("judge", {})]
    if judged:
        dis = [tr["seed"] for tr in judged if tr["judge"]["success_by_video"] != tr["success"]]
        m.update(judge_agree=len(judged) - len(dis), judge_disagree_seeds=dis)
    with open(os.path.join(run_dir, "metrics.json"), "w") as f:
        json.dump(m, f, indent=1)
    return m


def _selfcheck():
    import tempfile
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "raw"))
    scen = {"name": "t", "stations": {"a": [2.0, 0.0, 1.0], "b": [4.0, 0.0, 0.0]},
            "tasks": [{"stops": ["a", "b"]}, {"stops": ["b"]}], "body_radius_m": {"h1": 0.3},
            "reach_m": 0.5, "time_limit_s": 20,
            "thresholds": {"fall_frac": 0.5, "near_miss_margin_m": 0.3, "idle_speed_mps": 0.1, "idle_window_s": 0.5}}
    sp = os.path.join(d, "s.json")
    json.dump(scen, open(sp, "w"))
    t = np.arange(0, 10, 0.02)
    # robot 0: walks to a (2 s), dwells 1.5 s, walks on to b; robot 1 stands still at y=2 then falls at t=8
    x0 = np.where(t < 3.5, np.minimum(t, 2.0), np.minimum(2.0 + (t - 3.5), 4.0))
    z1 = np.where(t < 8, 1.0, 0.2)
    with open(os.path.join(d, "traj.csv"), "w") as f:
        f.write("t,body,x,y,z,qw,qx,qy,qz\n")
        for i, ti in enumerate(t):
            f.write(f"{ti:.2f},h1_0,{x0[i]:.3f},0,1.0,1,0,0,0\n{ti:.2f},h1_1,4.0,0.45,{z1[i]:.3f},1,0,0,0\n")
    raw = {"seed": 0, "robots": [{"body": "h1_0", "kind": "h1"}, {"body": "h1_1", "kind": "h1"}],
           "assign": [{"t": 0.0, "robot": 0, "task": 0}], "traj": os.path.join(d, "traj.csv"),
           "video": "v.mp4", "sheet": "s.jpg", "backend": "kin"}
    json.dump(raw, open(os.path.join(d, "raw", "seed_00.json"), "w"))
    m = score(d, sp)
    tr = json.loads(open(os.path.join(d, "trials.jsonl")).readline())
    assert tr["task_done_s"] == {"0": 5.02}, tr["task_done_s"]  # a held 1 s, then within 0.5 m of b from t=5.02
    assert tr["predicates"] == {"all_tasks_done": False, "no_falls": False, "no_collisions": False}, tr["predicates"]
    assert tr["falls"] == 1 and tr["collisions"] == 1 and tr["near_misses"] == 0, tr
    assert abs(tr["min_separation_m"] - 0.45) < 1e-9 and tr["end_s"] == 9.98
    assert m["n_success"] == 0 and m["n_trials"] == 1 and m["tasks_done_share"] == 0.5
    # idle: robot 1 never moves (all idle); robot 0 idles only after reaching b, minus its dwell at a
    assert 0.6 < tr["idle_share"] < 0.8, tr["idle_share"]
    # task 1 given to robot 1, which stands at b: done at once; no falls if it stays up
    raw["assign"].append({"t": 0.0, "robot": 1, "task": 1})
    json.dump(raw, open(os.path.join(d, "raw", "seed_00.json"), "w"))
    tr = score_trial(raw, scen)
    assert tr["predicates"]["all_tasks_done"] and tr["end_s"] == 5.02, tr
    print("ok")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        _selfcheck()
    else:
        import argparse
        ap = argparse.ArgumentParser()
        ap.add_argument("run_dir")
        ap.add_argument("--scenario", required=True)
        a = ap.parse_args()
        print(json.dumps(score(a.run_dir, a.scenario)))
