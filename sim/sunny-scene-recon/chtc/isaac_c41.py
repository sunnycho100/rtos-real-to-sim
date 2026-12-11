"""Card 41: minilab's Smart Factory replay (case WF_111_0, c41_states.json from c41_dump.js) driven inside the
delivery_area splat in Isaac Sim, on the reconstructed floor.

  python isaac_c41.py TWIN_DIR SPLAT.usdz COLLIDER.ply STATES.json OUT     Isaac Sim python: render and checks
  python3 isaac_c41.py --preview STATES.json COLLIDER_TWIN.npy OUT.png    no Isaac: wireframe framing preview
  python3 isaac_c41.py                                                    no Isaac: selftest of the timing analysis

Frames. Layout (the replay's): x right in the top-down video frame, z down in it, y up, metres. Factory frame F:
X = x, Y = -z, Z = y. Twin frame (the stage's world): twin.json's, floor at z 0. T_twin_from_F puts the factory
centre at PLACE on the clean floor strip (twins/delivery_area/README.md), turned by YAW_DEG, at the collider floor
height under the footprint. Sim time is log time: one app update is 1/60 s of the log (fixed time stepping), every
kinematic part is set from the 60 Hz rows before each update, and the workpiece turns dynamic at the logged release.
"""
import json
import math
import os
import sys

import numpy as np

PLACE = (0.8, -3.03)  # twin metres, on the README's clean strip centre line
YAW_DEG = 206.8       # the camera looks along twin +y, into the delivery area
W, H, FX = 1280, 720, 900.0
CAM_DIST, CAM_UP = 1.2, 0.6         # main camera: horizontal distance and height from the factory centre
WIDE_DIST, WIDE_UP = 2.8, 1.6       # wide still
CAM_DIR_LAYOUT = (0.45, -0.89)      # camera side of the factory in layout (x, z): front right
SPARE_LAYOUT = (0.62, 0.42)         # a spare workpiece on the reconstructed floor, right of the belt
FPS = 30                            # video; every other 60 Hz update
THR_PX = 1.5                        # a tracked marker moves when it is this far from its rest position
COLORS = {"carriage": (0.0, 0.0, 1.0), "rod": (0.0, 1.0, 0.0), "workpiece": (1.0, 0.0, 0.0)}  # pure primaries: the sRGB curve lifts any other channel (card 41 critic)
RUN = 3                             # a marker moves or rests only over this many consecutive samples (rejects one-frame jitter)


def LF(x, h, z):
    return np.array([x, -z, h], float)


def factory_centre(s):
    S = s["stations"]
    return LF((min(v["x0"] for v in S.values()) + max(v["x1"] for v in S.values())) / 2, 0.0,
              (min(v["z0"] for v in S.values()) + max(v["z1"] for v in S.values())) / 2)


def T_twin_from_F(s, z_base):
    c, a = factory_centre(s), math.radians(YAW_DEG)
    R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = np.array([PLACE[0], PLACE[1], z_base]) - R @ c
    return T


def static_parts(s):
    """name -> (kind, centre_F, size_F (box) or (r, h) (cylinder), yaw_rad, rgb, collider)"""
    P = {}
    S = s["stations"]
    grey, steel = (0.3, 0.3, 0.33), (0.6, 0.62, 0.65)

    def frame(name, st, h, rgb, b=0.008):  # the 12 edges of a station's box
        x0, x1, z0, z1 = st["x0"], st["x1"], st["z0"], st["z1"]
        for i, (xx, zz) in enumerate(((x0, z0), (x1, z0), (x0, z1), (x1, z1))):
            P[f"{name}_post{i}"] = ("box", LF(xx, h / 2, zz), (b, b, h), 0.0, rgb, False)
        for i, hh in enumerate((b / 2, h - b / 2)):
            P[f"{name}_xa{i}"] = ("box", LF((x0 + x1) / 2, hh, z0), (x1 - x0, b, b), 0.0, rgb, False)
            P[f"{name}_xb{i}"] = ("box", LF((x0 + x1) / 2, hh, z1), (x1 - x0, b, b), 0.0, rgb, False)
            P[f"{name}_za{i}"] = ("box", LF(x0, hh, (z0 + z1) / 2), (b, z1 - z0, b), 0.0, rgb, False)
            P[f"{name}_zb{i}"] = ("box", LF(x1, hh, (z0 + z1) / 2), (b, z1 - z0, b), 0.0, rgb, False)
    frame("hbw", S["hbw"], S["hbw"]["h"], grey)
    frame("ov", S["ov"], S["ov"]["h"], (0.45, 0.36, 0.32))
    v = S["vgr"]
    P["vgr_plate"] = ("box", LF((v["x0"] + v["x1"]) / 2, v["h"] / 2, (v["z0"] + v["z1"]) / 2),
                      (v["x1"] - v["x0"], v["z1"] - v["z0"], v["h"]), 0.0, (0.75, 0.75, 0.72), True)
    sl, d = s["slot1"], s["hbw_dir"]
    for c in range(3):
        for r in range(3):
            P[f"shelf{c}{r}"] = ("box", LF(sl["x"] + d * 0.1 * c, sl["h"] - 0.08 * r - 0.002, s["rack_z"]), (0.07, 0.07, 0.004), 0.0, steel, False)
    h = S["hbw"]
    P["rail"] = ("box", LF((h["x0"] + h["x1"]) / 2, 0.005, s["rail_z"]), (h["x1"] - h["x0"], 0.01, 0.01), 0.0, grey, False)
    bl = abs(s["pick"]["z"] - s["rack_z"])
    P["belt"] = ("box", LF((s["belt_x"] + s["pick"]["x"]) / 2, s["belt_h"] - 0.004, (s["rack_z"] + s["pick"]["z"]) / 2),
                 (0.055, bl, 0.008), 0.0, (0.08, 0.08, 0.08), False)
    P["tray"] = ("box", LF(s["drop"]["x"] + 0.02, s["oven_tray_h"] - 0.025, s["drop"]["z"]), (0.06, 0.03, 0.05), 0.0, (0.7, 0.7, 0.7), True)
    return P


