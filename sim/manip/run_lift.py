"""Seeded trials of T2 lift_box (UR20, suction) on a bare table in MuJoCo, with a video, a contact sheet and a
trajectory per trial. Same outputs as run_trials.py (docs/architecture-v2.md section 2.4).

  python sim/manip/run_lift.py experiments/manip/<id> --seeds 0-19 [--move 1.0] [--artifacts DIR]
  python sim/manip/run_trials.py experiments/manip/<id> --merge-judge      (judge merge is shared)

Predicates: sim/manip/predicates_lift.py on sim/manip/tasks/lift_box.json (both sealed).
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
from controllers.scripted_ur20 import UR20, add_ur20, lift_place  # noqa: E402
import predicates_lift  # noqa: E402

ARTIFACTS = os.environ.get("RTOS_ARTIFACTS", os.path.expanduser("~/rtos-artifacts"))
FPS, W, H = 25, 640, 480
TABLE_IN_WORLD = np.array([1.0, 0.0])  # table top centre in world xy; the robot base sits at the world origin


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def sample(task, seed):
    r, rnd = np.random.default_rng(seed), task["randomization"]
    lo, hi = np.array(rnd["box_xy_in_table"])
    box_xy = r.uniform(lo, hi)
    yaw = r.uniform(*rnd["box_yaw_rad"])
    lo, hi = np.array(rnd["target_xy_in_table"])
    while True:
        target_xy = r.uniform(lo, hi)
        if np.linalg.norm(target_xy - box_xy) >= rnd["target_min_dist_from_box_m"]:
            return box_xy, yaw, target_xy


def build(task, box_xy, yaw, target_xy):
    top = task["table"]["top_z_m"]
    origin = np.array([*TABLE_IN_WORLD, top])
    spec = mujoco.MjSpec()
    spec.option.timestep = 0.002
    spec.visual.global_.offwidth, spec.visual.global_.offheight = W, H
    tex = spec.add_texture(name="grid", type=mujoco.mjtTexture.mjTEXTURE_2D, builtin=mujoco.mjtBuiltin.mjBUILTIN_CHECKER,
                           rgb1=[0.2, 0.3, 0.4], rgb2=[0.1, 0.2, 0.3], width=300, height=300)
    mat = spec.add_material(name="grid", texrepeat=[5, 5], reflectance=0.2)
    mat.textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = "grid"
    spec.worldbody.add_light(pos=[0.5, 0, 3], dir=[0, 0, -1], type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL)
    spec.worldbody.add_geom(name="floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0, 0, 0.05], material="grid")
    sx, sy, sz = task["table"]["size_m"]
    spec.worldbody.add_geom(name="table", type=mujoco.mjtGeom.mjGEOM_BOX, size=[sx / 2, sy / 2, sz / 2],
                            pos=origin - [0, 0, sz / 2], rgba=[0.55, 0.42, 0.3, 1])
    # pedestal under the robot base, whose flange is at table top height
    base = origin + task["robot_base_in_table"]
    spec.worldbody.add_geom(name="pedestal", type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[0.15, top / 2, 0],
                            pos=[base[0], base[1], top / 2], rgba=[0.4, 0.4, 0.45, 1], contype=0, conaffinity=0)
    b = task["objects"]["box"]
    bx, by, bz = b["size_m"]
    box = spec.worldbody.add_body(name="box", pos=origin + [*box_xy, bz / 2], quat=[math.cos(yaw / 2), 0, 0, math.sin(yaw / 2)])
    box.add_freejoint(name="box_free")
    box.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, size=[bx / 2, by / 2, bz / 2], mass=b["mass_kg"], friction=b["friction"],
                 rgba=b["rgba"])
    t = task["objects"]["target"]
    spec.worldbody.add_geom(name="target", type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[t["radius_m"], 0.0005, 0],
                            pos=origin + [*target_xy, 0.0005], rgba=t["rgba"], contype=0, conaffinity=0)
    add_ur20(spec, base)
    m = spec.compile()
    return m, mujoco.MjData(m), origin


class Recorder:
    def __init__(self, robot, video_path, cam):
        self.r, self.m, self.d, self.cam = robot, robot.m, robot.d, cam
        self.renderer = mujoco.Renderer(self.m, H, W)
        self.ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                    "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                                    "-pix_fmt", "yuv420p", "-crf", "23", video_path], stdin=subprocess.PIPE)
        j = self.m.joint("box_free")
        self.qa, self.va = self.m.jnt_qposadr[j.id], self.m.jnt_dofadr[j.id]
        self.frames, self.next_frame, self.traj, self.ticks, self.hold = [], 0.0, [], [], None
        self.static = {self.m.geom(n).id for n in ("table", "floor")}
        self.robot_bodies = {self.m.body(f"ur_link{i}").id for i in range(1, 7)} | {self.m.body("cup").id} | \
                            {self.m.body(f"ur_frame{i}").id for i in range(1, 7)}
        self.penetration = 0.0

    def __call__(self):
        d, t = self.d, self.d.time
        bp, bq = d.qpos[self.qa:self.qa + 3].copy(), d.qpos[self.qa + 3:self.qa + 7].copy()
        bv, tip = d.qvel[self.va:self.va + 3].copy(), self.r.tip()
        self.traj.append(f"{t:.4f},box,{bp[0]:.5f},{bp[1]:.5f},{bp[2]:.5f},{bq[0]:.5f},{bq[1]:.5f},{bq[2]:.5f},{bq[3]:.5f}")
        self.traj.append(f"{t:.4f},tool,{tip[0]:.5f},{tip[1]:.5f},{tip[2]:.5f},1,0,0,0")
        self.ticks.append({"t": t, "box_pos": bp, "box_quat": bq})
        for i in range(d.ncon):
            c = d.contact[i]
            g = {int(c.geom1), int(c.geom2)}
            if g & self.static and any(self.m.geom_bodyid[x] in self.robot_bodies for x in g):
                self.penetration = max(self.penetration, -float(c.dist))
        if t >= self.next_frame:
            self.renderer.update_scene(d, camera=self.cam)
            img = self.renderer.render()
            self.ff.stdin.write(img.tobytes())
            self.frames.append((t, Image.fromarray(img).resize((W // 2, H // 2))))
            self.next_frame += 1 / FPS
        if self.hold is not None:
            self.hold.append({"t": t, "box_pos": bp, "box_vel": bv, "box_quat": bq,
                              "suction_on": bool(d.ctrl[self.r.suc] > 0.5), "tool_pos": tip, "others_disp": []})

    def close(self, sheet_path, traj_path, end_view):
        self.ff.stdin.close()
        self.ff.wait()
        self.frames.append((self.d.time, Image.fromarray(end_view).resize((W // 2, H // 2))))
        idx = np.r_[np.linspace(0, len(self.frames) - 2, 11).round().astype(int), len(self.frames) - 1]
        sheet = Image.new("RGB", (4 * (W // 2), 3 * (H // 2)))
        for k, i in enumerate(idx):
            t, im = self.frames[i]
            im = im.copy()
            ImageDraw.Draw(im).text((6, 4), f"{k + 1}  t={t:.1f}s" + ("  end, low side view" if k == 11 else ""), fill=(255, 255, 255))
            sheet.paste(im, ((k % 4) * (W // 2), (k // 4) * (H // 2)))
        sheet.save(sheet_path, quality=85)
        with open(traj_path, "w") as f:
            f.write("t,body,x,y,z,qw,qx,qy,qz\n" + "\n".join(self.traj) + "\n")
        # free this trial's GL context now: under OSMesa a renderer left to the garbage collector frees its context in the
        # middle of a later trial, and that trial's frames come out as noise or a frozen mirror (cards 08 and 09)
        self.renderer.close()


def trial(task, seed, out_dir, art_dir, art_ref, move):
    box_xy, yaw, target_xy = sample(task, seed)
    m, d, origin = build(task, box_xy, yaw, target_xy)
    bz = task["objects"]["box"]["size_m"][2]
    robot = UR20(m, d)
    cam = mujoco.MjvCamera()
    cam.lookat[:] = origin + [-0.2, 0, 0.2]
    cam.distance, cam.azimuth, cam.elevation = 2.6, 135, -30
    name = f"seed_{seed:02d}"
    video, traj = os.path.join(art_dir, name + ".mp4"), os.path.join(art_dir, name + "_traj.csv")
    sheet = os.path.join(out_dir, "evidence", name + "_sheet.jpg")
    rec = Recorder(robot, video, cam)
    robot.on_tick = rec
    robot.wait(0.3)
    start_z = float(d.qpos[rec.qa + 2])
    error = None
    try:
        lift_place(robot, [*(origin[:2] + box_xy), origin[2] + bz], origin[:2] + target_xy, origin[2] + bz, move=move)
    except ValueError as e:
        error = str(e)
    finish = d.time
    rec.hold = []
    robot.wait(task["success"]["hold_s"])
    end = mujoco.MjvCamera()  # low view from the far side of the table, at the target
    end.lookat[:] = [*(origin[:2] + target_xy), origin[2] + 0.1]
    end.distance, end.azimuth, end.elevation = 1.2, 180, -15
    rec.renderer.update_scene(d, camera=end)
    rec.close(sheet, traj, rec.renderer.render())
    ctx = {"target_xy": origin[:2] + target_xy, "table_top_z": origin[2], "box_start_z": start_z}
    preds = predicates_lift.lift_box(task, rec.ticks, rec.hold, ctx)
    final = rec.hold[-1]["box_pos"]
    max_lift = max(k["box_pos"][2] for k in rec.ticks) - start_z
    max_tilt = max(predicates_lift.tilt_deg(k["box_quat"]) for k in rec.ticks)
    return {
        "seed": seed, "success": all(preds.values()), "predicates": preds,
        "steps": int(round(d.time / m.opt.timestep)), "sim_seconds": round(d.time, 3),
        "video": f"{art_ref}/{name}.mp4", "video_sha256": sha(video),
        "sheet": os.path.relpath(sheet, ROOT), "sheet_sha256": sha(sheet), "traj": f"{art_ref}/{name}_traj.csv",
        "box_start_in_table": [round(float(x), 4) for x in (*box_xy, yaw)],
        "target_in_table": [round(float(x), 4) for x in target_xy],
        "final_xy_err_m": round(float(np.linalg.norm(final[:2] - origin[:2] - target_xy)), 4),
        "behaviour": {"max_lift_m": round(float(max_lift), 4), "max_tilt_deg": round(float(max_tilt), 2),
                      "max_penetration_m": round(rec.penetration, 4), "penetration": rec.penetration > 0.01,
                      "time_to_finish_s": round(finish, 3)},
        "controller_error": error,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--task", default=os.path.join(HERE, "tasks", "lift_box.json"))
    ap.add_argument("--seeds", default="0-19")
    ap.add_argument("--split", default="report")
    ap.add_argument("--move", type=float, default=1.0, help="scale on travel durations (1.0 nominal)")
    ap.add_argument("--artifacts", default=ARTIFACTS)
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    task = json.load(open(a.task))
    lo, hi = map(int, a.seeds.split("-"))
    run_id = os.path.basename(out)
    art_dir = os.path.join(a.artifacts, "evidence", run_id)
    art_ref = f"$RTOS_ARTIFACTS/evidence/{run_id}" if os.path.abspath(a.artifacts) == os.path.abspath(ARTIFACTS) else art_dir
    os.makedirs(art_dir, exist_ok=True)
    os.makedirs(os.path.join(out, "evidence"), exist_ok=True)
    trials = []
    for s in range(lo, hi + 1):
        t = trial(task, s, out, art_dir, art_ref, a.move)
        trials.append(t)
        print(f"seed {s:3d}: {'ok  ' if t['success'] else 'FAIL'} err {t['final_xy_err_m']:.3f} m lift "
              f"{t['behaviour']['max_lift_m']:.3f} tilt {t['behaviour']['max_tilt_deg']:.1f} "
              f"{[k for k, v in t['predicates'].items() if not v] or ''} {t['controller_error'] or ''}", flush=True)
    with open(os.path.join(out, "trials.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(t) for t in trials) + "\n")
    n_succ = sum(t["success"] for t in trials)
    git = lambda *x: subprocess.run(["git", "-C", ROOT, *x], capture_output=True, text=True).stdout.strip()
    metrics = {
        "run_id": run_id, "script": "sim/manip/run_lift.py", "commit": os.environ.get("RTOS_COMMIT") or git("rev-parse", "HEAD"),
        "dirty": os.environ.get("RTOS_DIRTY", "") == "1" if "RTOS_COMMIT" in os.environ else bool(git("status", "--porcelain", "--", "sim/manip")),
        "task": task["task"], "robot": "ur20_dh_capsules", "scene": "bare_table", "split": a.split, "move_scale": a.move,
        "n_trials": len(trials), "seeds": [t["seed"] for t in trials], "n_success": n_succ, "success_rate": n_succ / len(trials),
        "penetration_trials": sum(t["behaviour"]["penetration"] for t in trials),
        "median_max_tilt_deg": round(float(np.median([t["behaviour"]["max_tilt_deg"] for t in trials])), 2),
        "mean_time_to_finish_s": round(float(np.mean([t["behaviour"]["time_to_finish_s"] for t in trials])), 3),
        "median_final_xy_err_m": round(float(np.median([t["final_xy_err_m"] for t in trials])), 4),
    }
    with open(os.path.join(out, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=1)
    print(f"{n_succ} of {len(trials)} succeeded")


if __name__ == "__main__":
    main()
