"""T1 pick_place_cube in Isaac Sim 6.0.1, headless, with the stock Franka pick-and-place controller and two RTX cameras.

  python isaac_t1.py <run_dir> --seeds 0-19 [--task pick_place_cube.json --cameras delivery_area.json --predicates DIR]
                    [--twin twins/<scene>/<version>]   (needs RTOS_ARTIFACTS holding the twin binaries)

Runs inside an Isaac Sim 6.0.1 container on CHTC (sim/manip/chtc/isaac_job.sh). Same table layout as
run_trials.py: table top centre at world (0.5, 0, 0.75), robot base at (0, 0, 0.75). Cameras: franka_exterior from
sim/manip/cameras/delivery_area.json (same frame), and a wrist camera on panda_hand.
Controller: isaacsim.robot.experimental.manipulators.examples.franka.pick_place.FrankaPickPlace, unchanged; only the
cube, target and robot base are placed. Writes metrics.json, trials.jsonl, evidence/ and videos/ in run_dir.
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
ap.add_argument("--task", default="pick_place_cube.json")
ap.add_argument("--twin", help="recon twin package dir (twins/<scene>/<version>): the table is set on its free floor (M4)")
ap.add_argument("--appearance", help="with --twin: another appearance file in the twin's recon frame (predictivity runs)")
ap.add_argument("--collider", help="with --twin: another collider .ply in the twin's recon frame (predictivity runs)")
ap.add_argument("--layout", choices=("table", "floor"), default="table",
                help="floor: no table; robot base, cube and target on the floor (twin collider or stock ground), same offsets from the base")
ap.add_argument("--place", help="with --twin: fixed base pose x,y,yaw_deg in the twin frame instead of load_twin.place")
ap.add_argument("--cameras", default="delivery_area.json")
ap.add_argument("--predicates", default=".")
ap.add_argument("--yaw-grasp", action="store_true", help="turn the stock controller's hand by the cube yaw (wrapped to 45 deg)")
ap.add_argument("--policy", default=None, help="host:port of an openpi policy server; it drives the arm instead of the stock controller")
ap.add_argument("--policy-s", type=float, default=15.0, help="seconds of policy control per episode before the hold window")
ap.add_argument("--prompt", default="pick up the red cube and place it on the green disc")
ap.add_argument("--open-on-arrival-mm", type=float, default=None,
                help="hold the stock controller's carry phase until panda_hand is within this many mm of its target, then open")
ap.add_argument("--arrival-cap-s", type=float, default=3.0, help="longest extra carry time for --open-on-arrival-mm")
ap.add_argument("--physics-hz", type=int, default=None, help="PhysX steps per second (default: the scene's own); control and video stay at 60 Hz updates")
a = ap.parse_args()

from isaacsim import SimulationApp  # noqa: E402

app = SimulationApp({"headless": True})
import omni.kit.app  # noqa: E402

for ext in ("isaacsim.core.experimental.objects", "isaacsim.core.experimental.prims",
            "isaacsim.robot.experimental.manipulators.examples", "omni.replicator.core"):
    omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate(ext, True)

import numpy as np  # noqa: E402
import omni.replicator.core as rep  # noqa: E402
import omni.physx  # noqa: E402
import omni.timeline  # noqa: E402
from PIL import Image  # noqa: E402
from pxr import Gf, UsdGeom, UsdShade  # noqa: E402
import isaacsim.core.experimental.utils.stage as stage_utils  # noqa: E402
from isaacsim.core.experimental.objects import Cube  # noqa: E402
from isaacsim.core.experimental.prims import GeomPrim  # noqa: E402
from isaacsim.core.simulation_manager import SimulationManager  # noqa: E402
from isaacsim.robot.experimental.manipulators.examples.franka.pick_place import FrankaPickPlace  # noqa: E402

sys.path.insert(0, a.predicates)
import predicates  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "harness"))
import contact_sheet  # noqa: E402  shared sheet builder (in the job folder on CHTC)
from success_step import success_frame  # noqa: E402

if a.policy:  # openpi_client and its two pure-python deps are put on PYTHONPATH by the job (chtc/isaac_vla_job.sh)
    import collections
    from openpi_client import image_tools, websocket_client_policy
    host, port = a.policy.split(":")
    client = websocket_client_policy.WebsocketClientPolicy(host, int(port))
POLICY_HZ_EVERY = 3   # 20 Hz control at the 60 Hz update rate, as LIBERO
POLICY_STEP_M = 0.05  # LIBERO's OSC controller scales a position action of 1 to 0.05 m per control step
REPLAN = 5

TABLE = np.array([0.5, 0.0])
FLOOR_FOOTPRINT = [(-0.1, -0.4), (0.9, -0.4), (0.9, 0.4), (-0.1, 0.4)]  # floor layout work area, base at its back edge
TCP = 0.1034          # panda_hand origin to fingertip centre
FPS_EVERY = 2         # record every 2nd update: 30 fps at the default 60 Hz
EXT_WH, WRIST_WH = (1280, 720), (640, 480)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def sample(task, seed):  # identical draws to run_trials.sample
    r, rnd = np.random.default_rng(seed), task["randomization"]
    lo, hi = np.array(rnd["cube_xy_in_table"])
    cube_xy = r.uniform(lo, hi)
    yaw = r.uniform(*rnd["cube_yaw_rad"])
    lo, hi = np.array(rnd["target_xy_in_table"])
    while True:
        target_xy = r.uniform(lo, hi)
        if np.linalg.norm(target_xy - cube_xy) >= rnd["target_min_dist_from_cube_m"]:
            return cube_xy, yaw, target_xy


def usd_matrix(T_cv):
    T = np.array(T_cv, float)
    T[:3, :3] = T[:3, :3] @ np.diag([1, -1, -1])  # OpenCV (z forward, y down) to USD (look down -z, y up)
    return Gf.Matrix4d(*T.T.flatten().tolist())  # USD uses row vectors


def look(eye, target):
    """OpenCV camera pose (x right, y down, z forward) at eye, looking at target, world +z up."""
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    z = (target - eye) / np.linalg.norm(target - eye)
    x = np.cross(z, [0, 0, 1])
    x /= np.linalg.norm(x)
    T = np.eye(4)
    T[:3, :3] = np.c_[x, np.cross(z, x), z]
    T[:3, 3] = eye
    return T


def camera(stage, path, T_cv, fx, w, h):
    cam = UsdGeom.Camera.Define(stage, path)
    ap_mm = 20.955
    cam.CreateHorizontalApertureAttr(ap_mm)
    cam.CreateVerticalApertureAttr(ap_mm * h / w)
    cam.CreateFocalLengthAttr(fx * ap_mm / w)
    cam.CreateClippingRangeAttr(Gf.Vec2f(0.01, 100.0))
    xf = UsdGeom.Xformable(cam)
    xf.ClearXformOpOrder()
    return xf.AddTransformOp()


def axis_angle(q):
    w, x, y, z = q
    w = max(-1.0, min(1.0, w))
    s = math.sqrt(max(1e-12, 1 - w * w))
    return np.array([x, y, z]) / s * 2 * math.acos(w) if s > 1e-6 else np.zeros(3)


def quat_to_R(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def frame(ann):
    """RGB uint8 image from an rgb annotator, or None while the renderer has nothing yet."""
    d = np.asarray(ann.get_data())
    return d[..., :3].copy() if d.ndim == 3 and d.size else None


def vram_by_process(run):
    """Peak GPU memory per process from vram_apps.csv ('ts,pid,mib'), largest first; empty if the sampler saw no pids."""
    peaks = {}
    p = os.path.join(run, "vram_apps.csv")
    for row in (open(p) if os.path.exists(p) else []):
        f = row.strip().split(",")
        if len(f) == 3 and f[2].isdigit():
            peaks[f[1]] = max(peaks.get(f[1], 0), int(f[2]))
    return sorted(peaks.values(), reverse=True)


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


def main():
    task = json.load(open(a.task))
    cams = {c["name"]: c for c in json.load(open(a.cameras))}
    floor = a.layout == "floor"
    drop = task["table"]["top_z_m"] if floor else 0.0  # floor layout: everything the table carried sits this much lower
    top = task["table"]["top_z_m"] - drop
    rest_z = top + task["objects"]["cube"]["size_m"] / 2
    run_id = os.path.basename(os.path.abspath(a.run))
    for d in ("evidence", "videos", "trials"):
        os.makedirs(os.path.join(a.run, d), exist_ok=True)

    stage = stage_utils.create_new_stage()
    scene = "bare_table_isaac"
    if a.twin:  # world stays the table frame; the twin goes where load_twin.place puts the T1 footprint in it
        import load_twin
        twin = load_twin.load(a.twin, appearance=a.appearance, collider=a.collider)
        if a.place:
            x, y, yaw = (float(v) for v in a.place.split(","))
            c, s_ = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
            T_place = np.array([[c, -s_, 0, x], [s_, c, 0, y], [0, 0, 1, twin["frame"]["floor_z"]], [0, 0, 0, 1]])
        else:
            T_place = load_twin.place(twin, footprint=FLOOR_FOOTPRINT if floor else load_twin.T1_FOOTPRINT)
        twin["_T"] = np.linalg.inv(T_place) @ twin["_T"]
        load_twin.add_to_stage(stage, twin)
        if twin["appearance"]["kind"] == "nurec_usdz":  # recon card 28: the splat colours are display-referred, so a
            import carb  # linear tone map (not Isaac's default ACES) matches 3DGRUT's render; exposure stays default
            carb.settings.get_settings().set("/rtx/post/tonemap/op", 1)
            carb.settings.get_settings().set("/rtx/post/tonemap/enableSrgbToGamma", True)
        scene = f"twin_{twin['scene']}_{twin['version']}"
    if floor:
        scene += "_floor"
    sx, sy, sz = task["table"]["size_m"]
    if not floor:
        Cube("/World/table", sizes=1.0, scales=[sx, sy, sz], positions=[TABLE[0], TABLE[1], top - sz / 2], colors=[0.55, 0.42, 0.3])
        GeomPrim(paths="/World/table", apply_collision_apis=True)
    disc = UsdGeom.Cylinder.Define(stage, "/World/target")
    disc.CreateRadiusAttr(task["objects"]["target"]["radius_m"])
    disc.CreateHeightAttr(0.001)
    disc.CreateDisplayColorAttr([Gf.Vec3f(*task["objects"]["target"]["rgba"][:3])])
    disc_xf = UsdGeom.Xformable(disc)
    disc_t = disc_xf.AddTranslateOp()

    pp = FrankaPickPlace()
    s = task["objects"]["cube"]["size_m"]
    pp.setup_scene(cube_initial_position=np.array([0.5, 0.0, rest_z]), cube_size=np.array([s, s, s]),
                   target_position=np.array([0.5, 0.2, rest_z + TCP + 0.005]))
    pp.robot.set_world_poses(positions=[0.0, 0.0, top], orientations=[1.0, 0.0, 0.0, 0.0])
    if a.twin:  # the stock scene adds its own environment (warehouse, grid ground): the twin replaces it
        keep = {"table", "target", "twin", "Cube", "robot", "exterior_cam"}
        for prim in list(stage.GetPrimAtPath("/World").GetChildren()):
            t = prim.GetTypeName()
            if prim.GetName() not in keep and t != "PhysicsScene" and "Light" not in t:
                print(f"twin run: deactivated stock prim {prim.GetPath()} ({t})", flush=True)
                prim.SetActive(False)
    # the stock scene binds a blue material; the task's judge questions say red: unbind it and set the display colour
    cube_prim = stage.GetPrimAtPath("/World/Cube")
    UsdShade.MaterialBindingAPI(cube_prim).UnbindAllBindings()
    UsdGeom.Gprim(cube_prim).CreateDisplayColorAttr([Gf.Vec3f(*task["objects"]["cube"]["rgba"][:3])])
    e = dict(cams["franka_exterior"])
    e["T_twin_from_cam"] = np.array(e["T_twin_from_cam"], float)
    e["T_twin_from_cam"][2, 3] -= drop
    ext_op = camera(stage, "/World/exterior_cam", e["T_twin_from_cam"], e["fx"], *EXT_WH)
    ext_op.Set(usd_matrix(e["T_twin_from_cam"]))
    Tw = np.eye(4)  # OpenCV axes equal to the hand's: looks along hand +z, towards the fingers
    Tw[:3, 3] = [0.06, 0.0, 0.03]
    camera(stage, "/World/robot/panda_hand/wrist_cam", Tw, 400, *WRIST_WH).Set(usd_matrix(Tw))
    rp_ext = rep.create.render_product("/World/exterior_cam", EXT_WH)
    rp_wr = rep.create.render_product("/World/robot/panda_hand/wrist_cam", WRIST_WH)
    ann_ext = rep.AnnotatorRegistry.get_annotator("rgb")
    ann_ext.attach(rp_ext)
    ann_wr = rep.AnnotatorRegistry.get_annotator("rgb")
    ann_wr.attach(rp_wr)

    print(f"scene physics dt {SimulationManager.get_physics_dt()}", flush=True)
    if a.physics_hz:
        SimulationManager.set_physics_dt(1 / a.physics_hz)
        print(f"physics dt set to {SimulationManager.get_physics_dt()}", flush=True)
    steps = []  # the dt of every PhysX step, as PhysX reports it: the step actually used, not the one asked for
    step_sub = omni.physx.get_physx_interface().subscribe_physics_step_events(steps.append)  # noqa: F841 kept alive
    # release logging: the update of the controller's first open command after a close (width-based if it never calls these)
    rel = {"n_now": 0, "closed": False, "n": None, "src": None}
    _close, _open = pp.robot.close_gripper, pp.robot.open_gripper

    def close_g(*x, **k):
        rel["closed"] = True
        return _close(*x, **k)

    def open_g(*x, **k):
        if rel["closed"] and rel["n"] is None:
            rel["n"], rel["src"] = rel["n_now"], "command"
        return _open(*x, **k)
    pp.robot.close_gripper, pp.robot.open_gripper = close_g, open_g

    omni.timeline.get_timeline_interface().play()
    for warm in range(600):  # RTX annotators return empty arrays until the renderer has produced frames
        app.update()
        if frame(ann_ext) is not None and frame(ann_wr) is not None:
            break
    if frame(ann_ext) is None or frame(ann_wr) is None:
        raise SystemExit("RTX cameras never produced a frame (Vulkan or GPU foundation failed); no seeds run")
    print(f"cameras ready after {warm + 1} updates", flush=True)
    if a.twin:  # evidence: one wide frame of the table in the twin, from 5 m out and 2.5 m up
        ext_op.Set(usd_matrix(look([-4.5, -2.0, 2.5 - drop], [0.5, 0.0, 0.6 - drop])))
        for _ in range(8):  # RTX annotator output trails the scene by a few updates
            app.update()
        Image.fromarray(frame(ann_ext)).save(os.path.join(a.run, "evidence", "twin_overview.jpg"), quality=85)
        ext_op.Set(usd_matrix(e["T_twin_from_cam"]))
        for _ in range(8):
            app.update()
    dt = 1 / 60
    lo_s, hi_s = map(int, a.seeds.split("-"))
    trials, latency = [], []
    for seed in range(lo_s, hi_s + 1):
        done_path = os.path.join(a.run, "trials", f"seed_{seed:02d}.json")
        if os.path.exists(done_path):  # finished before an eviction; the job restarted with the run folder
            trials.append(json.load(open(done_path)))
            print(f"seed {seed}: done before restart", flush=True)
            continue
        cube_xy, yaw, target_xy = sample(task, seed)
        cube_w = np.array([*(TABLE + cube_xy), rest_z])
        tgt_w = TABLE + target_xy
        pp.reset(cube_position=cube_w, cube_orientation=np.array([math.cos(yaw / 2), 0, 0, math.sin(yaw / 2)]))
        pp.target_position = np.array([tgt_w[0], tgt_w[1], rest_z + TCP + 0.005])
        if a.yaw_grasp:  # the stock controller asks for this every step; [0, 1, 0, 0] (wxyz) turned by the wrapped cube yaw
            g = (yaw + math.pi / 4) % (math.pi / 2) - math.pi / 4
            pp.robot.get_downward_orientation = lambda g=g: [0.0, math.cos(g / 2), math.sin(g / 2), 0.0]
        disc_t.Set(Gf.Vec3d(tgt_w[0], tgt_w[1], top + 0.0005))
        ext, snaps, wrist, hold, drops, t, n, empty = [], [], [], None, 0, 0.0, 0, 0
        # progress score: grasped = the cube rose > 0.02 m above where it sat when the fingers first closed (a cube that
        # settles into a dip before the grasp is measured from the dip, not from the nominal rest height)
        zbase, zmax, wtop, closed_once = None, -1e9, 0.0, False
        t0 = time.time()
        limit = int(task["time_limit_s"] / dt)
        hold_n = int(task["success"]["hold_s"] / dt)
        finish = None
        rel.update(closed=False, n=None, src=None)
        arrival, cap_n = {"wait": 0}, int(a.arrival_cap_s / dt)
        lifted, wmin, at_open, at_rise, trace, s0 = False, 1.0, None, None, [], len(steps)
        plan = collections.deque() if a.policy else None
        while n < limit:
            rel["n_now"] = n
            if a.policy:
                if finish is None and t >= a.policy_s:
                    finish, hold = t, []
                elif finish is None and n % POLICY_HZ_EVERY == 0:
                    dof, hpos, hq = pp.robot.get_current_state()
                    dof, hpos, hq = np.asarray(dof)[0], np.asarray(hpos)[0], np.asarray(hq)[0]
                    if not plan:
                        fe, fw = frame(ann_ext), frame(ann_wr)
                        if fe is not None and fw is not None:
                            el = {"observation/image": image_tools.convert_to_uint8(image_tools.resize_with_pad(fe, 224, 224)),
                                  "observation/wrist_image": image_tools.convert_to_uint8(image_tools.resize_with_pad(fw, 224, 224)),
                                  "observation/state": np.concatenate((hpos - [0.0, 0.0, top], axis_angle(hq), [dof[7], -dof[8]])).astype(np.float32),
                                  "prompt": a.prompt}
                            tq = time.time()
                            plan.extend(np.asarray(client.infer(el)["actions"])[:REPLAN])
                            latency.append(1000 * (time.time() - tq))
                    if plan:
                        act = plan.popleft()
                        pp.robot.set_end_effector_pose(position=hpos + np.clip(act[:3], -1, 1) * POLICY_STEP_M,
                                                       orientation=pp.robot.get_downward_orientation())
                        pp.robot.close_gripper() if act[6] > 0 else pp.robot.open_gripper()
            elif not pp.is_done():
                pp.forward()
                # the stock carry phase (4) lasts a fixed 80 updates; on arrival mode it ends only when the hand is there
                if a.open_on_arrival_mm and pp._event == 5 and pp._step == 0 and arrival["wait"] < cap_n:
                    if np.linalg.norm(np.asarray(pp.robot.get_current_state()[1])[0] - pp.target_position) > a.open_on_arrival_mm / 1000:
                        pp._event, pp._step = 4, pp.events_dt[4] - 1
                        arrival["wait"] += 1
            elif finish is None:
                finish, hold = t, []
            app.update()
            n += 1
            t = n * dt
            cpos = pp.cube.get_world_poses()[0].numpy()[0]
            cvel = pp.cube.get_velocities()[0].numpy()[0]
            dof, hpos, hq = pp.robot.get_current_state()
            dof, hpos, hq = np.asarray(dof)[0], np.asarray(hpos)[0], np.asarray(hq)[0]
            tip = hpos + quat_to_R(hq)[:, 2] * TCP
            width = float(dof[7] + dof[8])
            if not closed_once:
                zbase, wtop = float(cpos[2]), max(wtop, width)
                closed_once = width < wtop - 0.005
            else:
                zmax = max(zmax, float(cpos[2]))
            drops += bool(cvel[2] < -0.3 and width < 0.06 and cpos[2] > rest_z + 0.02 and finish is None)
            if rel["n"] is None and finish is None:  # fallback: the fingers part by 2 mm after the cube was lifted
                lifted |= bool(cpos[2] > rest_z + 0.02)
                wmin = min(wmin, width) if lifted else wmin
                if lifted and width > wmin + 0.002:
                    rel["n"], rel["src"] = n, "width"
            if rel["n"] is not None:
                if at_open is None:
                    at_open = (t, tip.copy(), cpos.copy())
                if at_rise is None and not a.policy and pp._event >= 6:  # stock retract (phase 6) has started
                    at_rise = cpos.copy()
                trace.append([round(t, 4), *(round(float(v), 4) for v in cpos)])
            tick = {"t": t, "cube_pos": cpos, "cube_vel": cvel, "finger_width": width, "tip_pos": tip, "others_disp": []}
            if n % FPS_EVERY == 0:
                fe, fw = frame(ann_ext), frame(ann_wr)
                empty += (fe is None) + (fw is None)
                if fe is not None:
                    ext.append(fe)
                    snaps.append(tick)  # snaps[i] is the state in video frame i
                if fw is not None:
                    wrist.append(fw)
            if hold is not None:
                hold.append(tick)
                if len(hold) >= hold_n:
                    break
        wall = time.time() - t0
        name = f"seed_{seed:02d}"
        vid = os.path.join(a.run, "videos", name + ".mp4")
        write_video(ext, vid, 60 // FPS_EVERY)
        wvid = os.path.join(a.run, "videos", name + "_wrist.mp4")
        write_video(wrist, wvid, 60 // FPS_EVERY)
        sh = os.path.join(a.run, "evidence", name + "_sheet.jpg")
        Image.fromarray(wrist[len(wrist) // 4]).save(os.path.join(a.run, "evidence", name + "_wrist.jpg"), quality=85)
        ctx = {"target_xy": tgt_w, "table_top_z": top}
        preds = predicates.pick_place_cube(task, hold or [], ctx)
        contact_sheet.build(vid, sh, success_frame(all(preds.values()), [predicates.pick_place_cube(task, [k], ctx) for k in snaps]))
        final = (hold or [{"cube_pos": cpos}])[-1]["cube_pos"]
        st = steps[s0:]
        release = None if at_open is None else {
            "src": rel["src"], "t": round(at_open[0], 4),
            "tcp_at_open": [round(float(v), 4) for v in at_open[1]], "cube_at_open": [round(float(v), 4) for v in at_open[2]],
            "cube_rest": [round(float(v), 4) for v in final],
            "tcp_aim_err_m": round(float(np.linalg.norm(at_open[1][:2] - tgt_w)), 4),
            "slide_m": round(float(np.linalg.norm(np.asarray(final)[:2] - at_open[1][:2])), 4),  # from the fingertip (card 14)
            "cube_offset_in_fingers_m": round(float(np.linalg.norm(at_open[2][:2] - at_open[1][:2])), 4),
            "cube_move_after_open_m": round(float(np.linalg.norm(np.asarray(final)[:2] - at_open[2][:2])), 4),
            "cube_move_in_rise_m": None if at_rise is None else round(float(np.linalg.norm(np.asarray(final)[:2] - at_rise[:2])), 4),
            "tcp_height_above_rest_m": round(float(at_open[1][2] - final[2]), 4), "arrival_wait_updates": arrival["wait"],
            "trace_t_x_y_z": trace}
        trials.append({"seed": seed, "success": all(preds.values()), "predicates": preds, "steps": n,
                       "sim_seconds": round(t, 3),
                       "video": f"$RTOS_ARTIFACTS/evidence/{run_id}/{name}.mp4", "video_sha256": sha(vid),
                       "wrist_video": f"$RTOS_ARTIFACTS/evidence/{run_id}/{name}_wrist.mp4",
                       "sheet": f"experiments/manip/{run_id}/evidence/{name}_sheet.jpg", "sheet_sha256": sha(sh),
                       "traj": None, "cube_start_in_table": [round(float(x), 4) for x in (*cube_xy, yaw)],
                       "target_in_table": [round(float(x), 4) for x in target_xy],
                       "final_xy_err_m": round(float(np.linalg.norm(np.asarray(final)[:2] - tgt_w)), 4),
                       "behaviour": {"drop_ticks": drops, "time_to_finish_s": finish, "penetration": None,
                                     "cube_max_lift_m": round(max(0.0, zmax - zbase), 4) if closed_once else 0.0},
                       "release": release,
                       "physics_steps": len(st), "physics_dt_s": round(float(np.median(st)), 6) if st else None, "empty_camera_frames": empty, "black_frames": int(sum(f.max() < 10 for f in ext)), "updates": n, "wall_s": round(wall, 3), "updates_per_s": round(n / wall, 2)})
        json.dump(trials[-1], open(done_path + ".tmp", "w"))
        os.replace(done_path + ".tmp", done_path)
        print(f"seed {seed}: {'ok  ' if trials[-1]['success'] else 'FAIL'} err {trials[-1]['final_xy_err_m']} "
              f"{[k for k, v in preds.items() if not v]} {n / wall:.1f} updates/s", flush=True)
    with open(os.path.join(a.run, "trials.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(x) for x in trials) + "\n")
    n_succ = sum(x["success"] for x in trials)
    upd_total, wall_total = sum(x["updates"] for x in trials), sum(x["wall_s"] for x in trials)
    vram = [int(r.split(",")[1]) for r in open(os.path.join(a.run, "vram_total.csv")) if r.count(",") == 1 and r.split(",")[1].strip().isdigit()] \
        if os.path.exists(os.path.join(a.run, "vram_total.csv")) else []
    m = {"run_id": run_id, "script": "sim/manip/isaac_t1.py", "task": task["task"], "scene": scene,
         "split": "report" if lo_s < 100 else "dev", "yaw_grasp": a.yaw_grasp, "policy": "openpi " + a.policy if a.policy else None, "n_trials": len(trials), "seeds": [x["seed"] for x in trials],
         "n_success": n_succ, "success_rate": n_succ / len(trials),
         "sim_updates_per_s": round(upd_total / wall_total, 2), "peak_vram_total_mib": max(vram, default=None),
         "gpu": open(os.path.join(a.run, "gpu.txt")).read().strip() if os.path.exists(os.path.join(a.run, "gpu.txt")) else None, "physics_dt_s": float(np.median([x["physics_dt_s"] for x in trials if x.get("physics_dt_s")] or [dt])),
         "physics_steps_per_update": round(sum(x.get("physics_steps", 0) for x in trials) / upd_total, 3),
         "cameras": {"exterior": list(EXT_WH), "wrist": list(WRIST_WH)},
         "layout": a.layout, "place": a.place,
         "tonemap_op": 1 if a.twin and twin["appearance"]["kind"] == "nurec_usdz" else "isaac default (6, ACES)",
         "twin_files": {k: {"file": twin[k]["file"], "sha256": twin[k]["sha256"]} for k in ("appearance", "collider")} if a.twin else None,
         # the first call includes the policy's JIT compile: reported apart, left out of mean and p95
         "policy_first_call_ms": round(latency[0], 1) if latency else None,
         "policy_latency_ms_mean": round(float(np.mean(latency[1:])), 1) if len(latency) > 1 else None,
         "policy_latency_ms_p95": round(float(np.percentile(latency[1:], 95)), 1) if len(latency) > 1 else None,
         "policy_calls": len(latency), "peak_vram_by_process_mib": vram_by_process(a.run),
         "job_starts": sum(1 for _ in open(os.path.join(a.run, "attempts.log"))) if os.path.exists(os.path.join(a.run, "attempts.log")) else 1,
         "median_final_xy_err_m": round(float(np.median([x["final_xy_err_m"] for x in trials])), 4),
         "mean_final_xy_err_m": round(float(np.mean([x["final_xy_err_m"] for x in trials])), 4)}
    r = [x["release"] for x in trials if x.get("release")]
    m.update({"n_release_logged": len(r), "release_src": sorted({x["src"] for x in r}),
              "mean_tcp_aim_err_m": round(float(np.mean([x["tcp_aim_err_m"] for x in r])), 4) if r else None,
              "mean_release_slide_m": round(float(np.mean([x["slide_m"] for x in r])), 4) if r else None,
              "mean_cube_offset_in_fingers_m": round(float(np.mean([x["cube_offset_in_fingers_m"] for x in r])), 4) if r else None,
              "mean_cube_move_after_open_m": round(float(np.mean([x["cube_move_after_open_m"] for x in r])), 4) if r else None,
              "max_cube_move_in_rise_m": round(float(max(x["cube_move_in_rise_m"] or 0 for x in r)), 4) if r else None,
              "open_on_arrival_mm": a.open_on_arrival_mm,
              "max_tcp_height_above_rest_m": round(float(max(x.get("tcp_height_above_rest_m", 0) for x in r)), 4) if r else None,
              "n_arrival_capped": sum(x.get("arrival_wait_updates", 0) >= int(a.arrival_cap_s * 60) for x in r)})
    json.dump(m, open(os.path.join(a.run, "metrics.json"), "w"), indent=1)
    print(f"{n_succ} of {len(trials)} succeeded, {m['sim_updates_per_s']} updates/s with 2 RTX cameras", flush=True)


main()
app.close()
