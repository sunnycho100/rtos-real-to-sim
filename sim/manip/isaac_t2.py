"""T2 lift_box in Isaac Sim 6.0.1, headless: the Isaac UR20 asset with a suction pad, the same scripted skill as run_lift.py.

  python isaac_t2.py <run_dir> --seeds 0-19 [--task lift_box.json --predicates DIR --move 1.0 --physics-hz N]

Runs inside the Isaac Sim 6.0.1 container on CHTC (sim/manip/chtc/isaac_job.sh, isaac_t2.sub). Same task, seeds,
predicates and skill (controllers.scripted_ur20.lift_place timings) as run_lift.py; the MuJoCo UR20 model is used only as
the kinematic solver (its DH chain matches the asset: wrist_3_link within 1 mm of the DH flange at q=0 and HOME, probe
2026-12-08). Isaac drives the asset's joints by position targets; robot links ignore gravity, as the MuJoCo arm's
gravcomp. Suction stand-in: on suction-on a fixed joint ties the box to wrist_3_link if the pad face is within 1 cm of the
box top over the box (MuJoCo adhesion acts within its 1 cm margin), break force 150 N as the adhesion gain; removed on off.
World frame here is MuJoCo's shifted down by Z0 (the robot base sits at the origin); every logged position is in
MuJoCo's world frame. Writes metrics.json, trials.jsonl, evidence/ and videos/ in run_dir.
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
ap.add_argument("--task", default="lift_box.json")
ap.add_argument("--predicates", default=".")
ap.add_argument("--move", type=float, default=1.0, help="scale on travel durations (1.0 nominal)")
ap.add_argument("--physics-hz", type=int, default=None, help="PhysX steps per second (default: the scene's own)")
a = ap.parse_args()

from isaacsim import SimulationApp  # noqa: E402

app = SimulationApp({"headless": True})
import omni.kit.app  # noqa: E402

for ext in ("isaacsim.core.experimental.prims", "omni.replicator.core"):
    omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate(ext, True)

import mujoco  # noqa: E402
import numpy as np  # noqa: E402
import omni.physx  # noqa: E402
import omni.replicator.core as rep  # noqa: E402
import omni.timeline  # noqa: E402
from pxr import Gf, PhysxSchema, Usd, UsdGeom, UsdLux, UsdPhysics, UsdShade  # noqa: E402
import isaacsim.core.experimental.utils.stage as stage_utils  # noqa: E402
from isaacsim.core.experimental.prims import Articulation, RigidPrim  # noqa: E402
from isaacsim.core.simulation_manager import SimulationManager  # noqa: E402
from isaacsim.storage.native import get_assets_root_path  # noqa: E402

sys.path.insert(0, a.predicates)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "harness"))
import contact_sheet  # noqa: E402
import predicates_lift  # noqa: E402
from controllers.scripted_ur20 import CUP_LEN, HOME, UR20, add_ur20  # noqa: E402
from run_lift import TABLE_IN_WORLD, sample  # noqa: E402  identical draws
from success_step import success_frame  # noqa: E402

Z0 = 0.75             # MuJoCo world z of the robot base (table top height); the Isaac world sits Z0 lower
EVERY = 2             # video frame every 2nd 60 Hz update: 30 fps
W, H = 640, 480
SUCTION_N, PAD_HALF = 150.0, (0.08, 0.05)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def usd_matrix(T_cv):
    T = np.array(T_cv, float)
    T[:3, :3] = T[:3, :3] @ np.diag([1, -1, -1])  # OpenCV (z forward, y down) to USD (look down -z, y up)
    return Gf.Matrix4d(*T.T.flatten().tolist())


def look(eye, target):
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    z = (target - eye) / np.linalg.norm(target - eye)
    x = np.cross(z, [0, 0, 1])
    x /= np.linalg.norm(x)
    T = np.eye(4)
    T[:3, :3] = np.c_[x, np.cross(z, x), z]
    T[:3, 3] = eye
    return T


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


def world_pose(prim):
    m = np.array(UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())).T
    return m[:3, :3], m[:3, 3]


def gf_quat(R):
    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, np.ascontiguousarray(R).flatten())
    return Gf.Quatf(*map(float, q))


def main():
    task = json.load(open(a.task))
    run_id = os.path.basename(os.path.abspath(a.run))
    for d in ("evidence", "videos", "trials"):
        os.makedirs(os.path.join(a.run, d), exist_ok=True)
    top = task["table"]["top_z_m"]
    origin = np.array([*TABLE_IN_WORLD, top])  # table top centre, MuJoCo frame
    base = origin + task["robot_base_in_table"]
    assert abs(base[2] - Z0) < 1e-9 and np.allclose(base[:2], 0), "the robot base must sit at MuJoCo (0, 0, Z0)"
    off = np.array([0.0, 0.0, Z0])  # Isaac position + off = MuJoCo position
    b = task["objects"]["box"]
    bx, by, bz = b["size_m"]

    # kinematic solver: the MuJoCo UR20 alone, base as in run_lift.build (yaw pi)
    spec = mujoco.MjSpec()
    add_ur20(spec, base)
    km = spec.compile()
    kin = UR20(km, mujoco.MjData(km))

    stage = stage_utils.create_new_stage()
    UsdPhysics.Scene.Define(stage, "/World/physicsScene").CreateGravityMagnitudeAttr(9.81)
    light = UsdLux.DistantLight.Define(stage, "/World/light")
    light.CreateIntensityAttr(3000.0)
    UsdGeom.Xformable(light).AddRotateXYZOp().Set(Gf.Vec3f(-35, 0, 45))
    UsdLux.DomeLight.Define(stage, "/World/dome").CreateIntensityAttr(600.0)

    def box_prim(path, size, pos, rgba, collide=True):
        c = UsdGeom.Cube.Define(stage, path)
        c.CreateSizeAttr(1.0)
        xf = UsdGeom.Xformable(c)
        t = xf.AddTranslateOp()
        t.Set(Gf.Vec3d(*map(float, pos)))
        o = xf.AddOrientOp()
        xf.AddScaleOp().Set(Gf.Vec3f(*map(float, size)))
        c.CreateDisplayColorAttr([Gf.Vec3f(*rgba[:3])])
        if collide:
            UsdPhysics.CollisionAPI.Apply(c.GetPrim())
        return c.GetPrim(), t, o

    sx, sy, sz = task["table"]["size_m"]
    box_prim("/World/table", (sx, sy, sz), origin - off - [0, 0, sz / 2], [0.55, 0.42, 0.3])
    box_prim("/World/pedestal", (0.3, 0.3, Z0), [0, 0, -Z0 / 2], [0.4, 0.4, 0.45], collide=False)
    boxp, box_t, box_o = box_prim("/World/box", (bx, by, bz), [0, 0, 0], b["rgba"])
    UsdPhysics.RigidBodyAPI.Apply(boxp)
    UsdPhysics.MassAPI.Apply(boxp).CreateMassAttr(b["mass_kg"])
    mat = UsdShade.Material.Define(stage, "/World/box_material")
    pm = UsdPhysics.MaterialAPI.Apply(mat.GetPrim())
    pm.CreateStaticFrictionAttr(b["friction"][0])
    pm.CreateDynamicFrictionAttr(b["friction"][0])
    UsdShade.MaterialBindingAPI.Apply(boxp).Bind(mat, UsdShade.Tokens.weakerThanDescendants, "physics")
    disc = UsdGeom.Cylinder.Define(stage, "/World/target")
    disc.CreateRadiusAttr(task["objects"]["target"]["radius_m"])
    disc.CreateHeightAttr(0.001)
    disc.CreateDisplayColorAttr([Gf.Vec3f(*task["objects"]["target"]["rgba"][:3])])
    disc_t = UsdGeom.Xformable(disc).AddTranslateOp()

    stage_utils.add_reference_to_stage(get_assets_root_path() + "/Isaac/Robots/UniversalRobots/ur20/ur20.usd", "/World/ur20")
    for p in Usd.PrimRange(stage.GetPrimAtPath("/World/ur20")):  # gravity off on the arm, as the MuJoCo arm's gravcomp
        if p.HasAPI(UsdPhysics.RigidBodyAPI):
            PhysxSchema.PhysxRigidBodyAPI.Apply(p).CreateDisableGravityAttr(True)
    w3 = stage.GetPrimAtPath("/World/ur20/wrist_3_link")

    # camera: run_lift's MuJoCo view (lookat origin + (-0.2, 0, 0.2), distance 2.6, azimuth 135, elevation -30)
    az, el = math.radians(135), math.radians(-30)
    fwd = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    lookat = origin + [-0.2, 0, 0.2] - off
    cam = UsdGeom.Camera.Define(stage, "/World/cam")
    cam.CreateHorizontalApertureAttr(20.955)
    cam.CreateVerticalApertureAttr(20.955 * H / W)
    cam.CreateFocalLengthAttr(20.955 / 2 / math.tan(math.radians(45) / 2) * H / W)  # MuJoCo's 45 degree vertical fovy
    cam.CreateClippingRangeAttr(Gf.Vec2f(0.01, 100.0))
    UsdGeom.Xformable(cam).AddTransformOp().Set(usd_matrix(look(lookat - 2.6 * fwd, lookat)))
    rp = rep.create.render_product("/World/cam", (W, H))
    ann = rep.AnnotatorRegistry.get_annotator("rgb")
    ann.attach(rp)

    print(f"scene physics dt {SimulationManager.get_physics_dt()}", flush=True)
    if a.physics_hz:
        SimulationManager.set_physics_dt(1 / a.physics_hz)
    steps = []
    step_sub = omni.physx.get_physx_interface().subscribe_physics_step_events(steps.append)  # noqa: F841
    omni.timeline.get_timeline_interface().play()
    for _ in range(5):
        app.update()
    art = Articulation("/World/ur20")
    boxr = RigidPrim("/World/box")
    for warm in range(600):
        app.update()
        if frame(ann) is not None:
            break
    if frame(ann) is None:
        raise SystemExit("RTX camera never produced a frame (Vulkan or GPU foundation failed); no seeds run")
    print(f"camera ready after {warm + 1} updates; dof {art.dof_names}", flush=True)

    # pad on wrist_3_link where the MuJoCo cup is, from both models at HOME
    art.set_dof_positions(np.array([HOME]))
    art.set_dof_position_targets(np.array([HOME]))
    for _ in range(10):
        app.update()
    Rw, pw = world_pose(w3)
    Rc, pc = kin.d.xmat[kin.cup].reshape(3, 3), kin.d.xpos[kin.cup] - off
    R_off, p_off = Rw.T @ Rc, Rw.T @ (pc - pw)
    print(f"wrist_3 vs MuJoCo cup at HOME: {np.round(pc - pw, 4).tolist()} m", flush=True)
    pad = UsdGeom.Cube.Define(stage, "/World/ur20/wrist_3_link/pad")
    pad.CreateSizeAttr(1.0)
    pad.CreateDisplayColorAttr([Gf.Vec3f(0.15, 0.15, 0.15)])
    pxf = UsdGeom.Xformable(pad)
    pxf.AddTranslateOp().Set(Gf.Vec3d(*map(float, p_off + R_off @ [0, 0, CUP_LEN / 2])))
    pxf.AddOrientOp().Set(gf_quat(R_off))
    pxf.AddScaleOp().Set(Gf.Vec3f(2 * PAD_HALF[0], 2 * PAD_HALF[1], CUP_LEN))
    UsdPhysics.CollisionAPI.Apply(pad.GetPrim())

    dt = 1 / 60
    lo_s, hi_s = map(int, a.seeds.split("-"))
    trials = []
    for seed in range(lo_s, hi_s + 1):
        done_path = os.path.join(a.run, "trials", f"seed_{seed:02d}.json")
        if os.path.exists(done_path):
            trials.append(json.load(open(done_path)))
            continue
        box_xy, yaw, target_xy = sample(task, seed)
        tgt = origin[:2] + target_xy
        disc_t.Set(Gf.Vec3d(tgt[0], tgt[1], top - Z0 + 0.0005))
        art.set_dof_positions(np.array([HOME]))
        art.set_dof_position_targets(np.array([HOME]))
        art.set_dof_velocities(np.zeros((1, 6)))
        boxr.set_world_poses(positions=np.array([[*(origin[:2] + box_xy), top - Z0 + bz / 2]]),
                             orientations=np.array([[math.cos(yaw / 2), 0, 0, math.sin(yaw / 2)]]))
        boxr.set_velocities(linear_velocities=np.zeros((1, 3)), angular_velocities=np.zeros((1, 3)))
        kin.d.qpos[kin.jq] = HOME
        st = {"q": np.array(HOME, float), "suction": False, "joint": None, "t": 0.0, "n": 0, "track": 0.0}
        ticks, snaps, hold, frames, s0 = [], [], None, [], len(steps)

        def tick():
            app.update()
            st["n"] += 1
            st["t"] = st["n"] * dt
            q = np.asarray(art.get_dof_positions()).reshape(-1)[:6]
            st["track"] = max(st["track"], float(np.abs(q - st["q"]).max()))
            kin.d.qpos[kin.jq] = q
            mujoco.mj_kinematics(km, kin.d)
            tip = kin.tip()
            pos, quat = boxr.get_world_poses()
            bp, bq = np.asarray(pos).reshape(-1)[:3] + off, np.asarray(quat).reshape(-1)[:4]
            bv = np.asarray(boxr.get_velocities()[0]).reshape(-1)[:3]
            ticks.append({"t": st["t"], "box_pos": bp, "box_quat": bq})
            snap = {"t": st["t"], "box_pos": bp, "box_vel": bv, "box_quat": bq, "suction_on": st["suction"],
                    "tool_pos": tip, "others_disp": []}
            if st["n"] % EVERY == 0:
                f = frame(ann)
                if f is not None:
                    frames.append(f)
                    snaps.append((len(ticks), snap))
            if hold is not None:
                hold.append(snap)
            return tip, bp

        def wait(seconds):
            for _ in range(int(round(seconds / dt))):
                tick()

        def go(target, seconds):  # as UR20.go: IK from the current measured pose, cosine-eased joint targets
            q1, q0 = kin.ik(target), st["q"].copy()
            n = max(1, int(round(seconds / dt)))
            for i in range(n):
                st["q"] = q0 + (1 - math.cos(math.pi * (i + 1) / n)) / 2 * (q1 - q0)
                art.set_dof_position_targets(np.array([st["q"]]))
                tick()
            wait(0.2)

        def suction(on):
            st["suction"] = on
            if on:
                tip, bp = tick()
                Rb = quat_to_R(np.asarray(boxr.get_world_poses()[1]).reshape(-1)[:4])
                local = Rb.T @ (tip - bp)  # pad centre in the box frame
                if abs(local[2] - bz / 2) <= 0.01 and abs(local[0]) <= bx / 2 and abs(local[1]) <= by / 2:
                    Rw_, pw_ = world_pose(w3)
                    j = UsdPhysics.FixedJoint.Define(stage, "/World/suction")
                    j.CreateBody0Rel().SetTargets(["/World/ur20/wrist_3_link"])
                    j.CreateBody1Rel().SetTargets(["/World/box"])
                    j.CreateLocalPos0Attr(Gf.Vec3f(*map(float, Rw_.T @ (bp - off - pw_))))
                    j.CreateLocalRot0Attr(gf_quat(Rw_.T @ Rb))
                    j.CreateLocalPos1Attr(Gf.Vec3f(0, 0, 0))
                    j.CreateLocalRot1Attr(Gf.Quatf(1, 0, 0, 0))
                    j.CreateBreakForceAttr(SUCTION_N)
                    j.CreateBreakTorqueAttr(SUCTION_N * PAD_HALF[1])  # the pad's grip on a lever of its half width
                    st["joint"] = True
                print(f"  suction on: pad at box-frame {np.round(local, 4).tolist()}, attached {st['joint']}", flush=True)
            elif st["joint"]:
                stage.RemovePrim("/World/suction")
                st["joint"] = None
            wait(0.5)

        t0 = time.time()
        wait(0.3)
        start_z = float(ticks[-1]["box_pos"][2])
        error, p = None, np.array([*(origin[:2] + box_xy), origin[2] + bz])
        try:  # controllers.scripted_ur20.lift_place, step for step
            m = a.move
            go(p + [0, 0, 0.15], 2.0 * m)
            go(p + [0, 0, -0.003], 1.0 * m)
            suction(True)
            go(p + [0, 0, 0.30], 1.5 * m)
            wait(2.5)
            go([*tgt, p[2] + 0.30], 2.0 * m)
            go([*tgt, origin[2] + bz + 0.002], 1.5 * m)
            suction(False)
            go([*tgt, origin[2] + bz + 0.15], 1.0 * m)
        except ValueError as e:
            error = str(e)
        finish = st["t"]
        hold = []
        wait(task["success"]["hold_s"])
        wall = time.time() - t0
        if st["joint"]:
            stage.RemovePrim("/World/suction")
        ctx = {"target_xy": tgt, "table_top_z": origin[2], "box_start_z": start_z}
        preds = predicates_lift.lift_box(task, ticks, hold, ctx)
        name = f"seed_{seed:02d}"
        vid = os.path.join(a.run, "videos", name + ".mp4")
        write_video(frames, vid, 60 // EVERY)
        sh = os.path.join(a.run, "evidence", name + "_sheet.jpg")
        k = success_frame(all(preds.values()), [predicates_lift.lift_box(task, ticks[:n], [s], ctx) for n, s in snaps])
        contact_sheet.build(vid, sh, k)
        final = hold[-1]["box_pos"]
        stp = steps[s0:]
        trials.append({
            "seed": seed, "success": all(preds.values()), "predicates": preds, "steps": st["n"], "sim_seconds": round(st["t"], 3),
            "video": f"$RTOS_ARTIFACTS/evidence/{run_id}/{name}.mp4", "video_sha256": sha(vid),
            "sheet": f"experiments/manip/{run_id}/evidence/{name}_sheet.jpg", "sheet_sha256": sha(sh), "traj": None,
            "box_start_in_table": [round(float(x), 4) for x in (*box_xy, yaw)],
            "target_in_table": [round(float(x), 4) for x in target_xy],
            "final_xy_err_m": round(float(np.linalg.norm(final[:2] - tgt)), 4),
            "behaviour": {"max_lift_m": round(float(max(t["box_pos"][2] for t in ticks) - start_z), 4),
                          "max_tilt_deg": round(max(predicates_lift.tilt_deg(t["box_quat"]) for t in ticks), 2),
                          "max_penetration_m": None, "penetration": None, "time_to_finish_s": round(finish, 3),
                          "max_joint_tracking_rad": round(st["track"], 4)},
            "controller_error": error, "black_frames": int(sum(f.max() < 10 for f in frames)),
            "physics_steps": len(stp), "physics_dt_s": round(float(np.median(stp)), 6) if stp else None,
            "updates": st["n"], "wall_s": round(wall, 3)})
        json.dump(trials[-1], open(done_path + ".tmp", "w"))
        os.replace(done_path + ".tmp", done_path)
        t = trials[-1]
        print(f"seed {seed}: {'ok  ' if t['success'] else 'FAIL'} err {t['final_xy_err_m']} lift {t['behaviour']['max_lift_m']} "
              f"tilt {t['behaviour']['max_tilt_deg']} track {t['behaviour']['max_joint_tracking_rad']} "
              f"{[k for k, v in preds.items() if not v]} {error or ''}", flush=True)
    with open(os.path.join(a.run, "trials.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(x) for x in trials) + "\n")
    n_succ = sum(x["success"] for x in trials)
    m = {"run_id": run_id, "script": "sim/manip/isaac_t2.py", "task": task["task"], "robot": "isaac_ur20_asset",
         "scene": "bare_table_isaac", "split": "report" if lo_s < 100 else "dev", "move_scale": a.move,
         "n_trials": len(trials), "seeds": [x["seed"] for x in trials], "n_success": n_succ, "success_rate": n_succ / len(trials),
         "median_max_tilt_deg": round(float(np.median([x["behaviour"]["max_tilt_deg"] for x in trials])), 2),
         "mean_time_to_finish_s": round(float(np.mean([x["behaviour"]["time_to_finish_s"] for x in trials])), 3),
         "median_final_xy_err_m": round(float(np.median([x["final_xy_err_m"] for x in trials])), 4),
         "max_joint_tracking_rad": max(x["behaviour"]["max_joint_tracking_rad"] for x in trials),
         "physics_dt_s": float(np.median([x["physics_dt_s"] for x in trials if x.get("physics_dt_s")] or [dt])),
         "sim_updates_per_s": round(sum(x["updates"] for x in trials) / sum(x["wall_s"] for x in trials), 2),
         "black_frames": sum(x["black_frames"] for x in trials),
         "gpu": open(os.path.join(a.run, "gpu.txt")).read().strip() if os.path.exists(os.path.join(a.run, "gpu.txt")) else None}
    json.dump(m, open(os.path.join(a.run, "metrics.json"), "w"), indent=1)
    print(f"{n_succ} of {len(trials)} succeeded", flush=True)


def quat_to_R(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


main()
app.close()
