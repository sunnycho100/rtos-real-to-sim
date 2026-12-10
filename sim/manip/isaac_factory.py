"""Smart Factory pick and place in Isaac Sim 6.0.1: a Franka executes a plan JSON (move_to, grasp, place) over the
warehouse slot, belt end and oven tray of factory_scene.py, filmed by one overhead RTX camera.

  python isaac_factory.py <run_dir> --seeds 0-19 --plans plans/<arm>   (plans/<arm>/seed_NN.json from factory_scene.py)

Runs in the Isaac Sim job on CHTC (chtc/isaac_job.sh, factory.sub). The planner never runs here: each trial reads its
plan file, rebuilds the same scene from factory_scene.sample(seed) and drives the arm through FrankaPickPlace's robot
(set_end_effector_pose, close_gripper, open_gripper), the same calls isaac_t1.py's policy path uses. An invalid plan
is not executed: the arm stays still and the trial fails. Writes metrics.json, trials.jsonl, evidence/ and videos/.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("run")
ap.add_argument("--seeds", default="0-19")
ap.add_argument("--plans", required=True)
ap.add_argument("--predicates", default=".")  # isaac_job.sh passes it; this task's predicates are below
ap.add_argument("--speed", type=float, default=0.25, help="move_to fingertip speed, m/s")
ap.add_argument("--speed-z", type=float, default=0.10, help="grasp and place approach speed, m/s")
a = ap.parse_args()

from isaacsim import SimulationApp  # noqa: E402

app = SimulationApp({"headless": True})
import omni.kit.app  # noqa: E402

for ext in ("isaacsim.core.experimental.objects", "isaacsim.core.experimental.prims",
            "isaacsim.robot.experimental.manipulators.examples", "omni.replicator.core"):
    omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate(ext, True)

import numpy as np  # noqa: E402
import omni.replicator.core as rep  # noqa: E402
import omni.timeline  # noqa: E402
from pxr import Gf, UsdGeom, UsdShade  # noqa: E402
import isaacsim.core.experimental.utils.stage as stage_utils  # noqa: E402
from isaacsim.core.experimental.objects import Cube  # noqa: E402
from isaacsim.core.experimental.prims import GeomPrim  # noqa: E402
from isaacsim.core.simulation_manager import SimulationManager  # noqa: E402
from isaacsim.robot.experimental.manipulators.examples.franka.pick_place import FrankaPickPlace  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import factory_scene as fs  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "harness"))
import contact_sheet  # noqa: E402  (in the job folder on CHTC)
from success_step import success_frame  # noqa: E402

DT, FPS_EVERY, WH = 1 / 60, 2, (1280, 720)
TCP = 0.1034            # panda_hand origin to fingertip centre (isaac_t1.py)
SETTLE_S, GRIP_S, HOLD_S, LIMIT_S = 0.3, 0.6, 1.0, 80.0
Z_TOL, V_REST, OPEN_W, AWAY = 0.01, 0.02, 0.06, 0.05  # pick_place_cube.json success thresholds
PARK = (0.3, 0.0, 0.55)  # after the plan the arm swings here, clear of the tray, so the camera sees the result
BELT_S = 0.3  # step 1 counts once the workpiece rests released on the belt end this long


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def look(eye, target):  # isaac_t1.py: OpenCV pose at eye looking at target, world +z up
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    z = (target - eye) / np.linalg.norm(target - eye)
    x = np.cross(z, [0, 0, 1])
    x /= np.linalg.norm(x)
    T = np.eye(4)
    T[:3, :3] = np.c_[x, np.cross(z, x), z]
    T[:3, 3] = eye
    return T


def usd_matrix(T_cv):
    T = np.array(T_cv, float)
    T[:3, :3] = T[:3, :3] @ np.diag([1, -1, -1])
    return Gf.Matrix4d(*T.T.flatten().tolist())


def frame(ann):
    d = np.asarray(ann.get_data())
    return d[..., :3].copy() if d.ndim == 3 and d.size else None


def write_video(frames, path, fps):
    import subprocess
    h, w = frames[0].shape[:2]
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", path],
                         stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close()
    p.wait()


def quat_to_R(q):  # isaac_t1.py
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def swing(a_, b_, v):
    """move_to: radius, angle about the base and height interpolated together (factory_scene's prompt), at <= v m/s."""
    ra, rb = math.hypot(*a_[:2]), math.hypot(*b_[:2])
    ta, tb = math.atan2(a_[1], a_[0]), math.atan2(b_[1], b_[0])
    # ponytail: no wrap to the short way; atan2 angles stay in -pi..pi, so a swing never crosses behind the base
    arc = math.hypot(math.hypot(rb - ra, b_[2] - a_[2]), 0.5 * (ra + rb) * abs(tb - ta))
    n = max(1, math.ceil(arc / v / DT))
    out = []
    for i in range(1, n + 1):
        f = i / n
        r, t = ra + (rb - ra) * f, ta + (tb - ta) * f
        out.append(np.array([r * math.cos(t), r * math.sin(t), a_[2] + (b_[2] - a_[2]) * f]))
    return out


def line(a_, b_, v):
    n = max(1, math.ceil(np.linalg.norm(b_ - a_) / v / DT))
    return [a_ + (b_ - a_) * i / n for i in range(1, n + 1)]


def trajectory(plan, start):
    """Per-update (fingertip target, gripper command or None, step index) for the whole plan."""
    out, cur = [], np.asarray(start, float)
    for k, step in enumerate(plan["steps"]):
        for sk in step["skills"]:
            t = np.asarray(sk["target"], float)
            if sk["skill"] == "move_to":
                out += [(p, None, k) for p in swing(cur, t, a.speed)] + [(t, None, k)] * int(SETTLE_S / DT)
                cur = t
            else:
                g = "close" if sk["skill"] == "grasp" else "open"
                out += [(p, None, k) for p in line(cur, t, a.speed_z)] + [(t, None, k)] * int(SETTLE_S / DT)
                out += [(t, g, k)] + [(t, None, k)] * (int(GRIP_S / DT) - 1)
                out += [(p, None, k) for p in line(t, cur, a.speed_z)]
    return out


def on_top(c, box):
    """Workpiece centre over the box top with the whole cube on it (zone = half the box width minus half the cube)."""
    x, y, top = box["top_centre"]
    zone = min(box["size"][:2]) / 2 - fs.WP / 2
    return bool(np.linalg.norm(c[:2] - [x, y]) <= zone)


def tick_preds(c, v, width, tip, b, belt_ticks):
    rest = lambda box: abs(c[2] - (box["top_centre"][2] + fs.WP / 2)) <= Z_TOL and float(np.linalg.norm(v)) <= V_REST
    released = bool(width >= OPEN_W and np.linalg.norm(tip - c) >= AWAY)
    belt_now = on_top(c, b["belt_end"]) and rest(b["belt_end"]) and released
    return {"step1_on_belt": belt_ticks >= int(BELT_S / DT), "in_zone": on_top(c, b["oven_tray"]),
            "resting": bool(rest(b["oven_tray"])), "released": released}, belt_now


def main():
    run_id = os.path.basename(os.path.abspath(a.run))
    arm = os.path.basename(os.path.abspath(a.plans))
    for d in ("evidence", "videos", "trials"):
        os.makedirs(os.path.join(a.run, d), exist_ok=True)
    stage = stage_utils.create_new_stage()
    boxes = {}
    for k, spec in fs.BOX.items():
        sx, sy, sz = spec["size"]
        x, y = fs.NOMINAL_XY[k]  # start at the nominal pose: per seed the noise moves each box at most 0.03 m
        boxes[k] = Cube(f"/World/{k}", sizes=1.0, scales=[sx, sy, sz], positions=[float(x), float(y), sz / 2], colors=spec["rgba"][:3])
        GeomPrim(paths=f"/World/{k}", apply_collision_apis=True)
    pp = FrankaPickPlace()
    s = fs.WP
    pp.setup_scene(cube_initial_position=np.array([0.5, 0.0, s / 2]), cube_size=np.array([s, s, s]),
                   target_position=np.array([0.5, 0.2, 0.2]))
    pp.robot.set_world_poses(positions=[0.0, 0.0, 0.0], orientations=[1.0, 0.0, 0.0, 0.0])
    cube_prim = stage.GetPrimAtPath("/World/Cube")
    UsdShade.MaterialBindingAPI(cube_prim).UnbindAllBindings()
    UsdGeom.Gprim(cube_prim).CreateDisplayColorAttr([Gf.Vec3f(0.9, 0.15, 0.15)])
    cam = UsdGeom.Camera.Define(stage, "/World/overhead_cam")
    ap_mm, fx = 20.955, 1100.0
    cam.CreateHorizontalApertureAttr(ap_mm)
    cam.CreateVerticalApertureAttr(ap_mm * WH[1] / WH[0])
    cam.CreateFocalLengthAttr(fx * ap_mm / WH[0])
    cam.CreateClippingRangeAttr(Gf.Vec2f(0.01, 100.0))
    xf = UsdGeom.Xformable(cam)
    xf.ClearXformOpOrder()
    xf.AddTransformOp().Set(usd_matrix(look([-0.2, 0.0, 1.9], [0.2, 0.0, 0.0])))
    ann = rep.AnnotatorRegistry.get_annotator("rgb")
    ann.attach(rep.create.render_product("/World/overhead_cam", WH))

    omni.timeline.get_timeline_interface().play()
    for warm in range(600):
        app.update()
        if frame(ann) is not None:
            break
    if frame(ann) is None:
        raise SystemExit("RTX cameras never produced a frame (Vulkan or GPU foundation failed); no seeds run")
    print(f"cameras ready after {warm + 1} updates, physics dt {SimulationManager.get_physics_dt()}", flush=True)
    down = pp.robot.get_downward_orientation()
    lo_s, hi_s = map(int, a.seeds.split("-"))
    trials = []
    for seed in range(lo_s, hi_s + 1):
        done_path = os.path.join(a.run, "trials", f"seed_{seed:02d}.json")
        if os.path.exists(done_path):
            trials.append(json.load(open(done_path)))
            continue
        pf = json.load(open(os.path.join(a.plans, f"seed_{seed:02d}.json")))
        scene = fs.sample(seed)
        assert pf["scene"] == scene, "plan file was made for another scene"
        valid, why = fs.check_plan(pf["plan"], scene)  # re-checked here: the job never trusts the file's own flag
        b = scene["boxes"]
        for k, box in b.items():
            x, y, top = box["top_centre"]
            yw = box["yaw_rad"]
            boxes[k].set_world_poses(positions=[[x, y, top - box["size"][2] / 2]],
                                     orientations=[[math.cos(yw / 2), 0.0, 0.0, math.sin(yw / 2)]])
        w = scene["workpiece"]
        pp.reset(cube_position=np.array(w["centre"]),
                 cube_orientation=np.array([math.cos(w["yaw_rad"] / 2), 0, 0, math.sin(w["yaw_rad"] / 2)]))
        pp.robot.open_gripper()
        for _ in range(30):  # let the reset pose and the boxes settle before timing starts
            app.update()
        dof, hpos, hq = (np.asarray(x)[0] for x in pp.robot.get_current_state())
        start = hpos + quat_to_R(hq)[:, 2] * TCP
        wp_z0 = float(pp.cube.get_world_poses()[0].numpy()[0][2])  # scene check: the cube sits on the moved slot box
        traj = trajectory(pf["plan"], start) if valid else []
        in_time = len(traj) <= int(LIMIT_S / DT)
        traj = traj[:int(LIMIT_S / DT)]
        if traj:  # park (step -1): not part of any log step's cycle time
            last = traj[-1][0]
            traj += [(p, None, -1) for p in swing(last, np.array(PARK), a.speed)] + [(np.array(PARK), None, -1)] * int(SETTLE_S / DT)
        step_n = [sum(1 for x in traj if x[2] == k) for k in range(len(fs.LOG_STEPS))]
        frames, snaps, hold, belt_ticks, n, t0 = [], [], [], 0, 0, time.time()
        while True:
            if n < len(traj):
                p, g, _ = traj[n]
                pp.robot.set_end_effector_pose(position=p + [0.0, 0.0, TCP], orientation=down)
                if g == "close":
                    pp.robot.close_gripper()
                elif g == "open":
                    pp.robot.open_gripper()
            app.update()
            n += 1
            c = pp.cube.get_world_poses()[0].numpy()[0]
            v = pp.cube.get_velocities()[0].numpy()[0]
            dof, hpos, hq = (np.asarray(x)[0] for x in pp.robot.get_current_state())
            width = float(dof[7] + dof[8])
            preds, now = tick_preds(c, v, width, hpos + quat_to_R(hq)[:, 2] * TCP, b, belt_ticks)
            belt_ticks = belt_ticks + 1 if now else (belt_ticks if preds["step1_on_belt"] else 0)
            preds["step1_on_belt"] = belt_ticks >= int(BELT_S / DT)
            if n % FPS_EVERY == 0:
                f = frame(ann)
                if f is not None:
                    frames.append(f)
                    snaps.append(dict(preds))
            if n > len(traj):
                hold.append(preds)
                if len(hold) >= int(HOLD_S / DT):
                    break
        wall = time.time() - t0
        final = {k: all(h[k] for h in hold) for k in hold[0]}
        final["plan_valid"], final["within_time"] = valid, in_time
        ok = all(final.values())
        name = f"seed_{seed:02d}"
        vid = os.path.join(a.run, "videos", name + ".mp4")
        write_video(frames, vid, 60 // FPS_EVERY)
        sh = os.path.join(a.run, "evidence", name + "_sheet.jpg")
        contact_sheet.build(vid, sh, success_frame(ok, snaps))
        cyc = [round(x * DT, 3) for x in step_n]
        trials.append({"seed": seed, "arm": arm, "success": ok, "predicates": final, "plan_reasons": why,
                       "plan_parsed": pf["plan"] is not None, "planner_s": pf.get("planner_s"),
                       "cycle_s": cyc, "cycle_ratio_to_log": [round(c_ / s_["duration_s"], 4) for c_, s_ in zip(cyc, fs.LOG_STEPS)],
                       "final_cube": [round(float(x), 4) for x in c], "wp_start_z": round(wp_z0, 4),
                       "wp_start_z_expected": round(b["warehouse_slot"]["top_centre"][2] + fs.WP / 2, 4), "steps": n, "sim_seconds": round(n * DT, 3),
                       "video": f"$RTOS_ARTIFACTS/evidence/{run_id}/videos/{name}.mp4", "video_sha256": sha(vid),
                       "sheet": f"$RTOS_ARTIFACTS/evidence/{run_id}/evidence/{name}_sheet.jpg", "sheet_sha256": sha(sh),
                       "black_frames": int(sum(f.max() < 10 for f in frames)), "wall_s": round(wall, 3)})
        json.dump(trials[-1], open(done_path + ".tmp", "w"))
        os.replace(done_path + ".tmp", done_path)
        print(f"seed {seed} {arm}: {'ok  ' if ok else 'FAIL'} {[k for k, v_ in final.items() if not v_]} cycle {cyc} s", flush=True)
    with open(os.path.join(a.run, "trials.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(x) for x in trials) + "\n")
    k = sum(x["success"] for x in trials)
    run_ok = [x for x in trials if x["success"]]  # cycle time over successful trials only
    m = {"run_id": run_id, "script": "sim/manip/isaac_factory.py", "arm": arm, "n_trials": len(trials),
         "n_success": k, "success_rate": k / len(trials),
         "n_plan_valid": sum(x["predicates"]["plan_valid"] for x in trials), "n_plan_parsed": sum(x["plan_parsed"] for x in trials),
         "n_step1_on_belt": sum(x["predicates"]["step1_on_belt"] for x in trials),
         "mean_cycle_s": [round(float(np.mean([x["cycle_s"][i] for x in run_ok])), 3) for i in range(2)] if run_ok else None,
         "mean_cycle_ratio_to_log": [round(float(np.mean([x["cycle_ratio_to_log"][i] for x in run_ok])), 4) for i in range(2)] if run_ok else None,
         "speeds_m_s": {"move_to": a.speed, "grasp_place": a.speed_z}, "scale": round(fs.SCALE, 4),
         "gpu": open(os.path.join(a.run, "gpu.txt")).read().strip() if os.path.exists(os.path.join(a.run, "gpu.txt")) else None}
    json.dump(m, open(os.path.join(a.run, "metrics.json"), "w"), indent=1)
    print(f"{k} of {len(trials)} succeeded ({arm})", flush=True)


main()
app.close()
