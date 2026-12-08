"""Isaac Sim backend for run_fleet.py: the stock flat-terrain walking policies (H1, Go2, ANYmal) in a scene, driven by
run_fleet.Fleet at 50 Hz, filmed by one fixed RTX camera at 25 fps. Runs on Isaac Sim 6.1+ (RobotPolicyRunner, the
AWS AMI) or 6.0.1 (per-robot policy classes, ecm-sim-v4.sif on CHTC).

One trial per process (SimulationApp cannot start twice). ponytail: about a minute of app start per seed; reset the
stage in one app if seed count makes that matter.
Scenes (scenario "scene"): {"usd": "stock:/Isaac/..."} from the asset root, {"usd": "<path>"} a local USD, or
{"twin": "twins/<scene>/<version>"} through manip's sim/manip/load_twin.py (appearance plus collider, no ground).
"""
import math
import os
import sys

from isaacsim import SimulationApp

W, H = 960, 540  # medium quality demo renders
app = SimulationApp({"headless": True, "width": W, "height": H})

import numpy as np  # noqa: E402
import omni.replicator.core as rep  # noqa: E402
import omni.timeline  # noqa: E402
import warp as wp  # noqa: E402
from PIL import Image  # noqa: E402
from pxr import Gf, UsdGeom, UsdLux  # noqa: E402
import isaacsim.core.experimental.utils.stage as stage_utils  # noqa: E402
from isaacsim.core.simulation_manager import SimulationManager  # noqa: E402
from isaacsim.core.simulation_manager.impl.isaac_events import IsaacEvents  # noqa: E402
from isaacsim.storage.native import get_assets_root_path  # noqa: E402

try:  # Isaac Sim 6.1 and later (AWS AMI): one RobotPolicyRunner per robot, as demos/multi_robot_scene.py
    from isaacsim.robot.policy.examples import RobotPolicyRunner, get_anymal_spec, get_go2_spec, get_h1_spec  # noqa: E402
    SPEC = {"h1": get_h1_spec, "go2": get_go2_spec, "anymal": get_anymal_spec}
except ImportError:  # Isaac Sim 6.0.1 (ecm-sim-v4.sif on CHTC): the per-robot policy classes
    from isaacsim.robot.policy.examples.robots import (AnymalFlatTerrainPolicy, Go2FlatTerrainPolicy,  # noqa: E402
                                                       H1FlatTerrainPolicy)
    SPEC = None
    POLICY = {"h1": H1FlatTerrainPolicy, "go2": Go2FlatTerrainPolicy, "anymal": AnymalFlatTerrainPolicy}


class Bot:
    """One walking robot on whichever policy API this Isaac Sim has: start(), step(cmd), pose() -> (p, q wxyz)."""

    def __init__(self, kind, path, pos, quat):
        if SPEC:
            self.r = RobotPolicyRunner(SPEC[kind](), prim_path=path, position=pos, orientation=quat)
            self.r.spawn()
            assert abs(self.r.physics_dt - PHYS_DT) < 1e-9, f"{kind} trains at {self.r.physics_dt} s, scene runs {PHYS_DT}"
        else:
            self.r = POLICY[kind](prim_path=path, position=pos, orientation=quat)

    def start(self, cmd):
        if SPEC:
            self.r.restart_from_default_state(cmd)
        else:
            self.r.initialize()
            self.r.post_reset()

    def step(self, dt, cmd):
        if SPEC:
            self.r.step(self.r.physics_dt, cmd)
        else:
            import torch
            self.r.forward(dt, torch.as_tensor(cmd, device="cuda"))

    def pose(self):
        p, q = (self.r.articulation if SPEC else self.r.robot).get_world_poses()
        conv = lambda v: np.asarray(wp.to_torch(v).cpu().numpy() if isinstance(v, wp.array) else
                                    (v.numpy() if hasattr(v, "numpy") else v)).reshape(-1)
        return conv(p), conv(q)
SPAWN_Z = {"h1": 1.05, "go2": 0.4, "anymal": 0.7}  # stock examples
PHYS_DT, RENDER_DT, CTRL_EVERY = 0.005, 0.04, 4  # 200 Hz physics (all three policies trained there), 50 Hz fleet


