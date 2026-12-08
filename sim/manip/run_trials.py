"""Seeded trials of a manipulation task, with a video, a 12-frame contact sheet and a trajectory per trial.

  python sim/manip/run_trials.py experiments/manip/<id> --task sim/manip/tasks/pick_place_cube.json --seeds 0-19
  python sim/manip/run_trials.py experiments/manip/<id> --merge-judge     copy judge.json into trials.jsonl

Writes <dir>/metrics.json, <dir>/trials.jsonl, <dir>/evidence/seed_NN_sheet.jpg and, under
$RTOS_ARTIFACTS/evidence/<id>/, seed_NN.mp4 and seed_NN_traj.csv (docs/architecture-v2.md section 2.4).
Scene: bare table (cycle 1 M1). The robot is driven by sim/manip/controllers/scripted_panda.py.
"""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys

import mujoco
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from controllers.scripted_panda import ScriptedPanda, pick_place  # noqa: E402
import predicates  # noqa: E402

ARTIFACTS = os.environ.get("RTOS_ARTIFACTS", os.path.expanduser(
    "~/rtos-artifacts"))
FPS, W, H = 25, 640, 480
TABLE_IN_WORLD = np.array([0.5, 0.0, 0.0])  # table frame origin (top centre) in world xy; z comes from the task file


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def sample(task, seed):
    r, rnd = np.random.default_rng(seed), task["randomization"]
    lo, hi = np.array(rnd["cube_xy_in_table"])
    cube_xy = r.uniform(lo, hi)
    yaw = r.uniform(*rnd["cube_yaw_rad"])
    lo, hi = np.array(rnd["target_xy_in_table"])
    while True:
        target_xy = r.uniform(lo, hi)
        if np.linalg.norm(target_xy - cube_xy) >= rnd["target_min_dist_from_cube_m"]:
            return cube_xy, yaw, target_xy


def build(task, cube_xy, yaw, target_xy, cube_mass=None, grip_kp=None):
    top = task["table"]["top_z_m"]
    origin = TABLE_IN_WORLD + [0, 0, top]
    spec = mujoco.MjSpec.from_file(os.path.join(ROOT, "sim", "menagerie", "franka_emika_panda", "scene.xml"))
    for k in list(spec.keys):
        spec.delete(k)
    spec.body("link0").pos = origin + task["robot_base_in_table"]
    if grip_kp:  # Menagerie's finger actuator is a position servo with kp 100 N/m on the tendon (2.5 N closed on a 5 cm cube);
        # a higher kp squeezes harder, still capped by its forcerange of 100 N. Same ctrl mapping: 255 is 0.04 m open.
        act = spec.actuator("actuator8")
        act.gainprm[0] = grip_kp * 0.04 / 255
        act.biasprm[1], act.biasprm[2] = -grip_kp, -10 * math.sqrt(grip_kp / 100)
    sx, sy, sz = task["table"]["size_m"]
    spec.worldbody.add_geom(name="table", type=mujoco.mjtGeom.mjGEOM_BOX, size=[sx / 2, sy / 2, sz / 2],
                            pos=origin - [0, 0, sz / 2], rgba=[0.55, 0.42, 0.3, 1])
    c = task["objects"]["cube"]
    b = spec.worldbody.add_body(name="cube", pos=origin + [*cube_xy, c["size_m"] / 2],
                                quat=[math.cos(yaw / 2), 0, 0, math.sin(yaw / 2)])
    b.add_freejoint(name="cube_free")
    b.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, size=[c["size_m"] / 2] * 3, mass=cube_mass or c["mass_kg"],
               friction=c["friction"], rgba=c["rgba"])
    t = task["objects"]["target"]
    spec.worldbody.add_geom(name="target", type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[t["radius_m"], 0.0005, 0],
                            pos=origin + [*target_xy, 0.0005], rgba=t["rgba"], contype=0, conaffinity=0)
    m = spec.compile()
    return m, mujoco.MjData(m), origin


