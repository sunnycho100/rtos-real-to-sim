"""IPPO on the point-mass delivery env with card 20's skrl settings, and the export that puts a policy's rollouts in
front of the sealed fleet scorer next to scripted nearest-first, on the sealed grid_deliveries seeds.

  python sim/fleet/marl/train.py train OUT --timesteps 60000 --num-envs 2048 --seed 42 --device cuda [--entropy 0.01] [--progress 1.0]
  python sim/fleet/marl/train.py export CARD_DIR scripted|CHECKPOINT [--seeds 0-9]

export writes, as run_fleet.py does: CARD_DIR/raw/seed_NN.json, and seed_NN.mp4 plus seed_NN_traj.csv under
$RTOS_ARTIFACTS/evidence/<card id>/. Rows are written at run_fleet's 50 Hz (straight lines between the env's 5 Hz
states, which is how the point masses move); then score with sim/fleet/score_fleet.py CARD_DIR --scenario
sim/fleet/scenarios/grid_deliveries.json.
"""
import argparse
import json
import math
import os
import sys

import torch
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from delivery_env import DT, DeliveryEnv, rollout, sample_starts, scripted  # noqa: E402
import reach_env  # noqa: E402

SCEN = os.path.join(os.path.dirname(HERE), "scenarios", "grid_deliveries.json")


def make_runner(env, seed, timesteps, out, entropy=None, algo="ippo"):
    from skrl.envs.wrappers.torch import wrap_env
    from skrl.utils.runner.torch import Runner
    cfg = yaml.safe_load(open(os.path.join(HERE, "ippo_cfg.yaml")))
    cfg["seed"], cfg["trainer"]["timesteps"] = seed, timesteps
    cfg["agent"]["experiment"]["directory"] = out
    if algo == "mappo":  # centralised value function on the 32-number state; policy and value stop sharing a trunk
        cfg["agent"]["class"], cfg["models"]["separate"] = "MAPPO", True
        cfg["models"]["value"]["network"][0]["input"] = "STATES"
        cfg["agent"]["state_preprocessor"] = "RunningStandardScaler"
    if entropy is not None:  # the one setting card 27 changes from card 20's
        cfg["agent"]["entropy_loss_scale"] = entropy
    return Runner(wrap_env(env, wrapper="isaaclab-multi-agent"), cfg)


def train(a):
    torch.manual_seed(a.seed)
    env = (reach_env.ReachEnv(num_envs=a.num_envs, device=a.device) if a.env == "reach"
           else DeliveryEnv(num_envs=a.num_envs, device=a.device, progress_w=a.progress, swept_contact=a.swept_contact))
    env.gen.manual_seed(a.seed)
    make_runner(env, a.seed, a.timesteps, os.path.abspath(a.out), a.entropy, a.algo).run("train")


def trained_policy(ckpt, device="cpu", env_cls=DeliveryEnv, algo="ippo"):
    """Deterministic (mean) actions of a saved IPPO agent, as a policy(env, obs) for rollout()."""
    runner = make_runner(env_cls(num_envs=1, device=device), 0, 1, "/tmp/unused", algo=algo)
    agent = runner.agent
    agent.load(ckpt)
    agent.enable_training_mode(False, apply_to_models=True)

    def act(env, obs):
        with torch.no_grad():
            _, out = agent.act(obs, {k: None for k in obs}, timestep=0, timesteps=1)
        return {k: out[k]["mean_actions"] for k in obs}
    return act


