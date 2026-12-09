"""SmolVLA (lerobot/smolvla_libero) on LIBERO through lerobot-eval 0.7.0, unchanged, plus a timer around the policy's
chunk forward and RTOS run outputs (same files as libero_eval.py and xvla_eval.py).

  python smolvla_eval.py <run_id> <lerobot-eval args...>      (smolvla_job.sh passes the args)

lerobot's LiberoEnv sets init state k on the k-th reset of a task's env (batch 1), waits 10 settle steps and stops the
rollout when LIBERO reports success; a successful video therefore ends on its success step, and its frame count is the
step count used for the common 220-step cap. Writes <run_id>/metrics.json, trials.jsonl, evidence/<name>_sheet.jpg,
videos/<name>.mp4, infer_ms.txt.
"""
import csv
import json
import os
import sys
import time

import cv2
import numpy as np
import torch
from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy
from lerobot.scripts import lerobot_eval

import contact_sheet  # harness/contact_sheet.py, in the job folder

COMMON_CAP = 220  # openpi's LIBERO-Spatial limit, the shortest of the three loops in card 16

run = sys.argv.pop(1)
os.makedirs(os.path.join(run, "evidence"), exist_ok=True)
os.makedirs(os.path.join(run, "videos"), exist_ok=True)
infer_ms = []
_chunk = SmolVLAPolicy._get_action_chunk


def timed_chunk(self, *a, **k):
    torch.cuda.synchronize()
    t = time.perf_counter()
    out = _chunk(self, *a, **k)
    torch.cuda.synchronize()
    infer_ms.append(1e3 * (time.perf_counter() - t))
    return out


SmolVLAPolicy._get_action_chunk = timed_chunk


def peak_vram(run):  # gpumem.py's whole-GPU samples (the job has the GPU to itself)
    p = os.path.join(run, "vram_total.csv")
    rows = list(csv.reader(open(p))) if os.path.exists(p) else []
    return max([int(r[1]) for r in rows if len(r) == 2 and r[1].strip().isdigit()] or [0])


t0 = time.time()
lerobot_eval.main()
eval_s = time.time() - t0
open(os.path.join(run, "infer_ms.txt"), "w").write("\n".join("%.1f" % x for x in infer_ms) + "\n")

out_dir = next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--output_dir="))
info = json.load(open(os.path.join(out_dir, "eval_info.json")))
trials, per_task = [], {}
for t in info["per_task"]:
    tid, m = int(t["task_id"]), t["metrics"]
    vids = m.get("video_paths", [])
    per_task["task_%d_success_rate" % tid] = float(np.mean(m["successes"]))
    for k, s in enumerate(m["successes"]):
        name = "t%d_ep%02d" % (tid, k)
        rec = {"seed": 100 * tid + k, "task_id": tid, "init_state": k, "success": bool(s),
               "predicates": {"libero_success": bool(s)}, "steps": None, "video": None, "sheet": None}
        if k < len(vids):
            dst = os.path.join(run, "videos", name + ".mp4")
            os.replace(vids[k], dst)
            n = int(cv2.VideoCapture(dst).get(cv2.CAP_PROP_FRAME_COUNT))
            sh = os.path.join(run, "evidence", name + "_sheet.jpg")
            contact_sheet.build(dst, sh, n - 1 if s else None)
            rec.update(steps=n, video="videos/%s.mp4" % name, sheet="evidence/%s_sheet.jpg" % name)
        # ponytail: frame count = policy steps to within one frame; exact enough for a 220-step cap
        rec["success_within_common_cap"] = bool(s) and rec["steps"] is not None and rec["steps"] <= COMMON_CAP
        trials.append(rec)

calls = infer_ms[1:]  # first call (CUDA warm-up) apart, as libero_eval.py
n_s = sum(t["success"] for t in trials)
n_c = sum(t["success_within_common_cap"] for t in trials)
metrics = {"run_id": run, "script": "sim/manip/policies/smolvla_eval.py", "policy": "lerobot/smolvla_libero",
           "scene": "libero_spatial", "n_trials": len(trials), "seeds": [t["seed"] for t in trials],
           "n_success": n_s, "success_rate": n_s / len(trials), "horizon_steps": 280,
           "n_success_within_common_cap": n_c, "success_rate_common_cap": n_c / len(trials),
           "common_cap_steps": COMMON_CAP, "n_videos": sum(t["video"] is not None for t in trials),
           "mean_steps_success": float(np.mean([t["steps"] for t in trials if t["success"] and t["steps"]] or [np.nan])),
           "infer_ms_mean": round(float(np.mean(calls)), 1) if calls else None,
           "infer_ms_median": round(float(np.median(calls)), 1) if calls else None,
           "infer_ms_p95": round(float(np.percentile(calls, 95)), 1) if calls else None,
           "infer_ms_first": round(infer_ms[0], 1) if infer_ms else None, "policy_calls": len(infer_ms),
           "eval_seconds": round(eval_s, 1), "peak_vram_mib": peak_vram(run), **per_task}
json.dump(metrics, open(os.path.join(run, "metrics.json"), "w"), indent=1)
with open(os.path.join(run, "trials.jsonl"), "w") as f:
    f.write("\n".join(json.dumps(t) for t in trials) + "\n")
print(json.dumps(metrics, indent=1))