class Recorder:
    """Per control tick: trajectory rows, behaviour flags, video frames, and hold-window snapshots."""

    def __init__(self, robot, video_path, rest_z):
        self.r, self.m, self.d = robot, robot.m, robot.d
        self.rest_z = rest_z
        self.ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                    "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                                    "-pix_fmt", "yuv420p", "-crf", "23", video_path], stdin=subprocess.PIPE)
        self.frames, self.next_frame = [], 0.0
        self.traj, self.hold = [], None
        cube = self.m.joint("cube_free")
        self.qadr, self.vadr = self.m.jnt_qposadr[cube.id], self.m.jnt_dofadr[cube.id]
        root = self.m.body("link0").id
        self.robot_bodies = {b for b in range(self.m.nbody) if self._under(b, root)}
        self.static = {self.m.geom("table").id, self.m.geom("floor").id}
        self.penetration, self.drops, self.limit_ticks = 0.0, 0, 0
        self.lo, self.hi = self.m.jnt_range[:7, 0], self.m.jnt_range[:7, 1]

    def _under(self, b, root):
        while b:
            if b == root:
                return True
            b = self.m.body_parentid[b]
        return False

    def __call__(self):
        d, m = self.d, self.m
        t = d.time
        for name in ("hand", "cube"):
            p, q = d.body(name).xpos, d.body(name).xquat
            self.traj.append(f"{t:.4f},{name},{p[0]:.5f},{p[1]:.5f},{p[2]:.5f},{q[0]:.5f},{q[1]:.5f},{q[2]:.5f},{q[3]:.5f}")
        for i in range(d.ncon):
            c = d.contact[i]
            g = {int(c.geom1), int(c.geom2)}
            if g & self.static and any(m.geom_bodyid[x] in self.robot_bodies for x in g):
                self.penetration = max(self.penetration, -float(c.dist))
        q = d.qpos[:7]
        self.limit_ticks += bool(((q <= self.lo + 0.01) | (q >= self.hi - 0.01)).any())
        cube_pos, cube_vel = d.qpos[self.qadr:self.qadr + 3].copy(), d.qvel[self.vadr:self.vadr + 3].copy()
        # a drop: the cube falls fast while the gripper is commanded closed and the cube is off the table
        self.drops += bool(cube_vel[2] < -0.3 and d.ctrl[7] < 127 and cube_pos[2] > self.rest_z + 0.02)
        if t >= self.next_frame:
            self.r.renderer.update_scene(d, camera=self.r.cam)
            img = self.r.renderer.render()
            self.ff.stdin.write(img.tobytes())
            self.frames.append((t, Image.fromarray(img).resize((W // 2, H // 2))))
            self.next_frame += 1 / FPS
        if self.hold is not None:
            self.hold.append({"t": t, "cube_pos": cube_pos, "cube_vel": cube_vel,
                              "finger_width": float(d.qpos[7] + d.qpos[8]), "tip_pos": self.r.tip(), "others_disp": []})

    def close(self, sheet_path, traj_path, end_view):
        """Sheet: 11 evenly spaced video frames, then end_view (a low side view of the final state) as tile 12."""
        self.ff.stdin.close()
        self.ff.wait()
        self.frames.append((self.d.time, Image.fromarray(end_view).resize((W // 2, H // 2))))
        idx = np.r_[np.linspace(0, len(self.frames) - 2, 11).round().astype(int), len(self.frames) - 1]
        tw, th = W // 2, H // 2
        sheet = Image.new("RGB", (4 * tw, 3 * th))
        for k, i in enumerate(idx):
            t, im = self.frames[i]
            im = im.copy()
            label = f"{k + 1}  t={t:.1f}s" + ("  end, low side view" if k == 11 else "")
            ImageDraw.Draw(im).text((6, 4), label, fill=(255, 255, 255))
            sheet.paste(im, ((k % 4) * tw, (k // 4) * th))
        sheet.save(sheet_path, quality=85)
        with open(traj_path, "w") as f:
            f.write("t,body,x,y,z,qw,qx,qy,qz\n" + "\n".join(self.traj) + "\n")
        self.r.renderer.close()  # free the GL context per trial (OSMesa corrupts later trials otherwise; see run_lift.py)


def trial(task, seed, out_dir, art_dir, art_ref, cube_mass=None, grip_kp=None):
    cube_xy, yaw, target_xy = sample(task, seed)
    m, d, origin = build(task, cube_xy, yaw, target_xy, cube_mass, grip_kp)
    rest_z = origin[2] + task["objects"]["cube"]["size_m"] / 2
    robot = ScriptedPanda(m, d)
    robot.cam.lookat[:] = origin + [0.0, 0.0, 0.1]
    robot.cam.distance, robot.cam.azimuth, robot.cam.elevation = 1.3, 150, -60
    name = f"seed_{seed:02d}"
    video, traj = os.path.join(art_dir, name + ".mp4"), os.path.join(art_dir, name + "_traj.csv")
    sheet = os.path.join(out_dir, "evidence", name + "_sheet.jpg")
    rec = Recorder(robot, video, rest_z)
    robot.on_tick = rec
    error = None
    robot.wait(0.3)  # let the cube settle
    try:
        pick_place(robot, "cube", origin[:2] + target_xy, rest_z)
    except ValueError as e:  # IK could not reach: the trial runs on to the hold window and fails its predicates
        error = str(e)
    finish = d.time
    rec.hold = []
    robot.wait(task["success"]["hold_s"])
    top = mujoco.MjvCamera()  # low end view from the far side, under the raised hand, so the arm cannot hide the cube
    top.lookat[:] = [*(origin[:2] + target_xy), origin[2]]
    top.distance, top.azimuth, top.elevation = 0.6, 180, -20
    robot.renderer.update_scene(d, camera=top)
    rec.close(sheet, traj, robot.renderer.render())
    preds = predicates.pick_place_cube(task, rec.hold, {"target_xy": origin[:2] + target_xy, "table_top_z": origin[2]})
    final = rec.hold[-1]["cube_pos"]
    return {
        "seed": seed, "success": all(preds.values()), "predicates": preds,
        "steps": int(round(d.time / m.opt.timestep)), "sim_seconds": round(d.time, 3),
        "video": f"{art_ref}/{name}.mp4", "video_sha256": sha(video),
        "sheet": os.path.relpath(sheet, ROOT), "sheet_sha256": sha(sheet),
        "traj": f"{art_ref}/{name}_traj.csv",
        "cube_start_in_table": [round(float(x), 4) for x in (*cube_xy, yaw)],
        "target_in_table": [round(float(x), 4) for x in target_xy],
        "final_xy_err_m": round(float(np.linalg.norm(final[:2] - origin[:2] - target_xy)), 4),
        "behaviour": {"max_penetration_m": round(rec.penetration, 4), "penetration": rec.penetration > 0.01,
                      "drop_ticks": rec.drops, "joint_limit_ticks": rec.limit_ticks,
                      "time_to_finish_s": round(finish, 3)},
        "controller_error": error,
    }


def merge_judge(out_dir):
    judge = {j["seed"]: j for j in json.load(open(os.path.join(out_dir, "judge.json")))}
    path = os.path.join(out_dir, "trials.jsonl")
    trials = [json.loads(line) for line in open(path) if line.strip()]
    for t in trials:
        t["judge"] = judge[t["seed"]]
    with open(path, "w") as f:
        f.write("\n".join(json.dumps(t) for t in trials) + "\n")
    disagree = [t["seed"] for t in trials if t["judge"]["success_by_video"] != t["success"]]
    m_path = os.path.join(out_dir, "metrics.json")
    metrics = json.load(open(m_path))
    metrics.update(judge_agree=len(trials) - len(disagree), judge_disagree_seeds=disagree)
    with open(m_path, "w") as f:
        json.dump(metrics, f, indent=1)
    print(f"judge agrees on {len(trials) - len(disagree)} of {len(trials)}; disagree: {disagree}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--task", default=os.path.join(HERE, "tasks", "pick_place_cube.json"))
    ap.add_argument("--seeds", default="0-19")
    ap.add_argument("--split", default="report", help="report or dev (task file 'seeds')")
    ap.add_argument("--artifacts", default=ARTIFACTS)
    ap.add_argument("--merge-judge", action="store_true")
    ap.add_argument("--cube-mass-kg", type=float, help="override the task's cube mass (an experiment condition)")
    ap.add_argument("--grip-kp", type=float, help="finger actuator kp in N/m on the tendon (Menagerie: 100)")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if a.merge_judge:
        return merge_judge(out)
    task = json.load(open(a.task))
    lo, hi = map(int, a.seeds.split("-"))
    seeds = list(range(lo, hi + 1))
    run_id = os.path.basename(out)
    art_dir = os.path.join(a.artifacts, "evidence", run_id)
    art_ref = f"$RTOS_ARTIFACTS/evidence/{run_id}" if os.path.abspath(a.artifacts) == os.path.abspath(ARTIFACTS) else art_dir
    os.makedirs(art_dir, exist_ok=True)
    os.makedirs(os.path.join(out, "evidence"), exist_ok=True)
    trials = []
    for s in seeds:
        t = trial(task, s, out, art_dir, art_ref, a.cube_mass_kg, a.grip_kp)
        trials.append(t)
        failed = [k for k, v in t["predicates"].items() if not v]
        print(f"seed {s:3d}: {'ok  ' if t['success'] else 'FAIL'} err {t['final_xy_err_m']:.3f} m {failed or ''} "
              f"{t['controller_error'] or ''}", flush=True)
    with open(os.path.join(out, "trials.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(t) for t in trials) + "\n")
    n_succ = sum(t["success"] for t in trials)
    git = lambda *x: subprocess.run(["git", "-C", ROOT, *x], capture_output=True, text=True).stdout.strip()
    metrics = {
        "run_id": run_id, "script": "sim/manip/run_trials.py", "commit": git("rev-parse", "HEAD"),
        "dirty": bool(git("status", "--porcelain", "--", "sim/manip", "sim/vla_sim.py")),
        "task": task["task"], "scene": "bare_table",
        "cube_mass_kg": a.cube_mass_kg or task["objects"]["cube"]["mass_kg"], "grip_kp": a.grip_kp or 100.0, "split": a.split, "n_trials": len(trials), "seeds": seeds,
        "n_success": n_succ, "success_rate": n_succ / len(trials),
        "penetration_trials": sum(t["behaviour"]["penetration"] for t in trials),
        "drop_trials": sum(t["behaviour"]["drop_ticks"] > 0 for t in trials),
        "joint_limit_trials": sum(t["behaviour"]["joint_limit_ticks"] > 0 for t in trials),
        "mean_time_to_finish_s": round(float(np.mean([t["behaviour"]["time_to_finish_s"] for t in trials])), 3),
        "median_final_xy_err_m": round(float(np.median([t["final_xy_err_m"] for t in trials])), 4),
    }
    with open(os.path.join(out, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=1)
    print(f"{n_succ} of {len(trials)} succeeded")


if __name__ == "__main__":
    main()
