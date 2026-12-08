"""Turn a lerobot-eval LIBERO run into an RTOS run package (architecture 2.4): metrics.json, trials.jsonl, one 12-frame
contact sheet per rollout in evidence/, videos copied to $RTOS_ARTIFACTS/evidence/<id>/.

  python package.py RUN_DIR CARD_DIR

RUN_DIR is the unpacked job output (eval/eval_info.json, eval/videos/..., vram.txt, eval_seconds.txt, versions.txt).
The success predicate is LIBERO's own task success as lerobot-eval reports it.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

run, card = Path(sys.argv[1]), Path(sys.argv[2])
cid = card.name
art = Path(os.environ.get("RTOS_ARTIFACTS", os.path.expanduser(
    "~/rtos-artifacts"))) / "evidence" / cid
art.mkdir(parents=True, exist_ok=True)
(card / "evidence").mkdir(exist_ok=True)
info = json.load(open(run / "eval" / "eval_info.json"))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()


def sheet(video, out, n=12):
    cap = cv2.VideoCapture(str(video))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    idx = np.linspace(0, total - 1, n).round().astype(int)
    frames = []
    for i in idx:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
        ok, f = cap.read()
        if not ok:
            f = np.zeros_like(frames[-1]) if frames else np.zeros((256, 256, 3), np.uint8)
        f = cv2.resize(f, (256, int(256 * f.shape[0] / f.shape[1])))
        cv2.putText(f, f"{i}/{total - 1}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1, cv2.LINE_AA)
        frames.append(f)
    rows = [np.concatenate(frames[r * 4:(r + 1) * 4], 1) for r in range(3)]
    cv2.imwrite(str(out), np.concatenate(rows, 0), [cv2.IMWRITE_JPEG_QUALITY, 80])
    return total


trials, per_task = [], {}
for t in info["per_task"]:
    m = t["metrics"]
    succ, vids = m["successes"], m.get("video_paths", [])
    per_task[f"{t['task_group']}_{t['task_id']}"] = float(np.mean(succ))
    for k, s in enumerate(succ):
        name = f"{t['task_group']}_t{t['task_id']}_ep{k:02d}"
        rec = {"seed": len(trials), "task": f"{t['task_group']}/{t['task_id']}", "episode": k, "success": bool(s),
               "predicates": {"libero_success": bool(s)}}
        if k < len(vids):
            src = run / "eval" / "videos" / vids[k].split("/videos/", 1)[1]  # eval_episode_<n>.mp4 repeats per task
            dst = art / f"{name}.mp4"
            shutil.copy(src, dst)
            sh = card / "evidence" / f"{name}.jpg"
            rec["steps"] = sheet(dst, sh)
            rec["video"] = f"$RTOS_ARTIFACTS/evidence/{cid}/{name}.mp4"
            rec["video_sha256"] = sha(dst)
            rec["sheet"] = str(sh.relative_to(card.parents[2]))
        trials.append(rec)
vram = [float(x) for x in open(run / "vram.txt").read().split() if x.strip().replace(".", "").isdigit()]
n_s = sum(t["success"] for t in trials)
metrics = {"run_id": cid, "script": "sim/rnd/smolvla_libero/package.py", "scene": "libero_spatial",
           "split": "tasks " + ",".join(k.split("_")[-1] for k in per_task), "n_trials": len(trials),
           "seeds": [t["seed"] for t in trials], "n_success": n_s, "success_rate": n_s / len(trials),
           "per_task_success": per_task, "peak_vram_gb": max(vram) / 1024 if vram else None,
           "eval_seconds": float(open(run / "eval_seconds.txt").read()),
           "gpu": open(run / "gpu.txt").read().strip(),
           "versions": open(run / "versions.txt").read().split("\n"),
           "commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()}
json.dump(metrics, open(card / "metrics.json", "w"), indent=1)
with open(card / "trials.jsonl", "w") as f:
    f.write("\n".join(json.dumps(t) for t in trials) + "\n")
print(json.dumps({k: v for k, v in metrics.items() if k != "versions"}, indent=1))
