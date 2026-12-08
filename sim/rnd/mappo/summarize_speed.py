"""metrics.json for rnd card 20261208-07 (MAPPO vs IPPO learning speed on the Shadow Hand handover), run inside the job.

  python summarize_speed.py RUN_DIR RUN_ID

Reads skrl's tensorboard events under RUN_DIR/<ARM>_<SEED>/logs/skrl/shadow_hand_over/*/. Uses Info / dist_goal (mean
object-to-goal distance over the 2048 envs, logged as a tensor; card 06 found the env's success_rate is a float that skrl
does not log). Per run: steps_to_0p1 = first timestep at which the 3-point running mean of dist_goal is below 0.1 m (the
env's success threshold), final_dist_goal = mean of the last 3 points, env steps per second. Per arm: means over seeds.
"""
import glob
import json
import os
import sys

from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

run, rid = sys.argv[1], sys.argv[2]
NUM_ENVS, THRESH = 2048, 0.1


def one(path):
    ea = EventAccumulator(path, size_guidance={"scalars": 0})
    ea.Reload()
    if "Info / dist_goal" not in ea.Tags()["scalars"]:
        return None
    s = ea.Scalars("Info / dist_goal")
    st, v, wt = [e.step for e in s], [e.value for e in s], [e.wall_time for e in s]
    rm = [sum(v[max(0, i - 2):i + 1]) / len(v[max(0, i - 2):i + 1]) for i in range(len(v))]
    cross = next((st[i] for i in range(len(rm)) if rm[i] < THRESH), None)
    rew = [e.value for e in ea.Scalars("Reward / Total reward (mean)")]
    return {"steps_to_0p1": cross, "final_dist_goal": sum(v[-3:]) / len(v[-3:]), "first_dist_goal": v[0],
            "final_reward": sum(rew[-3:]) / len(rew[-3:]), "last_timestep": st[-1],
            "env_steps_per_s": (st[-1] - st[0]) * NUM_ENVS / max(wt[-1] - wt[0], 1e-6)}


m = {"run_id": rid, "script": "sim/rnd/mappo/summarize_speed.py", "scene": "Isaac-Shadow-Hand-Over-Direct-v0",
     "split": "training curves, 2048 envs", "num_envs": NUM_ENVS, "threshold_m": THRESH, "runs": {}}
for d in sorted(glob.glob(os.path.join(run, "*_*", "logs", "skrl", "shadow_hand_over", "*", ""))):
    key = d.split(os.sep)[len(run.rstrip(os.sep).split(os.sep))]
    r = one(d)
    if r:
        m["runs"][key] = r
seeds = sorted({k.split("_")[1] for k in m["runs"]})
m["seeds"] = [int(x) for x in seeds]
m["n_trials"] = len(m["runs"])
for arm in ("MAPPO", "IPPO"):
    rs = [r for k, r in m["runs"].items() if k.startswith(arm + "_")]
    a = arm.lower()
    m[f"{a}_n_runs"] = len(rs)
    if rs:
        crossed = [r["steps_to_0p1"] for r in rs if r["steps_to_0p1"] is not None]
        m[f"{a}_steps_to_0p1"] = sum(crossed) / len(crossed) if len(crossed) == len(rs) else None
        m[f"{a}_final_dist_goal"] = sum(r["final_dist_goal"] for r in rs) / len(rs)
        m[f"{a}_env_steps_per_s"] = sum(r["env_steps_per_s"] for r in rs) / len(rs)
if m.get("mappo_steps_to_0p1") and m.get("ippo_steps_to_0p1"):
    m["steps_ratio_mappo_over_ippo"] = m["mappo_steps_to_0p1"] / m["ippo_steps_to_0p1"]
if "mappo_final_dist_goal" in m and "ippo_final_dist_goal" in m:
    m["final_dist_delta_mappo_minus_ippo"] = m["mappo_final_dist_goal"] - m["ippo_final_dist_goal"]
try:
    vram = [int(l.split(",")[1]) for l in open(os.path.join(run, "vram_total.csv")) if l.strip().split(",")[1].isdigit()]
    m["peak_vram_gb"] = max(vram) / 1024
except Exception:
    m["peak_vram_gb"] = None
m["gpu"] = open(os.path.join(run, "gpu.txt")).read().strip() if os.path.exists(os.path.join(run, "gpu.txt")) else None
m["videos"] = sorted(os.path.relpath(p, run) for p in glob.glob(os.path.join(run, "**", "*.mp4"), recursive=True))
m["attempts"] = open(os.path.join(run, "attempts.log")).read().split("\n") if os.path.exists(os.path.join(run, "attempts.log")) else []
json.dump(m, open(os.path.join(run, "metrics.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in m.items() if k != "runs"}, indent=1))
