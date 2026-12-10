"""Bridge floor for the LaCAM3 and CCBS cards: how long each robot needs for the task queue a finished card gave it when it
runs alone through lacam_plan's grid (1 m cells, 1.8 s steps, quantised dwells) or ccbs_plan's roadmap at one speed. The slowest robot's time is the end time
no planner on this bridge can beat on that split; the gap between it and the card's end time is the conflicts' cost.

  python sim/fleet/marl/bridge_floor.py QUEUES_CARD_DIR OUT.json --scenario sim/fleet/scenarios/grid_deliveries_2dock.json --robots 3 --seeds 0-9
Reads the queues from QUEUES_CARD_DIR/raw/seed_NN.json (assign events). Not a scored arm.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import ccbs_plan  # noqa: E402
import lacam_plan  # noqa: E402
import nsim  # noqa: E402
import run_fleet  # noqa: E402


def main(a):
    scen = json.load(open(a.scenario))
    lo, hi = (int(x) for x in a.seeds.split("-"))
    out = {}
    for seed in range(lo, hi + 1):
        robots = run_fleet.sample_robots(scen, seed, a.robots)
        ev = json.load(open(os.path.join(a.queues, "raw", f"seed_{seed:02d}.json")))["assign"]
        times = []
        for i, r in enumerate(robots):
            q = [e["task"] for e in ev if e["robot"] == i]
            sim = nsim.from_scenario(scen, [r], "order", [q])
            sim.k = len(q)  # the solo robot's own tasks only
            if a.planner == "ccbs":
                ctl = ccbs_plan.Controller(sim, [v[:2] for v in scen["stations"].values()])
            else:
                ctl = lacam_plan.Controller(sim, lacam_plan.Grid([v[:2] for v in scen["stations"].values()], [(r["x"], r["y"])]))
            _, _, info = nsim.rollout(sim, ctl)
            times.append(info["t"] if info["done"] == len(q) else None)
        out[str(seed)] = {"solo_s": times, "floor_s": max(t for t in times if t is not None) if all(t is not None for t in times) else None}
        print(seed, out[str(seed)], flush=True)
    json.dump(out, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("queues")
    ap.add_argument("out")
    ap.add_argument("--scenario", required=True)
    ap.add_argument("--robots", type=int, default=3)
    ap.add_argument("--seeds", default="0-9")
    ap.add_argument("--planner", choices=["lacam", "ccbs"], default="lacam", help="the bridge each robot runs alone through")
    main(ap.parse_args())