def moving_parts(s, row):
    """The same tuple as static_parts for the parts the log moves, at one row."""
    P = {}
    c, g, b, w = row["crane"], row["tip"], row["bucket"], row["wp"]
    d, rail = s["hbw_dir"], s["rail_z"]
    P["mast"] = ("box", LF(c["x"] - d * 0.045, 0.16, rail + 0.02), (0.02, 0.02, 0.32), 0.0, (0.2, 0.25, 0.35), False)
    P["carriage"] = ("box", LF(c["x"], c["h"] - 0.01, rail), (0.06, 0.03, 0.015), 0.0, COLORS["carriage"], False)
    fl = max(0.002, abs(c["forkZ"] - rail))  # the page draws max(0.002, rail - forkZ), always 2 mm since rack_z > rail_z
    P["fork"] = ("box", LF(c["x"], c["h"] - 0.003, (rail + c["forkZ"]) / 2), (0.03, fl, 0.006), 0.0, (0.25, 0.25, 0.25), False)
    bw, bh, bf, t = s["bucket"]["w"], s["bucket"]["h"], s["bucket"]["floor"], 0.003
    white = (0.85, 0.85, 0.85)
    P["bucket_floor"] = ("box", LF(b["x"], b["h"] + bf / 2, b["z"]), (bw, bw, bf), 0.0, white, False)
    for i, (dx, dz, sx, sz) in enumerate(((bw / 2 - t / 2, 0, t, bw), (-bw / 2 + t / 2, 0, t, bw), (0, bw / 2 - t / 2, bw, t), (0, -bw / 2 + t / 2, bw, t))):
        P[f"bucket_wall{i}"] = ("box", LF(b["x"] + dx, b["h"] + bh / 2, b["z"] + dz), (sx, sz, bh), 0.0, white, False)
    top = g["h"] + 0.03
    px, pz = s["fit"]["px"], s["fit"]["pz"]
    P["column"] = ("box", LF(px, top / 2, pz), (0.04, 0.04, top), 0.0, (0.75, 0.75, 0.72), False)
    P["boom"] = ("box", LF(px + g["r"] / 2 * math.cos(g["th"]), top, pz + g["r"] / 2 * math.sin(g["th"])),
                 (g["r"], 0.02, 0.015), -g["th"], (0.75, 0.75, 0.72), False)
    P["rod"] = ("box", LF(g["x"], g["h"] + 0.02, g["z"]), (0.012, 0.012, 0.04), 0.0, COLORS["rod"], False)
    P["cup"] = ("cyl", LF(g["x"], g["h"] + 0.003, g["z"]), (0.008, 0.006), 0.0, (0.1, 0.1, 0.1), False)
    P["workpiece"] = ("cyl", LF(w["x"], w["h"] + s["wp"]["h"] / 2, w["z"]), (s["wp"]["r"], s["wp"]["h"]), 0.0, COLORS["workpiece"], True)
    return P


def markers(s, row):
    """F positions of the three tracked markers at a row (the centres of the parts painted in COLORS)."""
    P = moving_parts(s, row)
    return {k: P[k][1] for k in COLORS}


def spare_part(s):
    """A white workpiece on the reconstructed floor; centre height set at run time from the collider."""
    return ("cyl", LF(SPARE_LAYOUT[0], s["wp"]["h"] / 2, SPARE_LAYOUT[1]), (s["wp"]["r"], s["wp"]["h"]), 0.0, (0.92, 0.92, 0.9), True)


def corners(part):
    kind, cen, size, yaw = part[:4]
    if kind == "cyl":
        size = (2 * size[0], 2 * size[0], size[1])
    c = np.array([[sx, sy, sz] for sx in (-.5, .5) for sy in (-.5, .5) for sz in (-.5, .5)]) * size
    R = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
    return c @ R.T + cen


def floor_z(w):
    """Median collider height (twin frame) over a 0.9 m square around PLACE, and its p5 and p95."""
    z = w[(np.abs(w[:, 0] - PLACE[0]) < 0.45) & (np.abs(w[:, 1] - PLACE[1]) < 0.45) & (np.abs(w[:, 2]) < 0.3), 2]
    return float(np.median(z)), float(np.percentile(z, 5)), float(np.percentile(z, 95))


def surface_z(w, xy, r=0.05):
    """Collider surface height at xy: a plane fitted to the collider vertices within r (TSDF 2 cm vertices)."""
    m = (np.hypot(w[:, 0] - xy[0], w[:, 1] - xy[1]) < r) & (np.abs(w[:, 2]) < 0.3)
    A = np.c_[w[m, 0] - xy[0], w[m, 1] - xy[1], np.ones(m.sum())]
    return float(np.linalg.lstsq(A, w[m, 2], rcond=None)[0][2]), int(m.sum())


