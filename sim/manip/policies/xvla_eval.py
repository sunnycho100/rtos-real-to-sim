"""X-VLA on LIBERO through X-VLA's own client (evaluation/libero/libero_client.py, unchanged), with RTOS run outputs.

  python xvla_eval.py <run_id> --suite libero_spatial --tasks 0,1,...,9 --trials 10 [--port 8000]

Runs in the rtos_openpi image's LIBERO python with the X-VLA repo's evaluation/libero on PYTHONPATH and X-VLA's deploy.py
server on localhost (chtc/xvla_job.sh). Episode k of a task: X-VLA's LIBEROEval._init_env (LIBERO fixed init state k, env
seed 42 + k + 100, 10 settle steps, absolute EEF controller), X-VLA's ClientModel (whole 30-action chunk, 6D to axis-angle,
proprio from its own last action) and X-VLA's horizon (800 for Spatial). The rollout loop below is _rollout's, step for step,
recording frames, steps and per-request latency. Writes trials.jsonl, metrics.json, evidence/<name>_sheet.jpg, videos/.
"""
import argparse
import json
import os
import sys
import time

import imageio
import numpy as np

import libero_client as xc  # X-VLA repo, evaluation/libero

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contact_sheet  # noqa: E402
from libero_eval import sha, vram_peaks  # noqa: E402

COMMON_CAP = 220  # openpi's LIBERO-Spatial step limit: success within it is reported for every policy
FPS = 20


class Timed(xc.ClientModel):
    ms = []

    def _post(self, payload):
        t0 = time.time()
        a = super()._post(payload)
        self.ms.append(1000 * (time.time() - t0))
        return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--suite", default="libero_spatial")
    ap.add_argument("--tasks", default="0,1,2,3,4,5,6,7,8,9")
    ap.add_argument("--trials", type=int, default=10)
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    run_id = os.path.basename(os.path.abspath(a.run))
    for d in ("evidence", "videos", "trials"):
        os.makedirs(os.path.join(a.run, d), exist_ok=True)
    horizon = xc.LIBERO_DATASETS_HORIZON[a.suite]
    ev = xc.LIBEROEval(task_suite_name=a.suite, eval_horizon=horizon, act_type="abs", num_episodes=a.trials, init_seed=42)
    suite = ev.task_suite_list[0]
    policy = Timed("localhost", a.port)
    trials, t_start = [], time.time()
    for task_id in [int(x) for x in a.tasks.split(",")]:
        for ep in range(a.trials):
            name = "t%d_ep%02d" % (task_id, ep)
            done_path = os.path.join(a.run, "trials", name + ".json")
            if os.path.exists(done_path):
                trials.append(json.load(open(done_path)))
                continue
            policy.reset()
            n_ms = len(policy.ms)
            env, lang, obs = ev._init_env(suite, task_id, ep)
            images, done_flag, steps, err = [], False, 0, None
            try:
                for _ in range(ev.eval_horizon):  # LIBEROEval._rollout
                    obs["robo_ori"] = ev.processor.Mat_to_Rotate6D(env.env.robots[0].controller.ee_ori_mat)
                    obs["robo_pos"] = env.env.robots[0].controller.ee_pos
                    action = policy.step(obs, lang)
                    images.append(xc._flip_agentview(obs["agentview_image"]))
                    obs, reward, done, info = env.step(action)
                    steps += 1
                    if done:
                        done_flag = True
                        images.append(xc._flip_agentview(obs["agentview_image"]))
                        break
            except Exception as e:  # a failed request or env error ends the episode as a failure
                err = repr(e)
            env.close()
            video = os.path.join(a.run, "videos", name + ".mp4")
            imageio.mimwrite(video, images, fps=FPS)
            sh = os.path.join(a.run, "evidence", name + "_sheet.jpg")
            contact_sheet.build(video, sh, len(images) - 1 if done_flag else None)
            trials.append({"seed": 100 * task_id + ep, "task_id": task_id, "init_state": ep, "instruction": lang,
                           "success": done_flag, "predicates": {"libero_done": done_flag},
                           "success_within_common_cap": done_flag and steps <= COMMON_CAP, "steps": steps,
                           "sim_seconds": round(steps / FPS, 2),
                           "video": "$RTOS_ARTIFACTS/evidence/%s/%s.mp4" % (run_id, name), "video_sha256": sha(video),
                           "sheet": "experiments/manip/%s/evidence/%s_sheet.jpg" % (run_id, name), "sheet_sha256": sha(sh),
                           "traj": None, "error": err, "infer_ms": [round(x, 1) for x in policy.ms[n_ms:]]})
            json.dump(trials[-1], open(done_path + ".tmp", "w"))
            os.replace(done_path + ".tmp", done_path)
            print("task %d ep %2d: %s steps %d %s" % (task_id, ep, "ok  " if done_flag else "FAIL", steps, err or ""), flush=True)
    infer = [x for t in trials for x in t.pop("infer_ms", [])]
    with open(os.path.join(a.run, "trials.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(x) for x in trials) + "\n")
    total, pol = vram_peaks(a.run)
    n = sum(x["success"] for x in trials)
    m = {"run_id": run_id, "script": "sim/manip/policies/xvla_eval.py", "policy": "x-vla 2toINF/X-VLA-Libero",
         "scene": a.suite, "split": "init_states_0_to_%d" % (a.trials - 1), "tasks": sorted({x["task_id"] for x in trials}),
         "n_trials": len(trials), "seeds": [x["seed"] for x in trials], "n_success": n, "success_rate": n / len(trials),
         "n_success_within_common_cap": sum(x["success_within_common_cap"] for x in trials), "common_cap_steps": COMMON_CAP,
         "horizon_steps": horizon, "mean_steps_success": round(float(np.mean([x["steps"] for x in trials if x["success"]])), 1) if n else None,
         "gpu": open(os.path.join(a.run, "gpu.txt")).read().strip() if os.path.exists(os.path.join(a.run, "gpu.txt")) else None,
         "peak_vram_total_mib": total, "peak_vram_policy_mib": pol, "policy_calls": len(infer),
         "infer_ms_mean": round(float(np.mean(infer[1:])), 1) if len(infer) > 1 else None,
         "infer_ms_p95": round(float(np.percentile(infer[1:], 95)), 1) if len(infer) > 1 else None,
         "infer_ms_first": round(infer[0], 1) if infer else None, "wall_s": round(time.time() - t_start)}
    for tid in m["tasks"]:
        tt = [x for x in trials if x["task_id"] == tid]
        m["task_%d_success_rate" % tid] = sum(x["success"] for x in tt) / len(tt)
    json.dump(m, open(os.path.join(a.run, "metrics.json"), "w"), indent=1)
    print("%d of %d succeeded" % (n, len(trials)), flush=True)


if __name__ == "__main__":
    main()