def _scene(stage, spec):
    if "twin" in spec:
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, os.environ.get("FLEET_MANIP_DIR", os.path.join(here, "..", "manip")))
        import load_twin
        load_twin.add_to_stage(stage, load_twin.load(spec["twin"]))
    else:
        usd = spec["usd"]
        usd = get_assets_root_path() + usd[len("stock:"):] if usd.startswith("stock:") else os.path.abspath(usd)
        stage_utils.add_reference_to_stage(usd, "/World/Scene")
    if spec.get("dome_light", True):
        UsdLux.DomeLight.Define(stage, "/World/DomeLight").CreateIntensityAttr(spec.get("light", 1000.0))


def _markers(stage, stations):
    """Flat discs at the stations, visual only, so the video judge can see where the jobs are."""
    for k, (name, (x, y, _)) in enumerate(stations.items()):
        c = UsdGeom.Cylinder.Define(stage, f"/World/stations/s{k}")
        c.CreateRadiusAttr(0.25), c.CreateHeightAttr(0.01), c.CreateAxisAttr("Z")
        c.CreateDisplayColorAttr([(0.95, 0.75, 0.1) if k == 0 else (0.2, 0.6, 0.95)])
        UsdGeom.Xformable(c).AddTranslateOp().Set(Gf.Vec3d(x, y, 0.01))


def _camera(stage, eye, target, path="/World/fleet_cam", up=(0, 0, 1)):
    cam = UsdGeom.Camera.Define(stage, path)
    cam.CreateFocalLengthAttr(18.0)
    view = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(*up))
    UsdGeom.Xformable(cam).AddTransformOp().Set(view.GetInverse())
    return path


def _overhead(scen, robots):
    """Eye straight above the work area (stations and starts), high enough to see all of it: the judge's second view,
    where one robot cannot hide behind another (lead ruling 2026-12-08 on card 12's occlusion)."""
    pts = [s[:2] for s in scen["stations"].values()] + [(r["x"], r["y"]) for r in robots]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    # 18 mm lens on the default 20.955 mm aperture at 16:9: tan of half the view is 0.582 across, 0.327 up and down;
    # the image's up is +y. 2 m margin so a robot walking past an outer station stays in frame
    sx, sy = max(xs) - min(xs) + 4.0, max(ys) - min(ys) + 4.0
    return (cx, cy, max(6.0, sx / (2 * 0.582), sy / (2 * 0.327))), (cx, cy, 0.0)


def _no_sleep(stage, robots):
    """Sleep threshold 0 on every robot's articulation root. A Go2 that stood still for a 1 s dwell fell asleep in
    PhysX and ignored every later joint target (card 20261208-08: frozen from about 29 s in all seeds); an H1 never
    stands still, so it never slept. Returns how many roots were set."""
    from pxr import PhysxSchema, Usd, UsdPhysics
    n = 0
    for r in robots:
        for prim in Usd.PrimRange(stage.GetPrimAtPath(f"/World/{r['body']}")):
            if prim.HasAPI(UsdPhysics.ArticulationRootAPI):
                api = PhysxSchema.PhysxArticulationAPI.Apply(prim)
                api.CreateSleepThresholdAttr().Set(0.0)
                api.CreateStabilizationThresholdAttr().Set(0.0)
                n += 1
    return n