def look(eye, target):
    """OpenCV camera pose (x right, y down, z forward) at eye, looking at target, +z up."""
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    z = (target - eye) / np.linalg.norm(target - eye)
    x = np.cross(z, [0, 0, 1])
    x /= np.linalg.norm(x)
    T = np.eye(4)
    T[:3, :3] = np.c_[x, np.cross(z, x), z]
    T[:3, 3] = eye
    return T


def cameras(s, T):
    """Main and wide camera poses (OpenCV, twin frame)."""
    c = factory_centre(s)
    dF = np.array([CAM_DIR_LAYOUT[0], -CAM_DIR_LAYOUT[1], 0.0])
    dF /= np.linalg.norm(dF)
    tgt = (T @ np.r_[c + [0, 0, 0.15], 1])[:3]
    out = {}
    for name, dist, up in (("main", CAM_DIST, CAM_UP), ("wide", WIDE_DIST, WIDE_UP), ("wide_near", 2.0, 1.2)):
        eye = (T @ np.r_[c + dF * dist + [0, 0, up], 1])[:3]
        out[name] = look(eye, tgt)
    eye = (T @ np.r_[c + dF * 0.6 + [0, 0, 1.7], 1])[:3]  # high over the factory, looking 1.2 m past it into the scene
    out["wide_high"] = look(eye, (T @ np.r_[c - dF * 1.2, 1])[:3])
    return out


def project(T_cv, pts):
    """Pixel (u, v) and depth of twin-frame points for the W x H camera with focal FX, principal point at the centre."""
    p = (np.asarray(pts, float) - T_cv[:3, 3]) @ T_cv[:3, :3]
    return np.c_[FX * p[:, 0] / p[:, 2] + W / 2, FX * p[:, 1] / p[:, 2] + H / 2], p[:, 2]


def window(t, p, lo, hi, thr=THR_PX, run=RUN):
    """Motion window of a pixel track p (n x 2, NaN where unseen) between log times lo and hi: start at the first of
    `run` consecutive samples farther than thr from the rest position at lo (median over the first 0.5 s), end at the
    last of `run` consecutive samples farther than thr from the rest position at hi (median over the last 0.5 s).
    Either end is None if its rest position is unseen or the marker never leaves it."""
    m = (t >= lo) & (t <= hi)
    t, p = t[m], p[m]
    out = []
    for ref, first in ((t <= lo + 0.5, True), (t >= hi - 0.5, False)):
        seen = ref & np.isfinite(p[:, 0])
        if not seen.any():
            out.append(None)
            continue
        far = np.linalg.norm(p - np.median(p[seen], axis=0), axis=1) > thr  # NaN compares False
        ok = np.convolve(far, np.ones(run), "valid") == run  # ok[i]: samples i .. i + run - 1 all far
        idx = np.where(ok)[0]
        out.append(None if not len(idx) else float(t[idx[0]] if first else t[idx[-1] + run - 1]))
    return tuple(out)


STATES = (("unload", ("carriage", "workpiece"), -1.0, 50.0), ("transport", ("rod",), 50.0, None))


def state_windows(t, tracks, t_max):
    """Per state: the earliest start and the latest end over its markers' windows (None where no marker gives one)."""
    out = {}
    for name, keys, lo, hi in STATES:
        ws = [window(t, tracks[k], lo, hi if hi else t_max) for k in keys]
        st, en = [w[0] for w in ws if w[0] is not None], [w[1] for w in ws if w[1] is not None]
        out[name] = (min(st) if st else None, max(en) if en else None)
    return out


def centroids(img, rois):
    """Mask centroid per tracked colour inside its ROI (u0, v0, u1, v1); NaN if fewer than 4 pixels."""
    f = img.astype(np.float32)
    ch = {"carriage": 2, "rod": 1, "workpiece": 0}
    out = {}
    for k, (u0, v0, u1, v1) in rois.items():
        roi = f[v0:v1, u0:u1]
        other = np.delete(roi, ch[k], axis=2).max(2)
        m = (roi[..., ch[k]] - other > 40) & (roi[..., ch[k]] > 60)  # channel dominance, not a share of the sum
        vv, uu = np.nonzero(m)
        out[k] = (u0 + uu.mean(), v0 + vv.mean()) if len(uu) >= 4 else (np.nan, np.nan)
    return out


