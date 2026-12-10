"""Run N robots on a grid_deliveries scenario in the point-mass abstraction (nsim.py) and write a card's raw records,
trajectories and video, ready for score_fleet.py and make_sheets.py.

  python sim/fleet/marl/nrobot_export.py CARD_DIR RULE --scenario sim/fleet/scenarios/grid_deliveries_2dock.json
         --robots 3 [--margin 0.10] [--samples 200] --seeds 0-9
RULE: lacam (LaCAM3 paths, nearest_free assignment), lacam-given (LaCAM3 paths on the split of --queues-from's raw records),
order, nearest, nearest_free (scripted), cbs-given (CBS paths on the nearest_free split), cbs-joint (CBS over the
given split plus --samples seeded random splits of the tasks).
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import numpy as np  # noqa: E402

import cbs_plan  # noqa: E402
import ccbs_plan  # noqa: E402
import lacam_plan  # noqa: E402
import nsim  # noqa: E402
import run_fleet  # noqa: E402


def main(a):
    scen = json.load(open(a.scenario))
    lo, hi = (int(x) for x in a.seeds.split("-"))
    rid = os.path.basename(os.path.abspath(a.card))
    base = os.path.join(run_fleet.ARTIFACTS, "evidence", rid)
    for seed in range(lo, hi + 1):
        robots = run_fleet.sample_robots(scen, seed, a.robots)
        cbs_plan.MAX_NODES = a.max_nodes
        cbs_plan.MARGIN, cbs_plan.VM = a.margin, [nsim.KINDS[r["kind"]][1] for r in robots]
        cbs_plan.RADII = [nsim.KINDS[r["kind"]][0] for r in robots]
        st = [(r["x"], r["y"]) for r in robots]
        queues = None
        if a.rule.startswith("cbs-"):
            two = any(t["stops"][0] == "dock2" for t in scen["tasks"])
            assert all((t["stops"][0] == "dock2") == (bool(k % 2) and two) for k, t in enumerate(scen["tasks"])), "planner expects odd tasks at dock2"
            cbs_plan.TWO_DOCK = two
            ref = nsim.from_scenario(scen, robots, "nearest_free")
            ev = nsim.rollout(ref, nsim.scripted)[1]
            q0 = [[e["task"] for e in ev if e["robot"] == i] for i in range(len(robots))]
            if a.rule == "cbs-given":
                trajs, queues = cbs_plan.plan(st, q0, "given", len(scen["tasks"]))
            else:
                trajs, queues = cbs_plan.plan(st, q0, "joint", len(scen["tasks"]), n_samples=a.samples, seed=seed)
            assert trajs is not None, f"no conflict-free plan for seed {seed}"
            policy = lambda sim, T=trajs: np.array([(cbs_plan.at(T[i], int(round(sim.t / nsim.DT)) + 1) - sim.pos[i]) / (sim.vmax[i] * nsim.DT) for i in range(sim.n)])  # noqa: E731
            sim = nsim.from_scenario(scen, robots, "order", queues)
        elif a.rule == "ccbs-given":  # CCBS paths on the split a finished card's raw record holds
            ev = json.load(open(os.path.join(a.queues_from, "raw", f"seed_{seed:02d}.json")))["assign"]
            queues = [[e["task"] for e in ev if e["robot"] == i] for i in range(len(robots))]
            sim = nsim.from_scenario(scen, robots, "order", queues)
            policy = ccbs_plan.Controller(sim, [v[:2] for v in scen["stations"].values()])
        elif a.rule.startswith("lacam"):
            if a.rule == "lacam-given":  # the split a finished card's raw record holds (card 48: the joint search's)
                ev = json.load(open(os.path.join(a.queues_from, "raw", f"seed_{seed:02d}.json")))["assign"]
                queues = [[e["task"] for e in ev if e["robot"] == i] for i in range(len(robots))]
            sim = nsim.from_scenario(scen, robots, "nearest_free" if queues is None else "order", queues)
            grid = lacam_plan.Grid([v[:2] for v in scen["stations"].values()], st)
            policy = lacam_plan.Controller(sim, grid)
        else:
            policy, sim = nsim.scripted, nsim.from_scenario(scen, robots, a.rule)
        frames, assign, info = nsim.rollout(sim, policy)
        if a.rule == "ccbs-given":
            cd = min(float(np.linalg.norm(p[i] - p[j])) for t, p in frames for i in range(len(robots)) for j in range(i + 1, len(robots)))
            info.update(replans=policy.replans, failed_plans=policy.fail, min_centre_m=round(cd, 4))
        elif a.rule.startswith("lacam"):
            cd = min(float(np.linalg.norm(p[i] - p[j])) for t, p in frames if t >= 2 * lacam_plan.STEP_TICKS * nsim.DT
                     for i in range(len(robots)) for j in range(i + 1, len(robots)))
            info.update(replans=policy.replans, failed_plans=policy.fail, min_centre_m=round(cd, 4))
            assert cd >= lacam_plan.CELL / math.sqrt(2) - 1e-3, f"seed {seed}: centres {cd:.3f} m apart, the grid bridge's own guarantee is broken"
        cam, rows, yaw = run_fleet.TopDown(scen, robots), [], [r["yaw"] for r in robots]
        for (t0, p0), (t1, p1) in zip(frames, frames[1:]):
            n = max(round((t1 - t0) / run_fleet.CTRL_DT), 1)
            for i in range(len(robots)):
                d = p1[i] - p0[i]
                if math.hypot(*d) > 1e-3:
                    yaw[i] = math.atan2(d[1], d[0])
            for k in range(n):
                f, t = k / n, round(t0 + k * run_fleet.CTRL_DT, 3)
                pose = [(p0[i][0] + f * (p1[i][0] - p0[i][0]), p0[i][1] + f * (p1[i][1] - p0[i][1]), yaw[i]) for i in range(len(robots))]
                for r, p in zip(robots, pose):
                    rows.append((t, r["body"], p[0], p[1], run_fleet.SPAWN_Z[r["kind"]], math.cos(p[2] / 2), 0, 0, math.sin(p[2] / 2)))
                cam(t, pose)
        tag = f"seed_{seed:02d}"
        run_fleet.write_video(cam.frames, os.path.join(base, f"{tag}.mp4"))
        run_fleet.write_traj(rows, os.path.join(base, f"{tag}_traj.csv"))
        raw = {"seed": seed, "backend": "pointmass", "allocation": a.rule, "policy": a.rule, "commit": os.environ.get("FLEET_COMMIT"),
               "robots": robots, "assign": assign, "stalls": [], "steps": len(rows) // len(robots), "sim_seconds": round(rows[-1][0], 2),
               "video": f"$RTOS_ARTIFACTS/evidence/{rid}/{tag}.mp4", "traj": f"$RTOS_ARTIFACTS/evidence/{rid}/{tag}_traj.csv",
               "sheet": os.path.relpath(os.path.join(a.card, "evidence", f"{tag}_sheet.jpg"), run_fleet.ROOT),
               "frame_t": cam.frame_t, "env_info": info}
        os.makedirs(os.path.join(a.card, "raw"), exist_ok=True)
        json.dump(raw, open(os.path.join(a.card, "raw", f"{tag}.json"), "w"), indent=1)
        print(tag, info, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("card")
    ap.add_argument("rule", choices=["order", "nearest", "nearest_free", "cbs-given", "cbs-joint", "lacam", "lacam-given", "ccbs-given"])
    ap.add_argument("--queues-from", help="card dir whose raw assign events give the split for lacam-given")
    ap.add_argument("--scenario", required=True)
    ap.add_argument("--robots", type=int, default=3)
    ap.add_argument("--margin", type=float, default=0.10)
    ap.add_argument("--samples", type=int, default=200)
    ap.add_argument("--max-nodes", type=int, default=300, help="CBS high-level nodes before a split is given up")
    ap.add_argument("--seeds", default="0-9")
    main(ap.parse_args())