def export(a):
    import run_fleet
    scen = json.load(open(SCEN.replace("grid_deliveries.json", "grid_deliveries_2dock.json") if a.two_dock else SCEN))
    lo, hi = (int(x) for x in a.seeds.split("-"))
    cbs_mode = a.policy[4:] if a.policy.startswith("cbs-") else None  # "given" or "joint"
    policy = None if cbs_mode else ((lambda env, obs: scripted(env)) if a.policy == "scripted" else trained_policy(a.policy, algo=a.algo))
    rid = os.path.basename(os.path.abspath(a.card))
    base = os.path.join(run_fleet.ARTIFACTS, "evidence", rid)
    for seed in range(lo, hi + 1):
        robots = run_fleet.sample_robots(scen, seed, 2)
        assert all(abs(r["x"] - p[0]) < 1e-5 and abs(r["y"] - p[1]) < 1e-5 for r, p in zip(robots, sample_starts(seed).tolist()))
        queues = None
        if cbs_mode:
            import cbs_plan
            cbs_plan.MARGIN, cbs_plan.TWO_DOCK = a.margin, a.two_dock
            q0 = None
            if cbs_mode == "given":  # the robots get the tasks the scripted rule gave them
                q0 = [[e["task"] for e in rollout(lambda env, obs: scripted(env), seed, two_dock=a.two_dock, alloc=a.alloc)[1] if e["robot"] == i] for i in range(2)]
            trajs, queues = cbs_plan.plan(sample_starts(seed).tolist(), q0, cbs_mode)
            assert trajs is not None, f"no conflict-free plan for seed {seed}"
            policy = cbs_plan.policy(trajs)
        rows5, assign, _, info = rollout(policy, seed, queues=queues, two_dock=a.two_dock, alloc=a.alloc)
        cam, rows = run_fleet.TopDown(scen, robots), []
        steps = [rows5[k:k + 2] for k in range(0, len(rows5), 2)]  # per env step: (h1 row, go2 row)
        yaw = [r["yaw"] for r in robots]
        for (s0, s1) in zip(steps, steps[1:]):
            t0, n = s0[0][0], round((s1[0][0] - s0[0][0]) / run_fleet.CTRL_DT)
            for i in range(2):
                dx, dy = s1[i][2] - s0[i][2], s1[i][3] - s0[i][3]
                if math.hypot(dx, dy) > 1e-3:
                    yaw[i] = math.atan2(dy, dx)
            for k in range(max(n, 1)):
                f, t = k / max(n, 1), round(t0 + k * run_fleet.CTRL_DT, 3)
                pose = [(s0[i][2] + f * (s1[i][2] - s0[i][2]), s0[i][3] + f * (s1[i][3] - s0[i][3]), yaw[i]) for i in range(2)]
                for r, p in zip(robots, pose):
                    rows.append((t, r["body"], p[0], p[1], run_fleet.SPAWN_Z[r["kind"]], math.cos(p[2] / 2), 0, 0, math.sin(p[2] / 2)))
                cam(t, pose)
        tag = f"seed_{seed:02d}"
        run_fleet.write_video(cam.frames, os.path.join(base, f"{tag}.mp4"))
        run_fleet.write_traj(rows, os.path.join(base, f"{tag}_traj.csv"))
        raw = {"seed": seed, "backend": "pointmass", "allocation": ("cbs-" + cbs_mode if cbs_mode else (a.alloc if a.two_dock else "nearest")), "policy": a.policy,
               "commit": os.environ.get("FLEET_COMMIT"), "robots": robots, "assign": assign, "stalls": [],
               "steps": len(rows) // 2, "sim_seconds": round(rows[-1][0], 2),
               "video": f"$RTOS_ARTIFACTS/evidence/{rid}/{tag}.mp4", "traj": f"$RTOS_ARTIFACTS/evidence/{rid}/{tag}_traj.csv",
               "sheet": os.path.relpath(os.path.join(a.card, "evidence", f"{tag}_sheet.jpg"), run_fleet.ROOT),
               "frame_t": cam.frame_t, "env_info": info}
        os.makedirs(os.path.join(a.card, "raw"), exist_ok=True)
        json.dump(raw, open(os.path.join(a.card, "raw", f"{tag}.json"), "w"), indent=1)
        print(tag, info, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("out")
    t.add_argument("--timesteps", type=int, default=60000)
    t.add_argument("--num-envs", type=int, default=2048)
    t.add_argument("--seed", type=int, default=42)
    t.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    t.add_argument("--entropy", type=float, default=None, help="override agent.entropy_loss_scale (card 20: 0.0)")
    t.add_argument("--swept-contact", action="store_true", help="charge the contact penalty on the closest approach inside each step")
    t.add_argument("--algo", choices=["ippo", "mappo"], default="ippo")
    t.add_argument("--progress", type=float, default=0.1, help="weight of the per-agent progress reward (cards 23-30: 0.1)")
    t.add_argument("--env", default="delivery", choices=["delivery", "reach"], help="reach: pipeline sanity task (reach_env.py)")
    r = sub.add_parser("evalreach")
    r.add_argument("checkpoint")
    r.add_argument("out")
    e = sub.add_parser("export")
    e.add_argument("card")
    e.add_argument("policy")
    e.add_argument("--seeds", default="0-9")
    e.add_argument("--algo", choices=["ippo", "mappo"], default="ippo")
    e.add_argument("--two-dock", action="store_true", help="the grid_deliveries_2dock layout: odd tasks load at the second dock")
    e.add_argument("--alloc", choices=["order", "nearest", "nearest_free"], default="order", help="scripted task rule (and the split cbs-given copies)")
    e.add_argument("--margin", type=float, default=0.02, help="cbs planners: clearance kept beyond the 0.65 m contact, metres")
    a = ap.parse_args()
    if a.cmd == "evalreach":  # pipeline sanity metrics from the trained reach policy, written as metrics.json
        m = reach_env.evaluate(trained_policy(a.checkpoint, env_cls=reach_env.ReachEnv))
        json.dump({"script": "sim/fleet/marl/train.py evalreach", **m}, open(a.out, "w"), indent=1)
        print(m)
    else:
        train(a) if a.cmd == "train" else export(a)