def selftest():
    """Synthetic frames: three coloured squares move at about the render's pixel speeds (18 px/s) on a known schedule.
    Their windows from the frames match the windows of the exact tracks within 0.1 s; frames lagged 0.2 s do not."""
    t = np.arange(-1.0, 90.0 + 1e-9, 1 / FPS)
    sched = {"carriage": (0.0, 46.4), "workpiece": (16.0, 47.25), "rod": (52.87, 84.2)}
    exact, seen, lagged = {}, {}, {}
    hi, lo_ = 210, 120  # a lit primary after the sRGB curve: the other channels are far from 0
    for k, (a, b) in sched.items():
        pos = lambda tt: np.c_[20 + 18 * np.clip(tt - a, 0, b - a) * 0.8, 20 + 18 * np.clip(tt - a, 0, b - a) * 0.6]
        exact[k] = pos(t)
        for out, tt in ((seen, t), (lagged, t - 0.2)):
            tr = []
            for x, y in pos(tt):
                img = np.full((600, 760, 3), 90, np.uint8)
                img[int(y):int(y) + 8, int(x):int(x) + 8] = [hi if k == "workpiece" else lo_, hi if k == "rod" else lo_, hi if k == "carriage" else lo_]
                tr.append(centroids(img, {k: (0, 0, 760, 600)})[k])
            out[k] = np.array(tr) - 3.5  # square centre from its corner
        for x in (seen, lagged):
            x[k][int(80.0 * FPS)] += 6.0  # one jittered frame in an idle tail
        if k == "workpiece":
            for x in (exact, seen, lagged):
                x[k][t < 1.0] = np.nan  # unseen at the start (inside the rack): its start drops out, its end counts
    we, ws, wl = (state_windows(t, x, 90.0) for x in (exact, seen, lagged))
    for n in we:
        assert max(abs(ws[n][0] - we[n][0]), abs(ws[n][1] - we[n][1])) < 0.1, (n, we[n], ws[n])
        assert max(abs(wl[n][0] - we[n][0]), abs(wl[n][1] - we[n][1])) > 0.1, (n, we[n], wl[n])
    assert np.isnan(centroids(np.full((48, 64, 3), 90, np.uint8), {"rod": (0, 0, 64, 48)})["rod"][0])  # NaN when unseen
    assert np.isnan(centroids(np.full((48, 64, 3), [230, 200, 190], np.uint8), {"workpiece": (0, 0, 64, 48)})["workpiece"][0])  # a warm grey is not red
    print("selftest ok", {n: (tuple(round(x, 3) for x in we[n]), tuple(round(x, 3) for x in ws[n])) for n in we})


def preview(states_json, coll_npy, out_png):
    """Wireframe of every part at a few rows over the collider points, through both cameras (framing check)."""
    from PIL import Image, ImageDraw
    s = json.load(open(states_json))
    w = np.load(coll_npy)
    T = T_twin_from_F(s, floor_z(w)[0])
    cams = cameras(s, T)
    tiles = []
    for name, Tc in cams.items():
        img = Image.new("RGB", (W, H), (40, 40, 40))
        dr = ImageDraw.Draw(img)
        sub = w[np.random.default_rng(0).choice(len(w), 400000, replace=False)]
        uv, z = project(Tc, sub)
        ok = (z > 0.05) & (uv[:, 0] >= 0) & (uv[:, 0] < W) & (uv[:, 1] >= 0) & (uv[:, 1] < H)
        for (u, v), zz in zip(uv[ok], z[ok]):
            g = int(max(30, 200 - zz * 12))
            dr.point((u, v), (g, g, g))
        for i in (0, 1500, 3700, 4600):
            row = s["rows"][i]
            parts = {**static_parts(s), **moving_parts(s, row), "spare": spare_part(s)}
            for k, part in parts.items():
                pts = (np.c_[corners(part), np.ones(8)] @ T.T)[:, :3]
                uv, _ = project(Tc, pts)
                col = tuple(int(255 * x) for x in part[4])
                for a in range(8):
                    for b in range(a + 1, 8):
                        if bin(a ^ b).count("1") == 1:
                            dr.line([tuple(uv[a]), tuple(uv[b])], fill=col)
        dr.text((10, 10), name, fill=(255, 255, 0))
        tiles.append(img)
    out = Image.new("RGB", (W, 2 * H))
    out.paste(tiles[0], (0, 0))
    out.paste(tiles[1], (0, H))
    out.save(out_png)
    print("preview", out_png, "camera eyes", {k: np.round(v[:3, 3], 3).tolist() for k, v in cams.items()})


GATES = {"timing_s": 0.1, "rest_mm": 3.0, "sink_mm": 3.0, "slide_mm": 5.0, "tilt_deg": 10.0, "dt_s": 1e-6,
         "inside_changed_min": 0.10, "outside_changed_max": 0.01}


