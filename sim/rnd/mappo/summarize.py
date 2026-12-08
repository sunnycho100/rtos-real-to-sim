"""metrics.json for the rnd MAPPO vs IPPO probe from skrl's tensorboard logs (run inside the job).

  python summarize.py RUN_DIR RUN_ID

Per arm: success rate (Isaac Lab's Metrics/success_rate: share of finished episodes whose object came within 0.1 m of
the goal) and mean total reward, both as the mean of the last 3 logged points, plus env steps reached and env steps per
second. The head-to-head compares the arms at the same env step: the last step both reached.
"""
import glob
import json
import os
import subprocess
import sys

from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

run, rid = sys.argv[1], sys.argv[2]
NUM_ENVS = 2048  # ShadowHandOverEnvCfg scene.num_envs


def series(arm):
    d = glob.glob(os.path.join(run, "logs", "skrl", "shadow_hand_over", f"*_{arm}_torch"))
    if not d:
        return None
    ea = EventAccumulator(d[0], size_guidance={"scalars": 0})
    ea.Reload()
    tags = ea.Tags()["scalars"]
    pick = lambda key: next((t for t in tags if key in t), None)
    out = {"tags": tags}
    for name, key in (("success", "success_rate"), ("reward", "Total reward (mean)")):
        t = pick(key)
        out[name] = [(e.step, e.value, e.wall_time) for e in ea.Scalars(t)] if t else []
    return out


def at(s, step):
    pts = [v for st, v, _ in s if st <= step]
    return sum(pts[-3:]) / len(pts[-3:]) if pts else None


m = {"run_id": rid, "script": "sim/rnd/mappo/summarize.py", "scene": "Isaac-Shadow-Hand-Over-Direct-v0",
     "split": "train, seed 42, 2048 envs", "n_trials": 1, "seeds": [42], "num_envs": NUM_ENVS}
arms = {a: series(a) for a in ("mappo", "ippo")}
last = {a: (s["success"][-1][0] if s and s["success"] else 0) for a, s in arms.items()}
common = min(last.values())
for a, s in arms.items():
    if not s or not s["success"]:
        m[f"{a}_ok"] = False
        continue
    st = [x[0] for x in s["success"]]
    wt = [x[2] for x in s["success"]]
    m.update({f"{a}_ok": True, f"{a}_success_rate": at(s["success"], st[-1]), f"{a}_reward": at(s["reward"], st[-1]),
              f"{a}_success_first": s["success"][0][1], f"{a}_timesteps": st[-1],
              f"{a}_env_steps": st[-1] * NUM_ENVS,
              f"{a}_env_steps_per_s": (st[-1] - st[0]) * NUM_ENVS / max(wt[-1] - wt[0], 1e-6),
              f"{a}_success_at_common_step": at(s["success"], common)})
m["common_timestep"] = common
if m.get("mappo_ok") and m.get("ippo_ok"):
    m["success_delta_mappo_minus_ippo"] = m["mappo_success_at_common_step"] - m["ippo_success_at_common_step"]
try:
    vram = [int(l.split(",")[1]) for l in open(os.path.join(run, "vram_total.csv")) if l.strip().split(",")[1].isdigit()]
    m["peak_vram_gb"] = max(vram) / 1024
except Exception:
    m["peak_vram_gb"] = None
m["gpu"] = open(os.path.join(run, "gpu.txt")).read().strip()
m["videos"] = sorted(os.path.relpath(p, run) for p in glob.glob(os.path.join(run, "**", "*.mp4"), recursive=True))
m["tags_seen"] = arms["mappo"]["tags"] if arms.get("mappo") else []
json.dump(m, open(os.path.join(run, "metrics.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in m.items() if k != "tags_seen"}, indent=1))