def _yaw(q):
    w, x, y, z = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def run_isaac(scen, robots, fleet, seed):
    stage = stage_utils.get_current_stage(backend="usd")
    _scene(stage, scen["scene"])
    _markers(stage, scen["stations"])
    stage_utils.define_prim("/World/PhysicsScene", "PhysicsScene")
    SimulationManager.set_physics_sim_device("cuda")
    SimulationManager.set_physics_dt(PHYS_DT)
    try:
        from isaacsim.core.rendering_manager import RenderingManager
        RenderingManager.set_dt(RENDER_DT)
    except Exception as e:  # noqa: BLE001
        print("[isaac_backend] RenderingManager.set_dt unavailable:", e)
    bots = []
    for i, r in enumerate(robots):
        z = scen.get("spawn_z", {}).get(r["kind"], SPAWN_Z[r["kind"]]) + scen["scene"].get("floor_z", 0.0)
        bots.append(Bot(r["kind"], f"/World/{r['body']}", [r["x"], r["y"], z],
                        [math.cos(r["yaw"] / 2), 0.0, 0.0, math.sin(r["yaw"] / 2)]))
    cam = scen["camera"]
    rp = rep.create.render_product(_camera(stage, cam["eye"], cam["target"]), (W, H))
    rgb = rep.AnnotatorRegistry.get_annotator("rgb")
    rgb.attach([rp])
    eye, target = _overhead(scen, robots)
    rp_top = rep.create.render_product(_camera(stage, eye, target, "/World/fleet_cam_top", up=(0, 1, 0)), (W, H))
    rgb_top = rep.AnnotatorRegistry.get_annotator("rgb")
    rgb_top.attach([rp_top])
    cmds = [np.zeros(3, np.float32) for _ in bots]
    state = {"tick": 0, "ready": False, "failed": None}
    rows = []

    def on_step(dt, ctx):
        if state["failed"]:
            return
        try:
            if not state["ready"]:
                for b, c in zip(bots, cmds):
                    b.start(c)
                state["ready"] = True
                return
            if state["tick"] % CTRL_EVERY == 0:
                t = state["tick"] * PHYS_DT
                ps = [b.pose() for b in bots]
                c = fleet.update([(float(p[0]), float(p[1]), _yaw(q[:4])) for p, q in ps], t)
                for r, (p, q) in zip(robots, ps):
                    rows.append((t, r["body"], float(p[0]), float(p[1]), float(p[2]), *map(float, q[:4])))
                for k in range(len(bots)):
                    cmds[k][:] = c[k]
            for b, c in zip(bots, cmds):
                b.step(dt, c)
            state["tick"] += 1
        except Exception as e:  # noqa: BLE001 - a physics callback must not raise
            state["failed"] = repr(e)

    cb = SimulationManager.register_callback(on_step, IsaacEvents.POST_PHYSICS_STEP)
    for _ in range(20):  # let references (scene, robots) load before playing
        app.update()
    print(f"[isaac_backend] sleep off on {_no_sleep(stage, robots)} articulation roots for {len(robots)} robots", flush=True)
    omni.timeline.get_timeline_interface().play()
    frames, frames_top, frame_t, limit = [], [], [], scen["time_limit_s"]
    while app.is_running():
        app.update()
        t = state["tick"] * PHYS_DT
        img = rgb.get_data()
        if state["ready"] and img is not None and getattr(img, "size", 0):
            frames.append(Image.fromarray(np.asarray(img)[:, :, :3]))
            frame_t.append(round(t, 3))
            top = rgb_top.get_data()
            if top is not None and getattr(top, "size", 0):
                frames_top.append(Image.fromarray(np.asarray(top)[:, :, :3]))
        if state["failed"]:
            print("[isaac_backend] policy step failed:", state["failed"], flush=True)
            break
        if t > 3.0 and not frames:  # RTX never started (e.g. no Vulkan 1.1 on the node): no video, no trial
            raise RuntimeError(f"[isaac_backend] no camera frame by t {t:.1f} s; the renderer did not start")
        if t >= limit or (fleet.finished() and t > 2.5):
            break
        if len(frames) % 125 == 1:
            print(f"[isaac_backend] seed {seed} t {t:.1f} s, frames {len(frames)}, tasks given {len(fleet.events)}", flush=True)
    print(f"[isaac_backend] seed {seed} stopped at t {t:.1f} s, finished {fleet.finished()}, frames {len(frames)}, "
          f"last frame type {type(img).__name__} {getattr(img, 'shape', None)}", flush=True)
    omni.timeline.get_timeline_interface().stop()
    SimulationManager.deregister_callback(cb)
    want = t / RENDER_DT
    assert rows and len(frames) >= 0.8 * want and len(frames_top) >= 0.8 * want, \
        f"trajectory {len(rows)} rows, frames {len(frames)} and overhead {len(frames_top)} of about {want:.0f}: {state['failed']}"
    return rows, frames, frames_top, frame_t


def close():
    app.close()
