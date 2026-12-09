"""LIBERO eval against an openpi policy server, with RTOS run outputs (docs/architecture-v2.md section 2.4).

Runs inside the rtos_openpi image (python 3.8) with openpi's examples/libero/main.py on PYTHONPATH; the episode loop,
preprocessing, wait steps, env seed and step limits are main.py's. Trial k of a task uses LIBERO's fixed initial state k.

  python libero_eval.py <run_id> --suite libero_spatial --tasks 0,1 --trials 20 --checkpoint pi05_libero

Writes <run_id>/metrics.json, trials.jsonl, judge_questions.json, evidence/<name>_sheet.jpg, videos/<name>.mp4.
Videos are referenced as $RTOS_ARTIFACTS/evidence/<run_id>/<name>.mp4 (pulled there after the job).
"""
import argparse
import collections
import csv
import hashlib
import json
import os
import time

import imageio
import numpy as np

import main as ol  # openpi examples/libero/main.py
import contact_sheet  # harness/contact_sheet.py, in the job folder
from libero.libero import benchmark
from openpi_client import image_tools
from openpi_client import websocket_client_policy

MAX_STEPS = {"libero_spatial": 220, "libero_object": 280, "libero_goal": 300, "libero_10": 520, "libero_90": 400}
WAIT, SEED, RESIZE, REPLAN, FPS = 10, 7, 224, 5, 20


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def vram_peaks(run):
    total, per_pid = 0, collections.defaultdict(int)
    if os.path.exists(os.path.join(run, "vram_total.csv")):
        for row in csv.reader(open(os.path.join(run, "vram_total.csv"))):
            if len(row) == 2 and row[1].strip().isdigit():
                total = max(total, int(row[1]))
    if os.path.exists(os.path.join(run, "vram_apps.csv")):
        for row in csv.reader(open(os.path.join(run, "vram_apps.csv"))):
            if len(row) == 3 and row[2].strip().isdigit():
                per_pid[row[1].strip()] = max(per_pid[row[1].strip()], int(row[2]))
    return total, max(per_pid.values()) if per_pid else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--suite", default="libero_spatial")
    ap.add_argument("--tasks", default="0,1")
    ap.add_argument("--trials", type=int, default=20)
    ap.add_argument("--checkpoint", default="pi05_libero")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    run_id = os.path.basename(os.path.abspath(a.run))
    for d in ("evidence", "videos", "trials"):
        os.makedirs(os.path.join(a.run, d), exist_ok=True)
    suite = benchmark.get_benchmark_dict()[a.suite]()
    client = websocket_client_policy.WebsocketClientPolicy("localhost", a.port)
    tasks = [int(x) for x in a.tasks.split(",")]
    trials, t_start, questions = [], time.time(), {}
    for task_id in tasks:
        task = suite.get_task(task_id)
        init_states = suite.get_task_init_states(task_id)
        env, lang = ol._get_libero_env(task, ol.LIBERO_ENV_RESOLUTION, SEED)
        questions[task_id] = ["Did the robot complete the instruction '%s' by the last frame?" % lang,
                              "Did the arm or gripper pass through the table or an object at any frame?",
                              "Was anything knocked over or dropped that the instruction did not ask to move?"]
        for ep in range(a.trials):
            name = "t%d_ep%02d" % (task_id, ep)
            done_path = os.path.join(a.run, "trials", name + ".json")
            if os.path.exists(done_path):  # finished before an eviction; the job restarted with the run folder
                trials.append(json.load(open(done_path)))
                print("task %d ep %2d: done before restart" % (task_id, ep), flush=True)
                continue
            ep_infer = []
            env.reset()
            obs = env.set_init_state(init_states[ep])
            plan, frames, done, t, err = collections.deque(), [], False, 0, None
            while t < MAX_STEPS[a.suite] + WAIT:
                try:
                    if t < WAIT:
                        obs, _, done, _ = env.step(ol.LIBERO_DUMMY_ACTION)
                        t += 1
                        continue
                    img = np.ascontiguousarray(obs["agentview_image"][::-1, ::-1])
                    wrist = np.ascontiguousarray(obs["robot0_eye_in_hand_image"][::-1, ::-1])
                    frames.append(img)
                    if not plan:
                        el = {"observation/image": image_tools.convert_to_uint8(image_tools.resize_with_pad(img, RESIZE, RESIZE)),
                              "observation/wrist_image": image_tools.convert_to_uint8(image_tools.resize_with_pad(wrist, RESIZE, RESIZE)),
                              "observation/state": np.concatenate((obs["robot0_eef_pos"], ol._quat2axisangle(obs["robot0_eef_quat"]),
                                                                   obs["robot0_gripper_qpos"])),
                              "prompt": str(lang)}
                        t0 = time.time()
                        plan.extend(client.infer(el)["actions"][:REPLAN])
                        ep_infer.append(1000 * (time.time() - t0))
                    obs, _, done, _ = env.step(plan.popleft().tolist())
                    if done:
                        frames.append(np.ascontiguousarray(obs["agentview_image"][::-1, ::-1]))
                        break
                    t += 1
                except Exception as e:  # as main.py: an exception ends the episode as a failure
                    err = repr(e)
                    break
            seed = 100 * task_id + ep
            video = os.path.join(a.run, "videos", name + ".mp4")
            imageio.mimwrite(video, frames, fps=FPS)
            sh = os.path.join(a.run, "evidence", name + "_sheet.jpg")
            contact_sheet.build(video, sh, len(frames) - 1 if done else None)  # an episode ends on its success step
            trials.append({"seed": seed, "task_id": task_id, "init_state": ep, "instruction": lang,
                           "success": bool(done), "predicates": {"libero_done": bool(done)}, "steps": t,
                           "success_within_common_cap": bool(done) and t <= 220,
                           "sim_seconds": round(t / FPS, 2),
                           "video": "$RTOS_ARTIFACTS/evidence/%s/%s.mp4" % (run_id, name), "video_sha256": sha(video),
                           "sheet": "experiments/manip/%s/evidence/%s_sheet.jpg" % (run_id, name), "sheet_sha256": sha(sh),
                           "traj": None, "error": err, "infer_ms": [round(x, 1) for x in ep_infer]})
            json.dump(trials[-1], open(done_path + ".tmp", "w"))
            os.replace(done_path + ".tmp", done_path)
            print("task %d ep %2d: %s steps %d %s" % (task_id, ep, "ok  " if done else "FAIL", t, err or ""), flush=True)
        env.close()
    json.dump(questions, open(os.path.join(a.run, "judge_questions.json"), "w"), indent=1)
    infer_ms = [x for tr in trials for x in tr.pop("infer_ms", [])]
    with open(os.path.join(a.run, "trials.jsonl"), "w") as f:  # rewritten without the per-call latencies
        f.write("\n".join(json.dumps(x) for x in trials) + "\n")
    total, policy = vram_peaks(a.run)
    n_succ = sum(x["success"] for x in trials)
    m = {"run_id": run_id, "script": "sim/manip/policies/libero_eval.py", "checkpoint": a.checkpoint,
         "scene": a.suite, "split": "init_states_0_to_%d" % (a.trials - 1), "tasks": tasks, "n_trials": len(trials),
         "seeds": [x["seed"] for x in trials], "n_success": n_succ, "success_rate": n_succ / len(trials),
         "gpu": open(os.path.join(a.run, "gpu.txt")).read().strip() if os.path.exists(os.path.join(a.run, "gpu.txt")) else None,
         "peak_vram_total_mib": total, "peak_vram_policy_mib": policy,
         "mean_infer_ms": round(float(np.mean(infer_ms)), 1) if infer_ms else None,
         "infer_ms_mean": round(float(np.mean(infer_ms[1:])), 1) if len(infer_ms) > 1 else None,  # first call (JIT) apart
         "infer_ms_p95": round(float(np.percentile(infer_ms[1:], 95)), 1) if len(infer_ms) > 1 else None,
         "infer_ms_first": round(infer_ms[0], 1) if infer_ms else None, "policy_calls": len(infer_ms),
         "n_success_within_common_cap": sum(x.get("success_within_common_cap", x["success"]) for x in trials), "common_cap_steps": 220, "wall_s": round(time.time() - t_start),
         "job_starts": sum(1 for _ in open(os.path.join(a.run, "attempts.log"))) if os.path.exists(os.path.join(a.run, "attempts.log")) else 1}
    for tid in tasks:
        tt = [x for x in trials if x["task_id"] == tid]
        m["task_%d_success_rate" % tid] = sum(x["success"] for x in tt) / len(tt)
    json.dump(m, open(os.path.join(a.run, "metrics.json"), "w"), indent=1)
    print("%d of %d succeeded" % (n_succ, len(trials)))


if __name__ == "__main__":
    main()