def run(twin_dir, splat, collider, states_json, out):
    s = json.load(open(states_json))
    rows, DT = s["rows"], 1.0 / s["hz"]
    t_rows = np.array([r["t"] for r in rows])
    os.makedirs(out, exist_ok=True)
    from isaacsim import SimulationApp
    app = SimulationApp({"headless": True, "width": W, "height": H})
    import carb
    import omni.kit.app
    omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate("omni.replicator.core", True)
    import omni.physx
    import omni.replicator.core as rep
    import omni.timeline
    import omni.usd
    from PIL import Image, ImageDraw
    from pxr import Gf, PhysxSchema, Usd, UsdGeom, UsdLux, UsdPhysics
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import load_twin

    st = carb.settings.get_settings()
    omni.usd.get_context().new_stage()
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.Xform.Define(stage, "/World")
    twin = load_twin.load(twin_dir, appearance=splat, collider=collider)
    load_twin.add_to_stage(stage, twin)  # world = twin frame: the splat and the collider under twin.json's transform
    v, _ = load_twin.read_ply(twin["collider"]["_path"])
    wv = v @ twin["_T"][:3, :3].T + twin["_T"][:3, 3]
    z_base, z_p5, z_p95 = floor_z(wv)
    T = T_twin_from_F(s, z_base)
    UsdLux.DomeLight.Define(stage, "/World/dome").CreateIntensityAttr(1000.0)
    sun = UsdLux.DistantLight.Define(stage, "/World/sun")
    sun.CreateIntensityAttr(3000.0)
    UsdGeom.Xformable(sun).AddRotateXYZOp().Set(Gf.Vec3f(40.0, 0.0, 30.0))
    ps = UsdPhysics.Scene.Define(stage, "/World/physicsScene")
    ps.CreateGravityDirectionAttr(Gf.Vec3f(0, 0, -1))
    ps.CreateGravityMagnitudeAttr(9.81)
    PhysxSchema.PhysxSceneAPI.Apply(ps.GetPrim()).CreateTimeStepsPerSecondAttr(120)

    fac = UsdGeom.Xform.Define(stage, "/World/factory")
    fac.AddTransformOp().Set(Gf.Matrix4d(*T.T.flatten().tolist()))
    ops = {}

    def make(path, part, rigid=False, kinematic=False):
        kind, cen, size, yaw, rgb, coll = part
        if kind == "box":
            g = UsdGeom.Cube.Define(stage, path)
            g.CreateSizeAttr(1.0)
        else:
            g = UsdGeom.Cylinder.Define(stage, path)
            g.CreateRadiusAttr(size[0])
            g.CreateHeightAttr(size[1])
            g.CreateAxisAttr("Z")
        g.CreateDisplayColorAttr([Gf.Vec3f(*rgb)])
        xf = UsdGeom.Xformable(g)
        o = (xf.AddTranslateOp(), xf.AddRotateZOp(), xf.AddScaleOp()) if kind == "box" else (xf.AddTranslateOp(), xf.AddOrientOp(), None)
        ops[path] = o
        place(path, part)
        if coll:
            UsdPhysics.CollisionAPI.Apply(g.GetPrim())
        if rigid:
            rb = UsdPhysics.RigidBodyAPI.Apply(g.GetPrim())
            rb.CreateKinematicEnabledAttr(kinematic)
            UsdPhysics.MassAPI.Apply(g.GetPrim()).CreateMassAttr(0.01)
        return g.GetPrim()

    def place(path, part):
        kind, cen, size, yaw = part[:4]
        t, r, sc = ops[path]
        if path in WORLD:  # a rigid body: its pose in the twin frame (T only turns about z; the cylinder is symmetric about z)
            cen = (T @ np.r_[cen, 1])[:3]
        t.Set(Gf.Vec3d(*map(float, cen)))
        if kind == "box":
            r.Set(float(math.degrees(yaw)))
        else:  # cylinders (the rigid bodies) stand upright: a full orientation, so a tilt reads back
            r.Set(Gf.Quatf(1.0, 0.0, 0.0, 0.0))
        if sc is not None:
            sc.Set(Gf.Vec3f(*map(float, size)))

    # rigid bodies sit directly under /World: under the transformed /World/factory, PhysX applied that transform twice
    # when the workpiece turned dynamic (card 41 attempt 3: it jumped 3 m to T applied to its twin pose)
    wp_path, sp_path = "/World/workpiece", "/World/spare"
    WORLD = {wp_path, sp_path}
    for k, part in static_parts(s).items():
        make(f"/World/factory/{k}", part)
    for k, part in moving_parts(s, rows[0]).items():
        make(wp_path if k == "workpiece" else f"/World/factory/{k}", part, rigid=(k == "workpiece"), kinematic=True)
    sp = list(spare_part(s))
    sp_xy = (T @ np.r_[sp[1], 1])[:2]
    sp_surf, sp_n = surface_z(wv, sp_xy)
    sp[1] = sp[1] + [0, 0, sp_surf - z_base + 0.03]  # 3 cm above the collider surface; it falls when the timeline plays
    sp_z0 = sp_surf + 0.03
    make(sp_path, tuple(sp), rigid=True)

    cams = cameras(s, T)
    cam = UsdGeom.Camera.Define(stage, "/World/cam")
    ap_mm = 20.955
    cam.CreateHorizontalApertureAttr(ap_mm)
    cam.CreateVerticalApertureAttr(ap_mm * H / W)
    cam.CreateFocalLengthAttr(FX * ap_mm / W)
    cam.CreateClippingRangeAttr(Gf.Vec2f(0.01, 200.0))
    cam_op = UsdGeom.Xformable(cam).AddTransformOp()

    def set_cam(T_cv):
        M = np.array(T_cv, float)
        M[:3, :3] = M[:3, :3] @ np.diag([1, -1, -1])
        cam_op.Set(Gf.Matrix4d(*M.T.flatten().tolist()))
    set_cam(cams["main"])
    probe = UsdGeom.Cube.Define(stage, "/World/probe")  # lag probe: a white card 0.3 m in front of the main camera
    probe.CreateSizeAttr(1.0)
    probe.CreateDisplayColorAttr([Gf.Vec3f(1, 1, 1)])
    Tp = cams["main"].copy()
    Tp[:3, 3] = Tp[:3, 3] + Tp[:3, 2] * 0.3
    pxf = UsdGeom.Xformable(probe)
    pxf.AddTransformOp().Set(Gf.Matrix4d(*(Tp @ np.diag([0.08, 0.08, 0.005, 1])).T.flatten().tolist()))
    UsdGeom.Imageable(probe).MakeInvisible()

    st.set("/rtx/post/tonemap/op", 1)                 # card 28: Linear tone map, sRGB on (display-referred splat colours)
    st.set("/rtx/post/tonemap/enableSrgbToGamma", True)
    st.set("/rtx/post/aa/op", 4)                       # card 31: DLAA; 1280 px is even
    st.set("/app/player/useFixedTimeStepping", True)
    rp = rep.create.render_product("/World/cam", (W, H))
    ann = rep.AnnotatorRegistry.get_annotator("rgb")
    ann.attach(rp)

    def grab():
        d = np.asarray(ann.get_data())
        return d[..., :3].copy() if d.ndim == 3 and d.size else None

    # play before the first frame: the rgb annotator gives no data while the timeline is stopped (card 41 attempts 1 and 2,
    # 0 frames in 15 min; manip's isaac_t1.py plays first). The spare falls during the warm-up and settles before the replay.
    tl = omni.timeline.get_timeline_interface()
    stage.SetTimeCodesPerSecond(s["hz"])  # a new stage loops at end time code 100, 24 per second (card 41 critic)
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(1e6)
    tl.set_time_codes_per_second(s["hz"])
    tl.set_start_time(0.0)
    tl.set_end_time(1e4)
    tl.set_looping(False)
    tl.set_current_time(0.0)
    tl.play()
    import time
    t_warm = time.time()
    warm = 0
    while time.time() - t_warm < 900:  # card 41 attempt 1: 600 updates (100 s) ended just as the splat and collider finished loading
        app.update()
        warm += 1
        if grab() is not None:
            break
    if grab() is None:
        print("[isaac_c41] RTX camera never produced a frame", flush=True)
        app.close()
        sys.exit(7)
    for _ in range(30):
        app.update()
    info = {"isaac_settings": {k: st.get(k) for k in ("/rtx/post/tonemap/op", "/rtx/post/tonemap/enableSrgbToGamma", "/rtx/post/aa/op",
                                                      "/app/player/useFixedTimeStepping", "/rtx/rendermode")},
            "camera_ready_updates": warm, "camera_ready_s": round(time.time() - t_warm, 1), "z_base": z_base, "floor_p5": z_p5, "floor_p95": z_p95,
            "T_twin_from_F": T.tolist(), "cameras": {k: c.tolist() for k, c in cams.items()},
            "spare_surface_z": sp_surf, "spare_surface_n_vertices": sp_n, "appearance": {k: twin["appearance"][k] for k in ("file", "sha256")},
            "collider": {k: twin["collider"][k] for k in ("file", "sha256")}}

    # update lag: the first frame that shows a change made before update u comes after update u + lag
    centre = lambda img: float(img[H // 2 - 20:H // 2 + 20, W // 2 - 20:W // 2 + 20].mean())
    lags = []
    for trial in range(3):
        for show in (True, False):
            base = centre(grab())
            (UsdGeom.Imageable(probe).MakeVisible if show else UsdGeom.Imageable(probe).MakeInvisible)()
            for n in range(30):
                app.update()
                if abs(centre(grab()) - base) > 40:
                    break
            else:
                n = None  # never seen: a smoke failure, not a lag of 29
            lags.append(n)
            for _ in range(10):
                app.update()
    info["lag_trials"] = lags
    if None in lags:
        info["smoke"] = "lag probe never seen"
        json.dump(info, open(os.path.join(out, "c41_isaac.json"), "w"), indent=1, default=float)
        app.close()
        sys.exit(4)
    lag = max(lags)
    info["lag"], info["lag_spread"] = lag, lag - min(lags)

    def settle():
        for _ in range(lag + 8):
            app.update()
        return grab()
    # composite: the splat alone, then with the factory, the same camera and row 0
    hide = [UsdGeom.Imageable(stage.GetPrimAtPath(x)) for x in ("/World/factory", wp_path, sp_path)]
    for x in hide:
        x.MakeInvisible()
    alone = settle()
    for x in hide:
        x.MakeVisible()
    withf = settle()
    pts = np.concatenate([corners(p) for p in [*static_parts(s).values(), *moving_parts(s, rows[0]).values(), tuple(sp)]])
    uv, _ = project(cams["main"], (np.c_[pts, np.ones(len(pts))] @ T.T)[:, :3])
    u0, v0 = np.clip(uv.min(0), 0, [W, H]).astype(int)
    u1, v1 = np.clip(uv.max(0), 0, [W, H]).astype(int)
    changed = np.abs(withf.astype(int) - alone.astype(int)).max(2) > 25
    inside, near = np.zeros((H, W), bool), np.zeros((H, W), bool)
    inside[v0:v1, u0:u1] = True  # the factory's projected box
    near[max(0, v0 - 40):v1 + 40, max(0, u0 - 40):u1 + 40] = True  # plus 40 px for shading and antialiasing, left out of both
    info["composite"] = {"bbox": [int(u0), int(v0), int(u1), int(v1)], "inside_changed": float(changed[inside].mean()),
                         "outside_changed": float(changed[~near].mean()), "splat_mean": float(alone.mean()),
                         "splat_std": float(alone.std()), "splat_black": bool(alone.max() < 10)}
    Image.fromarray(alone).save(os.path.join(out, "splat_alone.png"))
    Image.fromarray(withf).save(os.path.join(out, "with_factory_t-1.png"))
    for name, Tc in cams.items():  # wide candidates (attempt 3's 2.8 m view sat behind the capture, in floaters)
        if name.startswith("wide"):
            set_cam(Tc)
            Image.fromarray(settle()).save(os.path.join(out, f"still_{name}.png"))
    set_cam(cams["main"])
    settle()

    # log-projected marker tracks and the colour ROIs around them
    mk = {k: np.array([(T @ np.r_[markers(s, r)[k], 1])[:3] for r in rows]) for k in COLORS}
    log_uv = {k: project(cams["main"], p)[0] for k, p in mk.items()}
    rois = {k: tuple(int(x) for x in np.r_[np.clip(p.min(0) - 40, 0, [W, H]), np.clip(p.max(0) + 40, 0, [W, H])]) for k, p in log_uv.items()}
    info["rois"] = rois

    import subprocess
    vid = os.path.join(out, "c41_replay.mp4")
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", vid], stdin=subprocess.PIPE)
    steps = []
    sub = omni.physx.get_physx_interface().subscribe_physics_step_events(steps.append)  # noqa: F841 kept alive
    phx = omni.physx.get_physx_interface()

    def body(path):  # world pose of a rigid body: PhysX first, USD if PhysX does not answer
        try:
            r = phx.get_rigidbody_transformation(path)
            if r and r.get("ret_val", True):
                p, q = r["position"], r["rotation"]  # q as x, y, z, w
                return [p[0], p[1], p[2]], [q[3], q[0], q[1], q[2]], "physx"
        except Exception:
            pass
        M = UsdGeom.Xformable(stage.GetPrimAtPath(path)).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
        p, q = M.ExtractTranslation(), M.ExtractRotationQuat()
        return [p[0], p[1], p[2]], [q.GetReal(), *q.GetImaginary()], "usd"

    app.update()  # the replay starts on the next update
    tau = [tl.get_current_time()]
    n_rows, rel_u = len(rows), None
    track = {k: np.full((n_rows, 2), np.nan) for k in COLORS}
    poses = []
    frames_written, video_t, black = 0, [], 0
    try:
        from PIL import ImageFont
        font = ImageFont.load_default(size=22)
    except Exception:  # Pillow before 10.1
        font = None
    for u in range(n_rows + lag + 2):
        if u < n_rows:
            r = rows[u]
            if rel_u is None and u > 0 and rows[u - 1]["t"] >= s["ev"]["release"]:
                rel_u = u  # dynamic from the update after its last kinematic pose (the release row), not in the same update
                stage.GetPrimAtPath(wp_path).GetAttribute("physics:kinematicEnabled").Set(False)
            for k, part in moving_parts(s, r).items():
                if k == "workpiece" and rel_u is not None:
                    continue
                place(wp_path if k == "workpiece" else f"/World/factory/{k}", part)
        n0 = len(steps)
        app.update()
        tau.append(tl.get_current_time())
        wpp, wpq, src = body(wp_path)
        spp, spq, src2 = body(sp_path)
        poses.append({"u": u, "tau": tau[-1], "physics_steps": len(steps) - n0, "wp": wpp, "wp_q": wpq, "spare": spp, "spare_q": spq, "src": [src, src2]})
        img = grab()
        k_scene = u - lag
        if img is None or not 0 <= k_scene < n_rows:
            continue
        for k, c in centroids(img, rois).items():
            track[k][k_scene] = c
        if k_scene % (s["hz"] // FPS) == 0:
            black += int(img.max() < 10)
            frame = Image.fromarray(img)
            ImageDraw.Draw(frame).text((16, 14), f"{s['case']}  log t = {rows[k_scene]['t']:6.2f} s   {rows[k_scene]['act']}", fill=(255, 255, 255), font=font)
            ff.stdin.write(np.asarray(frame).tobytes())
            frames_written += 1
            video_t.append(rows[k_scene]["t"])
        if abs(rows[k_scene]["t"] - 61.0) < DT / 2:
            Image.fromarray(img).save(os.path.join(out, "still_handover_t61.png"))
    ff.stdin.close()
    ff_rc = ff.wait()
    tl.stop()
    probe_out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                                "stream=nb_read_frames,r_frame_rate", "-of", "json", vid], capture_output=True, text=True).stdout
    try:
        pr = json.loads(probe_out)["streams"][0]
        num, den = map(int, pr["r_frame_rate"].split("/"))
        mp4 = {"ffmpeg_rc": ff_rc, "frames": int(pr["nb_read_frames"]), "fps": num / den}
    except Exception as e:  # no ffprobe or an unreadable file: the timebase check fails
        mp4 = {"ffmpeg_rc": ff_rc, "frames": None, "fps": None, "error": repr(e)}

    # timing: sim time per update, video timebase, motion windows from pixels against the projected log
    dtau = np.diff(tau)
    info["sim"] = {"updates": len(dtau), "dtau_min": float(dtau.min()), "dtau_max": float(dtau.max()), "dt_log": DT,
                   "physics_steps_per_update": sorted(set(p["physics_steps"] for p in poses)), "pose_sources": sorted({x for p in poses for x in p["src"]})}
    vt = np.array(video_t)
    acts = {}
    fps = mp4["fps"] or float("nan")  # the encoded file's own rate
    for name, a in zip(("unload", "transport"), s["acts"]):
        k0, k1 = int(np.argmax(vt >= a["start"])), int(np.where(vt <= a["complete"])[0][-1])
        acts[name] = {"log_s": a["complete"] - a["start"], "video_s": (k1 - k0) / fps, "first_frame": k0, "last_frame": k1}
    info["video"] = {"path": "c41_replay.mp4", "frames_written": frames_written, "mp4": mp4, "first_t": float(vt[0]), "last_t": float(vt[-1]),
                     "max_step_err_s": float(np.abs(np.diff(vt) - 1 / FPS).max()), "black_frames": black, "activities": acts}
    log_seen = {k: np.where(np.isfinite(track[k]), log_uv[k], np.nan) for k in COLORS}  # the same samples on both sides
    w_log = state_windows(t_rows, log_seen, t_rows[-1])
    w_ren = state_windows(t_rows, track, t_rows[-1])
    info["motion_windows"] = {n: {"log": w_log[n], "render": w_ren[n]} for n in w_log}
    info["track_seen"] = {k: float(np.isfinite(track[k][:, 0]).mean()) for k in COLORS}
    np.savez_compressed(os.path.join(out, "tracks.npz"), t=t_rows, **{f"log_{k}": log_uv[k] for k in COLORS}, **{f"render_{k}": track[k] for k in COLORS})

    # rest: the workpiece on the oven tray after the logged release, the spare on the reconstructed floor
    def tilt(q):
        w, x, y, z = q
        return math.degrees(math.acos(max(-1.0, min(1.0, 1 - 2 * (x * x + y * y)))))
    hh = s["wp"]["h"] / 2
    tray_top = z_base + s["oven_tray_h"]
    after = [p for p in poses if p["u"] >= rel_u]
    wz = np.array([p["wp"][2] - hh for p in after])
    wxy = np.array([p["wp"][:2] for p in after])
    spz = np.array([p["spare"][2] - hh for p in poses])
    sxy = np.array([p["spare"][:2] for p in poses])
    settle_n = int(0.5 / DT)
    sp_end, _ = surface_z(wv, sxy[-1])  # the floor where the spare ends up
    info["rest"] = {
        "workpiece": {"surface": "oven tray (authored)", "surface_z": tray_top, "release_u": rel_u, "final_err_mm": 1e3 * (wz[-1] - tray_top),
                      "min_err_mm": 1e3 * (wz.min() - tray_top), "slide_mm": 1e3 * float(np.linalg.norm(wxy - wxy[0], axis=1).max()),
                      "final_speed_mm_s": 1e3 * float(np.linalg.norm(np.diff(np.c_[wxy, wz][-2:], axis=0)) / DT),
                      "tilt_deg": max(tilt(p["wp_q"]) for p in after)},
        "spare": {"surface": "reconstructed floor collider (v0.3 TSDF floor, unfilled here)", "surface_z": sp_end, "surface_z_start": sp_surf,
                  "drop_m": 0.03, "fell_mm": 1e3 * (sp_z0 - spz[-1]), "final_err_mm": 1e3 * (spz[-1] - sp_end),
                  "min_err_after_settle_mm": 1e3 * (spz[settle_n:].min() - sp_end),
                  "slide_mm": 1e3 * float(np.linalg.norm(sxy[settle_n:] - sxy[settle_n], axis=1).max()),
                  "tilt_deg": max(tilt(p["spare_q"]) for p in poses[settle_n:])}}
    json.dump(poses, open(os.path.join(out, "poses.json"), "w"))

    g = GATES
    c, R, mw, a = info["composite"], info["rest"], info["motion_windows"], info["video"]["activities"]
    def wdiff(n):
        lo, re = mw[n]["log"], mw[n]["render"]
        return None if not lo or not re else {"start": re[0] - lo[0], "end": re[1] - lo[1], "duration": (re[1] - re[0]) - (lo[1] - lo[0])}
    info["window_diff_s"] = {n: wdiff(n) for n in mw}
    info["checks"] = checks = {
        "splat_renders_with_stations": (not c["splat_black"]) and c["inside_changed"] >= g["inside_changed_min"] and c["outside_changed"] <= g["outside_changed_max"],
        "sim_time_is_log_time": abs(info["sim"]["dtau_min"] - DT) <= g["dt_s"] and abs(info["sim"]["dtau_max"] - DT) <= g["dt_s"],
        "state_durations_in_video": mp4["frames"] == frames_written and mp4["fps"] == FPS
                                    and all(abs(x["video_s"] - x["log_s"]) <= g["timing_s"] for x in a.values()),
        "motion_windows_match_log": all(d is not None and max(map(abs, d.values())) <= g["timing_s"] for d in info["window_diff_s"].values()),
        "workpiece_rests_on_tray": abs(R["workpiece"]["final_err_mm"]) <= g["rest_mm"] and R["workpiece"]["min_err_mm"] >= -g["sink_mm"]
                                   and R["workpiece"]["slide_mm"] <= g["slide_mm"] and R["workpiece"]["tilt_deg"] <= g["tilt_deg"],
        "spare_rests_on_collider": R["spare"]["fell_mm"] > 20 and abs(R["spare"]["final_err_mm"]) <= g["rest_mm"]
                                   and R["spare"]["min_err_after_settle_mm"] >= -g["sink_mm"] and R["spare"]["slide_mm"] <= g["slide_mm"]
                                   and R["spare"]["tilt_deg"] <= g["tilt_deg"],
        "no_black_frames": info["video"]["black_frames"] == 0}
    info["checks"] = {k: bool(v) for k, v in checks.items()}  # numpy bools were written as 0.0 by default=float (attempt 3)
    info["gates"] = g
    # smoke (card decision rule): a black frame, a spare whose read-back never moves, or a broken video file stops the card
    info["smoke_ok"] = bool(black == 0 and abs(R["spare"]["fell_mm"]) > 1 and mp4["frames"] == frames_written and ff_rc == 0)
    json.dump(info, open(os.path.join(out, "c41_isaac.json"), "w"), indent=1, default=float)
    print("[isaac_c41]", json.dumps(info["checks"]), "smoke_ok", info["smoke_ok"], flush=True)
    app.close()
    sys.exit(0 if info["smoke_ok"] else 4)


if __name__ == "__main__" and len(sys.argv) == 1:
    selftest()
    sys.exit(0)
if __name__ == "__main__" and sys.argv[1] == "--preview":
    preview(*sys.argv[2:5])
    sys.exit(0)
if __name__ == "__main__":
    run(*sys.argv[1:6])
