"""Card 42: the Smart Factory cell at industrial size in the delivery_area splat, a Franka doing the two logged steps.

  python isaac_c42.py --selftest                                       laptop: schedule, projection and window checks
  python isaac_c42.py --preview COLL_TWIN.npy VIEWS.json REAL_DIR OUT    laptop: cell wireframe over the real photos
  python isaac_c42.py TWIN_DIR SPLAT COLLIDER VIEWS.json PLANS_DIR SEEDS OUT     Isaac Sim 6.0.1 (c42.sh on CHTC)
  python isaac_c42.py --score OUT REAL_DIR VIEWS.json                  laptop: background agreement with the photos

Cell frame (the stage's world, as manip's isaac_t1.py): the Franka base at the origin, +z up, the belt end on +x.
The twin is moved by inv(T_place), so its floor sits H_PED below the base. Station layout, seeds and plans are card 21's
(sim/manip/factory_scene.py, Neon plans from plans_neon.jsonl): the boxes' tops keep their heights above the base, and
each box now stands on the floor. The executor is isaac_factory.py's (copied below: that file builds a SimulationApp at
import), with each log step's commanded path stretched in time to the logged duration and step 2 starting at its
logged start. Cameras: two held-out capture views of card 31 (DSC_0699 close, DSC_0715 wide), at their own pose and
intrinsics, so the background is the splat where it was photographed.
"""
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "manip"))
sys.path.insert(0, os.path.join(HERE, "..", "colab"))
import factory_scene as fs  # noqa: E402
from isaac_heldout import usd_camera  # noqa: E402

SITE = (-4.25, 1.0)     # twin metres: flat (p5 to p95 within 1 cm over 2.6 m), clear to 2.4 m, seen by both views
YAW_DEG = -35.0         # cell +x (the belt) in the twin frame
H_PED = 0.75            # robot pedestal; work surfaces 0.83 to 0.95 m above the floor
VIEWS = {"close": "DSC_0699.JPG", "wide": "DSC_0715.JPG"}
DT, PRE_S, HOLD_S = 1 / 60, 1.0, 1.0
STEP_START = (0.0, 52.874)  # log times of the two steps' starts (minilab replay acts); durations from fs.LOG_STEPS
FPS = 30
SPEED, SPEED_Z = 0.25, 0.10                     # isaac_factory.py defaults, m/s
TCP = 0.1034
SETTLE_S, GRIP_S = 0.3, 0.6
Z_TOL, V_REST, OPEN_W, AWAY, BELT_S = 0.01, 0.02, 0.06, 0.05, 0.3
PARK = (0.3, 0.0, 0.55)
SPARE = (0.3, 0.3)      # cell xy of a spare workpiece dropped 3 cm onto the reconstructed floor, in sight of both views
GATES = {"timing_s": 0.1, "dt_s": 1e-6, "track_px": 3.0, "min_moving": 30, "rest_mm": 3.0, "sink_mm": 3.0, "slide_mm": 5.0, "tilt_deg": 10.0,
         "inside_changed_min": 0.10, "outside_changed_max": 0.01}


# ---- geometry -------------------------------------------------------------------------------------------------
def T_place(floor):
    """Cell frame to twin frame: the base over SITE, H_PED above the floor height there."""
    c, s = math.cos(math.radians(YAW_DEG)), math.sin(math.radians(YAW_DEG))
    return np.array([[c, -s, 0, SITE[0]], [s, c, 0, SITE[1]], [0, 0, 1, floor + H_PED], [0, 0, 0, 1.0]])


def floor_z(w, r=0.45):
    m = (np.abs(w[:, 0] - SITE[0]) < r) & (np.abs(w[:, 1] - SITE[1]) < r) & (np.abs(w[:, 2]) < 0.3)
    z = w[m, 2]
    return float(np.median(z)), float(np.percentile(z, 5)), float(np.percentile(z, 95))


def surface_z(w, xy, r=0.05, z_ref=-H_PED):
    """Collider surface height at xy (cell frame, floor near z_ref): a plane fitted to the collider vertices within r."""
    m = (np.hypot(w[:, 0] - xy[0], w[:, 1] - xy[1]) < r) & (np.abs(w[:, 2] - z_ref) < 0.3)
    assert m.sum() >= 3, f"no collider floor near {xy} at z {z_ref}"
    A = np.c_[w[m, 0] - xy[0], w[m, 1] - xy[1], np.ones(m.sum())]
    return float(np.linalg.lstsq(A, w[m, 2], rcond=None)[0][2]), int(m.sum())


def _unit(k):
    v = np.asarray(fs.NOMINAL_XY[k], float)
    return v / np.linalg.norm(v)


def dressing():
    """Authored equipment around card 21's three boxes, in the cell frame: (name, centre, size, yaw, rgb, collider).
    Real-world sizes: work and conveyor surfaces 0.83 to 0.95 m (a standard industrial bench is 0.9 m), a 2.25 m
    shelving rack, a 1.6 m oven housing, the Franka on a 0.75 m pedestal. No authored collider is within 0.85 m of the
    base except the three boxes (card 21 critic margin for the hand). No colour is red-dominant: only the workpiece is."""
    out = [("pedestal", (0, 0, -H_PED / 2), (0.3, 0.3, H_PED), 0.0, (0.2, 0.2, 0.22), False)]
    z0 = -H_PED
    u = _unit("warehouse_slot")
    yaw = math.atan2(u[1], u[0])
    t = np.array([-u[1], u[0]])
    rc, depth, width, height = 0.85 + 0.25, 0.5, 1.2, 2.25  # rack: front face at 0.85 m from the base
    for i, (a, b) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))):  # four uprights
        xy = u * (rc + a * (depth / 2 - 0.03)) + t * b * (width / 2 - 0.03)
        out.append((f"rack_post{i}", (*xy, z0 + height / 2), (0.06, 0.06, height), yaw, (0.1, 0.2, 0.75), True))
    for j, zl in enumerate((0.15, 0.6, 1.05, 1.5, 1.95)):  # shelf decks with orange beams
        xy = u * rc
        out.append((f"rack_deck{j}", (*xy, z0 + zl), (depth, width, 0.04), yaw, (0.85, 0.72, 0.15), True))
        for k in range(3):  # bins on the shelves
            bxy = u * rc + t * (k - 1) * 0.38
            out.append((f"rack_bin{j}{k}", (*bxy, z0 + zl + 0.14), (0.36, 0.3, 0.24), yaw, (0.85, 0.85, 0.8), True))
    out.append(("io_ledge", (*(u * 0.72), 0.20 - 0.02 - 0.015), (0.26, 0.3, 0.03), yaw, (0.5, 0.5, 0.5), False))
    # conveyor from the belt end outward along +x: bed, side rails, legs (visual; the hand-off box is card 21's)
    x0, x1, wb, top = 0.585, 1.3, 0.3, 0.08 - 0.005
    out.append(("conv_bed", ((x0 + x1) / 2, 0, top - 0.02), (x1 - x0, wb, 0.04), 0.0, (0.15, 0.15, 0.15), False))
    for i, s_ in enumerate((-1, 1)):  # names are USD identifiers: letters, digits, underscores
        out.append((f"conv_rail{i}", ((x0 + x1) / 2, s_ * (wb / 2 + 0.02), top + 0.01), (x1 - x0, 0.03, 0.08), 0.0, (0.6, 0.6, 0.62), False))
        for j, xl in enumerate((x0 + 0.05, x1 - 0.05)):
            out.append((f"conv_leg{i}{j}", (xl, s_ * (wb / 2 - 0.02), (z0 + top - 0.04) / 2), (0.05, 0.05, top - 0.04 - z0), 0.0, (0.4, 0.4, 0.42), False))
    u = _unit("oven_tray")
    yaw = math.atan2(u[1], u[0])
    rc, d, w, h = 0.85 + 0.4, 0.8, 0.8, 1.6  # oven housing: front face at 0.85 m
    out.append(("oven", (*(u * rc), z0 + h / 2), (d, w, h), yaw, (0.62, 0.64, 0.66), True))
    out.append(("oven_door", (*(u * 0.845), 0.12 + 0.12), (0.01, 0.5, 0.2), yaw, (0.08, 0.08, 0.08), False))
    out.append(("tray_ledge", (*(u * 0.71), 0.12 - 0.02 - 0.015), (0.28, 0.3, 0.03), yaw, (0.5, 0.5, 0.5), False))
    return out


BOX_RGB = {"warehouse_slot": (0.35, 0.45, 0.65), "belt_end": (0.25, 0.25, 0.25), "oven_tray": (0.3, 0.3, 0.32)}  # card 21's orange tray reads as red


def station_boxes(scene):
    """Card 21's boxes, each standing on the floor: (name, centre, size, yaw)."""
    out = []
    for k, b in scene["boxes"].items():
        x, y, top = b["top_centre"]
        sx, sy, _ = b["size"]
        out.append((k, (x, y, (top - H_PED) / 2), (sx, sy, top + H_PED), b["yaw_rad"]))
    return out


def box_corners(cen, size, yaw):
    c = np.array([[a, b, d] for a in (-.5, .5) for b in (-.5, .5) for d in (-.5, .5)]) * size
    R = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
    return c @ R.T + cen


def cell_points(scene):
    pts = [box_corners(np.array(c), np.array(s), y) for _, c, s, y, *_ in dressing()]
    pts += [box_corners(np.array(c), np.array(s), y) for _, c, s, y in station_boxes(scene)]
    pts.append(box_corners(np.array([0.1, 0, 0.45]), np.array([0.9, 1.3, 0.9]), 0.0))  # the arm's reach envelope
    return np.vstack(pts)


def views_in_cell(views, Tp, Tr):
    """Held-out views (recon frame, T_twin_from_recon Tr) to the cell frame: OpenCV camera-to-cell matrices."""
    return {k: dict(v, T_cell_from_cam=(np.linalg.inv(Tp) @ Tr @ np.asarray(v["T_world_from_cam"], float)).tolist())
            for k, v in views.items()}


def video_view(v, w=1280):
    """The same view at w px wide: intrinsics scaled, height rounded down to even."""
    s = w / v["w"]
    h = int(v["h"] * s) // 2 * 2
    return dict(v, fx=v["fx"] * s, fy=v["fy"] * s, cx=v["cx"] * s, cy=v["cy"] * s, w=w, h=h)


def pick_views(views_json):
    vs = json.load(open(views_json))
    by = {v["name"]: v for v in vs}
    return {k: by[n] for k, n in VIEWS.items()}


def project(v, pts):
    """Pixels (u, v) and depth of cell-frame points in view v (OpenCV intrinsics of the capture)."""
    M = np.asarray(v["T_cell_from_cam"], float)
    pc = (np.linalg.inv(M) @ np.c_[pts, np.ones(len(pts))].T).T
    z = pc[:, 2]
    return np.c_[v["fx"] * pc[:, 0] / z + v["cx"], v["fy"] * pc[:, 1] / z + v["cy"]], z


def bbox(v, pts, grow=0):
    uv, z = project(v, pts)
    u0, v0 = np.floor(uv.min(0)).astype(int) - grow
    u1, v1 = np.ceil(uv.max(0)).astype(int) + grow
    return max(0, u0), max(0, v0), min(v["w"], u1), min(v["h"], v1)


# ---- executor (from sim/manip/isaac_factory.py, sha256 in card.json), plus the log-time stretch ------------------
def swing(a_, b_, v):
    ra, rb = math.hypot(*a_[:2]), math.hypot(*b_[:2])
    ta, tb = math.atan2(a_[1], a_[0]), math.atan2(b_[1], b_[0])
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
    out, cur = [], np.asarray(start, float)
    for k, step in enumerate(plan["steps"]):
        for sk in step["skills"]:
            t = np.asarray(sk["target"], float)
            if sk["skill"] == "move_to":
                out += [(p, None, k) for p in swing(cur, t, SPEED)] + [(t, None, k)] * int(SETTLE_S / DT)
                cur = t
            else:
                g = "close" if sk["skill"] == "grasp" else "open"
                out += [(p, None, k) for p in line(cur, t, SPEED_Z)] + [(t, None, k)] * int(SETTLE_S / DT)
                out += [(t, g, k)] + [(t, None, k)] * (int(GRIP_S / DT) - 1)
                out += [(p, None, k) for p in line(t, cur, SPEED_Z)]
    return out


def stretch(seg, m):
    """Resample one step's per-update targets to m updates (linear in time); each gripper command fires once, at the
    first update whose source time reaches it. The step's first and last targets are kept."""
    n = len(seg)
    assert m >= n, f"the step's path ({n} updates) is longer than its log duration ({m})"
    P = np.array([p for p, _, _ in seg])
    cmds = [(j, g) for j, (_, g, _) in enumerate(seg) if g]
    out = []
    for i in range(m):
        s = i * (n - 1) / (m - 1)
        j = int(math.floor(s))
        f = s - j
        p = P[j] if j + 1 >= n else P[j] * (1 - f) + P[j + 1] * f
        out.append([p, None, seg[0][2]])
    for j, g in cmds:
        i = int(math.ceil(j * (m - 1) / (n - 1)))
        while out[i][1] is not None:
            i += 1
        out[i][1] = g
        for q in range(i, m):  # hold the grip target until the source has passed it (no blend through a grip)
            if q * (n - 1) / (m - 1) >= j + int(GRIP_S / DT) - 1:
                break
            out[q][0] = P[j]
    return [tuple(x) for x in out]


def schedule(plan, start):
    """Per update: (target, grip, step) from log time -PRE_S. Hold the start pose, step 1 over its logged duration, hold
    until step 2's logged start, step 2 over its duration, then park and hold. Also the update index of each step."""
    raw = trajectory(plan, start)
    seg = [[x for x in raw if x[2] == k] for k in range(len(fs.LOG_STEPS))]
    pre = int(round(PRE_S / DT))
    out = [(np.asarray(start, float), None, -2)] * pre
    idx = []
    for k, st in enumerate(fs.LOG_STEPS):
        u0 = pre + int(round(STEP_START[k] / DT))
        out += [(out[-1][0], None, -2)] * (u0 - len(out))
        m = int(round(st["duration_s"] / DT))
        idx.append((len(out), len(out) + m))
        out += stretch(seg[k], m)
    last = out[-1][0]
    out += [(p, None, -1) for p in swing(last, np.array(PARK), SPEED)] + [(np.array(PARK), None, -1)] * int(SETTLE_S / DT)
    return out, idx, [len(s) for s in seg]


def on_top(c, box):
    x, y, top = box["top_centre"]
    zone = min(box["size"][:2]) / 2 - fs.WP / 2
    return bool(np.linalg.norm(c[:2] - [x, y]) <= zone)


def tick_preds(c, v, width, tip, b, belt_ticks):
    rest = lambda box: abs(c[2] - (box["top_centre"][2] + fs.WP / 2)) <= Z_TOL and float(np.linalg.norm(v)) <= V_REST
    released = bool(width >= OPEN_W and np.linalg.norm(tip - c) >= AWAY)
    belt_now = on_top(c, b["belt_end"]) and rest(b["belt_end"]) and released
    return {"step1_on_belt": belt_ticks >= int(BELT_S / DT), "in_zone": on_top(c, b["oven_tray"]),
            "resting": bool(rest(b["oven_tray"])), "released": released}, belt_now


def quat_to_R(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


# ---- render timing (card 41's window rule) ---------------------------------------------------------------------
def lag_fit(t, rp, sp, max_s=1.0, min_px_s=4.0):
    """Time shift dt (s) that best maps the simulated pixel track onto the rendered one, rendered(t) ~ sim(t - dt) + o.
    The constant offset o (the visible red faces' centroid against the projected cube centre) is the median residual over
    every seen sample, which the resting samples dominate; the error is the median residual over the seen samples whose
    simulated pixel speed is at least min_px_s. Without o, an offset along the motion would read as a lag.
    Returns (dt, median error px, samples used, offset px). A render lagging L updates gives dt = L / 60."""
    t, rp, sp = np.asarray(t, float), np.asarray(rp, float), np.asarray(sp, float)
    vel = np.hypot(*np.gradient(sp, t, axis=0).T)
    seen = np.isfinite(rp[:, 0])
    use = seen & (vel >= min_px_s)
    if use.sum() < 2:
        return None, None, int(use.sum()), None
    best = None
    for dt in np.arange(-round(max_s * 60), round(max_s * 60) + 1) / 60:
        q = np.c_[np.interp(t - dt, t, sp[:, 0]), np.interp(t - dt, t, sp[:, 1])]
        o = np.median(rp[seen] - q[seen], axis=0)
        e = float(np.median(np.linalg.norm(rp[use] - q[use] - o, axis=1)))
        if best is None or e < best[1] - 1e-9:
            best = (float(dt), e, [float(o[0]), float(o[1])])
    return best[0], best[1], int(use.sum()), best[2]


STATES = (("unload", -1.0, 50.0), ("transport", 50.0, None))


def red_centroid(img, roi):
    """Centroid of the authored pure red (green and blue stay near 0 under any white light; a photographed red does not)."""
    u0, v0, u1, v1 = roi
    f = img[v0:v1, u0:u1].astype(np.float32)
    m = (f[..., 0] > 80) & (f[..., 1:].max(2) < 25)
    vv, uu = np.nonzero(m)
    return (u0 + uu.mean(), v0 + vv.mean()) if len(uu) >= 4 else (np.nan, np.nan)


# ---- laptop: selftest, preview, score --------------------------------------------------------------------------
def selftest():
    scene = fs.sample(0)
    plan = fs.scripted_plan(scene)
    start = np.array([0.3, 0.0, 0.5])
    sch, idx, n = schedule(plan, start)
    pre = int(round(PRE_S / DT))
    for k, st in enumerate(fs.LOG_STEPS):
        a, b = idx[k]
        assert abs((a - pre) * DT - STEP_START[k]) <= DT / 2 + 1e-9, (k, a)
        assert abs((b - a) * DT - st["duration_s"]) <= DT / 2 + 1e-9, (k, b - a)
        assert all(x[2] == k for x in sch[a:b])
        raw = [x for x in trajectory(plan, start) if x[2] == k]
        assert [g for _, g, _ in raw if g] == [g for _, g, _ in sch[a:b] if g]  # same grips, same order
        assert np.allclose(sch[a][0], raw[0][0]) and np.allclose(sch[b - 1][0], raw[-1][0])
        gi = [i for i in range(a, b) if sch[i][1]]
        for i in gi:  # the target holds still through each grip
            assert np.allclose(sch[i][0], sch[i + int(GRIP_S / DT) - 1][0])
        sp = max(np.linalg.norm(sch[i + 1][0] - sch[i][0]) for i in range(a, b - 1)) / DT
        assert sp <= SPEED + 1e-6, sp  # stretched, never faster than the source
    # projection: OpenCV pixels agree with USD's frustum rule for the same view
    sys.path.insert(0, os.path.join(HERE, "..", "colab"))
    from isaac_heldout import project_usd
    v = {"fx": 1136.2, "fy": 1136.3, "cx": 1039.1, "cy": 688.0, "w": 2069, "h": 1378}
    Tc = np.eye(4)
    Tc[:3, :3] = [[0, 0, 1], [-1, 0, 0], [0, -1, 0]]  # looking along +x
    Tc[:3, 3] = [-4, 0.2, 0.5]
    v["T_cell_from_cam"] = Tc.tolist()
    p = np.array([[0.3, -0.4, 0.2]])
    uv, _ = project(v, p)
    attrs, M = usd_camera(dict(v, T_world_from_cam=Tc))
    assert np.allclose(uv[0], project_usd(attrs, M, p[0], v["w"], v["h"]), atol=1e-6)
    # lag fit: a render 3 updates late, slow (6 px/s), with 0.7 px centroid noise and the workpiece unseen a third of the time
    rng = np.random.default_rng(1)
    t = np.arange(-1, 60, 1 / 60)
    x = np.where((t > 10) & (t < 40), (t - 10) * 6.0, np.where(t >= 40, 180, 0)) + 100
    y = np.where((t > 20) & (t < 30), (t - 20) * 5.0, np.where(t >= 30, 50, 0)) + 300
    sp = np.c_[x, y]
    rp = np.c_[np.interp(t - 0.05, t, x), np.interp(t - 0.05, t, y)] + rng.normal(0, 0.7, (len(t), 2))
    rp[(t > 15) & (t < 25)] = np.nan
    dt, e, nu, o = lag_fit(t, rp, sp)
    assert abs(dt - 0.05) <= 1 / 60 + 1e-9 and e < 1.5 and nu > 600, (dt, e, nu)
    dt, e, nu, o = lag_fit(t, rp + [3.0, -2.0], sp)  # a constant centroid offset is not a lag
    assert abs(dt - 0.05) <= 1 / 60 + 1e-9 and e < 1.5 and abs(o[0] - 3) < 0.3 and abs(o[1] + 2) < 0.3, (dt, e, o)
    dt, e, nu, o = lag_fit(t, np.c_[np.interp(t - 0.3, t, x), np.interp(t - 0.3, t, y)], sp)  # a 0.3 s lag fails the gate
    assert abs(dt - 0.3) <= 1 / 60 + 1e-9, dt
    img = np.full((50, 50, 3), 120, np.uint8)
    img[20:25, 30:35] = (220, 0, 2)    # the authored pure red, lit
    img[5:9, 5:9] = (200, 40, 40)      # a photographed red (the corridor's fire extinguisher) is not it
    img[40:44, 5:9] = (243, 179, 89)   # nor orange
    c = red_centroid(img, (0, 0, 50, 50))
    assert abs(c[0] - 32) < 1e-6 and abs(c[1] - 22) < 1e-6, c
    for rgb in [*BOX_RGB.values(), *[d[4] for d in dressing()]]:  # no authored colour other than the workpiece is red
        for gain in (0.3, 1.0, 1.5):
            srgb = np.clip(255 * (np.clip(np.array(rgb) * gain, 0, 1) ** (1 / 2.2)), 0, 255)
            im = np.tile(srgb.astype(np.uint8), (6, 6, 1))
            assert np.isnan(red_centroid(im, (0, 0, 6, 6))[0]), rgb
    names = [d[0] for d in dressing()]  # USD prim names (run 1 of card 42 died on conv_rail-1)
    assert len(set(names)) == len(names) and all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n) for n in names), names
    w = np.c_[rng.uniform(-1, 1, (500, 2)), np.full(500, -H_PED + 0.002)]  # surface_z on a cell-frame floor
    assert abs(surface_z(w, (0.0, 0.0), r=0.2)[0] - (-H_PED + 0.002)) < 1e-9
    for k in (0, 1, 2):  # card 21's Neon plans fit their logged durations
        pl = json.load(open(os.path.join(PLANS, f"seed_{k:02d}.json")))
        assert pl["scene"] == fs.sample(k) and fs.check_plan(pl["plan"], pl["scene"])[0]
        schedule(pl["plan"], start)
    print("selftest ok, steps (updates):", idx, "source", n)


PLANS = os.path.join(HERE, "..", "..", "..", "experiments", "recon", "20261210-42-industrial-cell-arm", "evidence", "plans")


def preview(coll_npy, views_json, real_dir, out):
    from PIL import Image, ImageDraw
    w = np.load(coll_npy)
    fz, p5, p95 = floor_z(w)
    Tp = T_place(fz)
    Tr = np.array(json.load(open(os.path.join(HERE, "..", "..", "..", "twins", "delivery_area", "v0.3", "twin.json")))["frame"]["T_twin_from_recon"])
    vs = views_in_cell(pick_views(views_json), Tp, Tr)
    scene = fs.sample(0)
    names = [x["name"] for x in json.load(open(views_json))]
    os.makedirs(out, exist_ok=True)
    info = {"floor_z": fz, "floor_p5": p5, "floor_p95": p95}
    for k, v in vs.items():
        img = Image.open(os.path.join(real_dir, f"real_{names.index(v['name'])}.png")).convert("RGB")
        d = ImageDraw.Draw(img)
        parts = [(c, s, y, "orange") for _, c, s, y, *_ in dressing()] + [(c, s, y, "red") for _, c, s, y in station_boxes(scene)]
        for c, s, y, col in parts:
            uv, z = project(v, box_corners(np.array(c), np.array(s), y))
            if (z <= 0).any():
                continue
            for i in range(8):
                for j in range(i + 1, 8):
                    if bin(i ^ j).count("1") == 1:
                        d.line([tuple(uv[i]), tuple(uv[j])], fill=col, width=2)
        bb = bbox(v, cell_points(scene))
        d.rectangle(bb, outline="yellow", width=3)
        img.save(os.path.join(out, f"preview_{k}.png"))
        _, z = project(v, np.zeros((1, 3)))
        info[k] = {"bbox": [int(x) for x in bb], "base_depth_m": float(z[0]),
                   "bbox_frac": (bb[2] - bb[0]) * (bb[3] - bb[1]) / (v["w"] * v["h"])}
    print(json.dumps(info))
    return info


def score(out, real_dir, views_json):
    """Per view, the splat-alone Isaac render (no cell in it) against the capture photo, over three masks: the full frame,
    the cell's box (where floaters in front of the cell matter most) and the rest outside the box grown by 40 px.
    One gain, the median photo-to-render luma ratio over unclipped pixels, puts both on one exposure. Reported:
    agree = share of pixels whose every channel is within 20 levels after the gain; tiles = share of 16 px tiles with
    luma SSIM of at least 0.7 (exposure-proof, and a smear or floater that blurs texture lowers it); psnr after the gain."""
    from PIL import Image
    info = json.load(open(os.path.join(out, "c42_isaac.json")))
    names = [x["name"] for x in json.load(open(views_json))]
    lum = lambda x: x @ [0.299, 0.587, 0.114]
    res = {}
    for k, n in VIEWS.items():
        r = np.asarray(Image.open(os.path.join(out, f"splat_alone_{k}.png")).convert("RGB"), np.float64)
        g = np.asarray(Image.open(os.path.join(real_dir, f"real_{names.index(n)}.png")).convert("RGB"), np.float64)
        lr, lg = lum(r), lum(g)
        ok = (lg > 10) & (lg < 245) & (lr > 10)
        gain = float(np.median(lg[ok] / lr[ok]))
        rg = np.clip(r * gain, 0, 255)
        u0, v0, u1, v1 = map(int, info["composite"][k]["bbox"])  # the job writes them as floats (json default=float)
        g0, h0, g1, h1 = map(int, info["composite"][k]["bbox_grown"])
        full = np.ones(lr.shape, bool)
        box = np.zeros(lr.shape, bool)
        box[v0:v1, u0:u1] = True
        outside = full.copy()
        outside[h0:h1, g0:g1] = False
        T = 16
        H_, W_ = (lr.shape[0] // T) * T, (lr.shape[1] // T) * T
        a = lum(rg)[:H_, :W_].reshape(H_ // T, T, W_ // T, T).swapaxes(1, 2).reshape(-1, T * T)
        b = lg[:H_, :W_].reshape(H_ // T, T, W_ // T, T).swapaxes(1, 2).reshape(-1, T * T)
        ma, mb, va, vb = a.mean(1), b.mean(1), a.var(1), b.var(1)
        cov = ((a - ma[:, None]) * (b - mb[:, None])).mean(1)
        c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
        ssim = ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma ** 2 + mb ** 2 + c1) * (va + vb + c2))
        tile_mask = lambda m: m[:H_, :W_].reshape(H_ // T, T, W_ // T, T).swapaxes(1, 2).reshape(-1, T * T).all(1)
        row = {"view": n, "gain": gain}
        for name, m in (("full", full), ("cell_box", box), ("outside", outside)):
            d = np.abs(rg - g)[m]
            tm = tile_mask(m)
            row[name] = {"agree_frac": float((d.max(1) <= 20).mean()), "tiles_ssim07": float((ssim[tm] >= 0.7).mean()) if tm.any() else None,
                         "psnr": float(10 * np.log10(255 ** 2 / (d ** 2).mean())), "pixels": int(m.sum())}
        res[k] = row
    json.dump(res, open(os.path.join(out, "c42_score.json"), "w"), indent=1)
    print(json.dumps(res))
    return res


# ---- Isaac -----------------------------------------------------------------------------------------------------
def run(twin_dir, splat, collider, views_json, plans_dir, seeds, out):
    lo_s, hi_s = map(int, seeds.split("-"))
    os.makedirs(out, exist_ok=True)
    from isaacsim import SimulationApp
    app = SimulationApp({"headless": True})
    import omni.kit.app
    for ext in ("isaacsim.core.experimental.objects", "isaacsim.core.experimental.prims",
                "isaacsim.robot.experimental.manipulators.examples", "omni.replicator.core"):
        omni.kit.app.get_app().get_extension_manager().set_extension_enabled_immediate(ext, True)
    import carb
    import subprocess
    import time
    import omni.replicator.core as rep
    import omni.timeline
    from PIL import Image
    from pxr import Gf, Usd, UsdGeom, UsdPhysics, UsdShade
    import isaacsim.core.experimental.utils.stage as stage_utils
    from isaacsim.core.experimental.objects import Cube
    from isaacsim.core.experimental.prims import GeomPrim
    from isaacsim.robot.experimental.manipulators.examples.franka.pick_place import FrankaPickPlace
    import load_twin

    st = carb.settings.get_settings()
    stage = stage_utils.create_new_stage()
    twin = load_twin.load(twin_dir, appearance=splat, collider=collider)
    vtx, _ = load_twin.read_ply(twin["collider"]["_path"])
    wv = vtx @ twin["_T"][:3, :3].T + twin["_T"][:3, 3]  # collider vertices, twin frame
    fz, p5, p95 = floor_z(wv)
    Tp = T_place(fz)
    Tr = twin["_T"].copy()
    twin["_T"] = np.linalg.inv(Tp) @ twin["_T"]  # world = cell frame (manip's isaac_t1.py --place)
    load_twin.add_to_stage(stage, twin)
    cv = (np.linalg.inv(Tp) @ np.c_[wv, np.ones(len(wv))].T).T[:, :3]  # collider vertices, cell frame

    boxes = {}
    scene0 = fs.sample(lo_s)
    for k, cen, size, yaw in station_boxes(scene0):
        boxes[k] = Cube(f"/World/{k}", sizes=1.0, scales=list(size), positions=list(cen), colors=BOX_RGB[k])
        GeomPrim(paths=f"/World/{k}", apply_collision_apis=True)
        boxes[k].set_world_poses(positions=[list(cen)], orientations=[[math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)]])
    UsdGeom.Xform.Define(stage, "/World/cell")
    for name, cen, size, yaw, rgb, coll in dressing():
        g = UsdGeom.Cube.Define(stage, f"/World/cell/{name}")
        g.CreateSizeAttr(1.0)
        g.CreateDisplayColorAttr([Gf.Vec3f(*rgb)])
        xf = UsdGeom.Xformable(g)
        xf.AddTranslateOp().Set(Gf.Vec3d(*map(float, cen)))
        xf.AddRotateZOp().Set(float(math.degrees(yaw)))
        xf.AddScaleOp().Set(Gf.Vec3f(*map(float, size)))
        if coll:
            UsdPhysics.CollisionAPI.Apply(g.GetPrim())
    sp_surf, sp_n = surface_z(cv, SPARE)
    # spare: held kinematic 3 cm above the collider until the first trial starts, then dropped (card 41 critic: its fall
    # and settling are sampled, not spent in the warm-up). Directly under /World (card 41: no rigid body under a transform)
    sp_z0 = sp_surf + fs.WP / 2 + 0.03
    g = UsdGeom.Cube.Define(stage, "/World/spare")
    g.CreateSizeAttr(1.0)
    g.CreateDisplayColorAttr([Gf.Vec3f(0.85, 0.85, 0.85)])
    xf = UsdGeom.Xformable(g)
    xf.AddTranslateOp().Set(Gf.Vec3d(SPARE[0], SPARE[1], sp_z0))
    xf.AddOrientOp().Set(Gf.Quatf(1.0, 0.0, 0.0, 0.0))
    xf.AddScaleOp().Set(Gf.Vec3f(fs.WP, fs.WP, fs.WP))
    sp_prim = g.GetPrim()
    UsdPhysics.CollisionAPI.Apply(sp_prim)
    sp_rb = UsdPhysics.RigidBodyAPI.Apply(sp_prim)
    sp_rb.CreateKinematicEnabledAttr(True)
    UsdPhysics.MassAPI.Apply(sp_prim).CreateMassAttr(0.05)
    import omni.physx
    phx = omni.physx.get_physx_interface()

    def body(path):  # card 41: PhysX pose (w, x, y, z), USD if PhysX does not answer
        try:
            r = phx.get_rigidbody_transformation(path)
            if r and r.get("ret_val", True):
                q = r["rotation"]
                return list(r["position"]), [q[3], q[0], q[1], q[2]], "physx"
        except Exception:
            pass
        M = UsdGeom.Xformable(stage.GetPrimAtPath(path)).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
        t_, q_ = M.ExtractTranslation(), M.ExtractRotationQuat()
        return [t_[0], t_[1], t_[2]], [q_.GetReal(), *q_.GetImaginary()], "usd"

    pp = FrankaPickPlace()
    s = fs.WP
    pp.setup_scene(cube_initial_position=np.array(scene0["workpiece"]["centre"]), cube_size=np.array([s, s, s]),
                   target_position=np.array([0.5, 0.2, 0.2]))
    pp.robot.set_world_poses(positions=[0.0, 0.0, 0.0], orientations=[1.0, 0.0, 0.0, 0.0])
    keep = {"twin", "Cube", "robot", "cell", "spare", *fs.BOX}
    stock = []
    for prim in list(stage.GetPrimAtPath("/World").GetChildren()):  # the stock scene's ground and walls: the twin replaces them
        t = prim.GetTypeName()
        if prim.GetName() not in keep and t != "PhysicsScene" and "Light" not in t and not prim.GetName().startswith("cam_"):
            stock.append(str(prim.GetPath()))
            prim.SetActive(False)
    cube_prim = stage.GetPrimAtPath("/World/Cube")
    UsdShade.MaterialBindingAPI(cube_prim).UnbindAllBindings()
    UsdGeom.Gprim(cube_prim).CreateDisplayColorAttr([Gf.Vec3f(1.0, 0.0, 0.0)])  # pure red: tracked by channel dominance

    vs = views_in_cell(pick_views(views_json), Tp, Tr)
    vv = {k: video_view(v) for k, v in vs.items()}
    anns, rps = {}, {}

    def attach(views):  # one camera and render product per view (card 31: even width, same intrinsics, cropped back)
        for k, v in views.items():
            W = v["w"] + v["w"] % 2
            attrs, M = usd_camera(dict(v, w=W, T_world_from_cam=v["T_cell_from_cam"]))
            path = f"/World/cam_{k}_{v['w']}"
            cam = UsdGeom.Camera.Define(stage, path)
            cam.CreateFocalLengthAttr(attrs["focalLength"])
            cam.CreateHorizontalApertureAttr(attrs["horizontalAperture"])
            cam.CreateVerticalApertureAttr(attrs["verticalAperture"])
            cam.CreateHorizontalApertureOffsetAttr(attrs["horizontalApertureOffset"])
            cam.CreateVerticalApertureOffsetAttr(attrs["verticalApertureOffset"])
            cam.CreateClippingRangeAttr(Gf.Vec2f(0.05, 500.0))
            UsdGeom.Xformable(cam).AddTransformOp().Set(Gf.Matrix4d(*M.T.reshape(-1).tolist()))
            rps[k] = rep.create.render_product(path, (W, v["h"]))
            anns[k] = rep.AnnotatorRegistry.get_annotator("rgb")
            anns[k].attach(rps[k])

    def detach():
        for k in list(rps):
            anns[k].detach()
            rps[k].destroy()
            del rps[k], anns[k]

    st.set("/rtx/post/tonemap/op", 1)  # card 28: Linear, sRGB on; card 31: DLAA on an even-width product
    st.set("/rtx/post/tonemap/enableSrgbToGamma", True)
    st.set("/rtx/post/aa/op", 4)
    st.set("/app/player/useFixedTimeStepping", True)
    cur = {"v": vs}

    def grab(k):
        d = np.asarray(anns[k].get_data())
        h, w_ = cur["v"][k]["h"], cur["v"][k]["w"]
        return d[:h, :w_, :3].copy() if d.ndim == 3 and d.shape[0] >= h and d.shape[1] >= w_ else None

    def wait_frames(limit_s, code=7):
        t_, n_ = time.time(), 0
        while time.time() - t_ < limit_s:
            app.update()
            n_ += 1
            if all(grab(k) is not None for k in anns):
                break
        if any(grab(k) is None for k in anns):
            print("[isaac_c42] RTX camera never produced a frame" if code == 7 else "[isaac_c42] video cameras gave no frame", flush=True)
            app.close()
            sys.exit(code)
        for _ in range(30):
            app.update()
        return round(time.time() - t_, 1)

    tl = omni.timeline.get_timeline_interface()
    stage.SetTimeCodesPerSecond(60)  # card 41: a new stage loops at time code 100, 24 per second
    stage.SetStartTimeCode(0)
    stage.SetEndTimeCode(1e6)
    tl.set_time_codes_per_second(60)
    tl.set_start_time(0.0)
    tl.set_end_time(1e5)
    tl.set_looping(False)
    tl.set_current_time(0.0)
    tl.play()  # before the first frame: no annotator data while stopped (card 41, P71)
    info = {"isaac_settings": None, "floor_z": fz, "floor_p5": p5, "floor_p95": p95,
            "T_twin_from_cell": Tp.tolist(), "stock_deactivated": stock, "views": {k: v["name"] for k, v in vs.items()},
            "spare_surface_z": sp_surf, "spare_surface_n": sp_n, "composite": {}, "camera_ready_s": {},
            "appearance": {k: twin["appearance"][k] for k in ("file", "sha256")}, "collider": {k: twin["collider"][k] for k in ("file", "sha256")}}

    def settle(n=20):
        for _ in range(n):
            app.update()
        return {k: grab(k) for k in anns}

    # composite at full capture resolution, one render product at a time (card 31): cell hidden against shown
    geo = ["/World/cell", "/World/robot", "/World/Cube", "/World/spare", *[f"/World/{k}" for k in fs.BOX]]
    pts = cell_points(scene0)
    for k, v in vs.items():
        attach({k: v})
        info["camera_ready_s"][k] = wait_frames(900)
        for p in geo:
            UsdGeom.Imageable(stage.GetPrimAtPath(p)).MakeInvisible()
        alone = settle()[k]
        for p in geo:
            UsdGeom.Imageable(stage.GetPrimAtPath(p)).MakeVisible()
        withc = settle()[k]
        Image.fromarray(alone).save(os.path.join(out, f"splat_alone_{k}.png"))
        Image.fromarray(withc).save(os.path.join(out, f"with_cell_{k}.png"))
        ch = np.abs(withc.astype(int) - alone.astype(int)).max(2) > 25
        u0, v0, u1, v1 = bbox(v, pts)
        g0, h0, g1, h1 = bbox(v, pts, 40)
        m = np.ones(ch.shape, bool)
        m[h0:h1, g0:g1] = False
        info["composite"][k] = {"bbox": [u0, v0, u1, v1], "bbox_grown": [g0, h0, g1, h1], "inside_changed": float(ch[v0:v1, u0:u1].mean()),
                                "outside_changed": float(ch[m].mean()) if m.any() else 0.0,
                                "splat_mean": float(alone.mean()), "splat_std": float(alone.std())}
        detach()
    info["isaac_settings"] = {k: st.get(k) for k in ("/rtx/post/tonemap/op", "/rtx/post/tonemap/enableSrgbToGamma",
                                                     "/rtx/post/aa/op", "/app/player/useFixedTimeStepping", "/rtx/rendermode")}
    cur["v"] = vv
    attach(vv)  # the videos: 1280 px wide, the capture intrinsics scaled
    info["video_camera_ready_s"] = wait_frames(300, code=4)
    vs = vv

    down = pp.robot.get_downward_orientation()
    trials = []
    for seed in range(lo_s, hi_s + 1):
        pf = json.load(open(os.path.join(plans_dir, f"seed_{seed:02d}.json")))
        scene = fs.sample(seed)
        assert pf["scene"] == scene, "plan file was made for another scene"
        valid, why = fs.check_plan(pf["plan"], scene)
        b = scene["boxes"]
        for k, cen, size, yaw in station_boxes(scene):
            boxes[k].set_world_poses(positions=[list(cen)], orientations=[[math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)]])
        w = scene["workpiece"]
        pp.reset(cube_position=np.array(w["centre"]),
                 cube_orientation=np.array([math.cos(w["yaw_rad"] / 2), 0, 0, math.sin(w["yaw_rad"] / 2)]))
        pp.robot.open_gripper()
        for _ in range(30):  # isaac_factory.py: let the reset pose and the boxes settle before timing starts
            app.update()
        if seed == lo_s:
            sp_rb.GetKinematicEnabledAttr().Set(False)  # dropped at log time -1 s of the first trial
        dof, hpos, hq = (np.asarray(x)[0] for x in pp.robot.get_current_state())
        start = hpos + quat_to_R(hq)[:, 2] * TCP
        sch, idx, src_n = schedule(pf["plan"], start) if valid else ([], [], [])
        wp_z0 = float(pp.cube.get_world_poses()[0].numpy()[0][2])
        writers = {}
        for k, v in vs.items():
            writers[k] = subprocess.Popen(
                ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{v['w']}x{v['h']}",
                 "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                 os.path.join(out, f"seed_{seed:02d}_{k}.mp4")], stdin=subprocess.PIPE)
        tau, poses, track, hold, frames = [tl.get_current_time()], [], {k: [] for k in vs}, [], {k: 0 for k in vs}
        belt_ticks, n, t0, black = 0, 0, time.time(), 0
        while True:
            if n < len(sch):
                p, g, _ = sch[n]
                pp.robot.set_end_effector_pose(position=p + [0.0, 0.0, TCP], orientation=down)
                if g == "close":
                    pp.robot.close_gripper()
                elif g == "open":
                    pp.robot.open_gripper()
            app.update()
            n += 1
            tau.append(tl.get_current_time())
            c = pp.cube.get_world_poses()[0].numpy()[0]
            vel = pp.cube.get_velocities()[0].numpy()[0]
            spp, spq, sp_src = body("/World/spare")
            dof, hpos, hq = (np.asarray(x)[0] for x in pp.robot.get_current_state())
            width = float(dof[7] + dof[8])
            preds, now = tick_preds(c, vel, width, hpos + quat_to_R(hq)[:, 2] * TCP, b, belt_ticks)
            belt_ticks = belt_ticks + 1 if now else (belt_ticks if preds["step1_on_belt"] else 0)
            preds["step1_on_belt"] = belt_ticks >= int(BELT_S / DT)
            t_log = (n - int(round(PRE_S / DT))) * DT  # log time of the scene this update produced
            poses.append({"u": n, "t": round(t_log, 6), "wp": [float(x) for x in c], "spare": [float(x) for x in spp],
                          "spare_q": [float(x) for x in spq], "spare_src": sp_src, "width": width})
            for k, v in vs.items():  # every update is tracked (60 Hz); every other one goes to the video (30 fps)
                f = grab(k)
                if f is None:
                    track[k].append((t_log, np.nan, np.nan, *project(v, c[None])[0][0]))
                    continue
                if n % 2 == 0:
                    black += int(f.max() < 10)
                    writers[k].stdin.write(np.ascontiguousarray(f).tobytes())
                    frames[k] += 1
                if True:
                    uv, z = project(v, c[None])
                    r = (int(uv[0, 0]) - 60, int(uv[0, 1]) - 60, int(uv[0, 0]) + 60, int(uv[0, 1]) + 60)
                    r = (max(0, r[0]), max(0, r[1]), min(v["w"], r[2]), min(v["h"], r[3]))
                    cen = red_centroid(f, r) if r[2] > r[0] and r[3] > r[1] else (np.nan, np.nan)
                    track[k].append((t_log, *cen, *uv[0]))
                    if seed == lo_s and n % 2 == 0 and any(abs(t_log - ts) < 1e-6 for ts in (20.0, 45.0, 61.0, 80.0)):
                        Image.fromarray(f).save(os.path.join(out, f"still_{k}_t{int(round(t_log))}.png"))
            if n > len(sch):
                hold.append(preds)
                if len(hold) >= int(HOLD_S / DT):
                    break
        ff_rc = {}
        for k in writers:
            writers[k].stdin.close()
            ff_rc[k] = writers[k].wait()
        for k, v in vs.items():
            f = grab(k)
            if f is not None:
                Image.fromarray(f).save(os.path.join(out, f"final_{k}_seed{seed:02d}.png"))
        final = {k: all(h[k] for h in hold) for k in hold[0]} if hold else {}
        final["plan_valid"] = valid
        ok = bool(valid and all(final.values()))
        # timing: the timeline's step durations and starts against the log
        pre = int(round(PRE_S / DT))
        dtau = np.diff(np.array(tau))
        steps = []
        for k, (a, bb) in enumerate(idx):
            steps.append({"start_s": round(tau[a] - tau[pre], 6), "duration_s": round(tau[bb] - tau[a], 6),
                          "log_start_s": STEP_START[k], "log_duration_s": fs.LOG_STEPS[k]["duration_s"], "source_updates": src_n[k]})
        # the workpiece moves only inside the logged steps (from the simulated poses: speed above 1 cm/s)
        W_ = np.array([q["wp"] for q in poses])
        tt = np.array([q["t"] for q in poses])
        sp_wp = np.r_[0.0, np.linalg.norm(np.diff(W_, axis=0), axis=1) / DT]
        mv = tt[sp_wp > 0.01]
        inside = [(STEP_START[k] - GATES["timing_s"], STEP_START[k] + fs.LOG_STEPS[k]["duration_s"] + GATES["timing_s"]) for k in range(2)]
        moved = {"first_s": float(mv.min()) if len(mv) else None, "last_s": float(mv.max()) if len(mv) else None,
                 "outside_steps": int(sum(1 for x in mv if not any(a_ <= x <= b_ for a_, b_ in inside)))}
        # render timing: per view and state, the time shift that best maps the simulated pixel track onto the rendered one
        rlag = {}
        for k in vs:
            A = np.array(track[k], float)
            rlag[k] = {}
            for name, lo, hi in STATES:
                m_ = (A[:, 0] >= lo) & (A[:, 0] <= (hi if hi else A[-1, 0]))
                dt_, e_, nu, o_ = lag_fit(A[m_, 0], A[m_, 1:3], A[m_, 3:5])
                rlag[k][name] = {"dt_s": dt_, "median_err_px": e_, "n_moving_seen": nu, "offset_px": o_, "seen": float(np.isfinite(A[m_, 1]).mean())}
        np.savez_compressed(os.path.join(out, f"tracks_seed{seed:02d}.npz"), **{k: np.array(v, float) for k, v in track.items()})
        json.dump(poses, open(os.path.join(out, f"poses_seed{seed:02d}.json"), "w"))
        # spare on the reconstructed floor (first trial: dropped at its start): from 0.5 s after the drop to the end
        P = np.array([q["spare"] for q in poses])
        Q = np.array([q["spare_q"] for q in poses])
        late = np.arange(len(poses)) >= int(0.5 / DT)
        surf_end, _ = surface_z(cv, P[-1, :2])
        tilt = np.degrees(np.arccos(np.clip([quat_to_R(q)[2, 2] for q in Q[late]], -1, 1)))
        spare_r = {"dropped_this_trial": seed == lo_s, "drop_z": sp_z0, "fell_mm": 1e3 * (sp_z0 - P[-1, 2]),
                   "final_err_mm": 1e3 * (P[-1, 2] - fs.WP / 2 - surf_end),
                   "min_err_after_settle_mm": 1e3 * float((P[late, 2] - fs.WP / 2 - surf_end).min()),
                   "slide_mm": 1e3 * float(np.linalg.norm(P[late, :2] - P[int(0.5 / DT), :2], axis=1).max()),
                   "landing_offset_mm": 1e3 * float(np.linalg.norm(P[-1, :2] - SPARE)),
                   "tilt_deg": float(tilt.max())}
        vids = {}
        for k in vs:
            pr = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                                 "stream=nb_read_frames,r_frame_rate", "-of", "json", os.path.join(out, f"seed_{seed:02d}_{k}.mp4")],
                                capture_output=True, text=True)
            js = (json.loads(pr.stdout or "{}").get("streams") or [{}])[0]
            num, den = map(int, js.get("r_frame_rate", "0/1").split("/"))
            vids[k] = {"written": frames[k], "frames": int(js.get("nb_read_frames", -1)), "fps": num / den if den else 0, "ffmpeg_rc": ff_rc[k]}
        tr = {"seed": seed, "success": ok, "predicates": final, "plan_reasons": why, "steps": steps,
              "dtau_min": float(dtau.min()), "dtau_max": float(dtau.max()), "render_lag": rlag, "workpiece_motion": moved, "spare": spare_r,
              "video": vids, "black_frames": black, "final_cube": [round(float(x), 4) for x in c],
              "wp_start_z": round(wp_z0, 4), "wp_start_z_expected": round(b["warehouse_slot"]["top_centre"][2] + fs.WP / 2, 4),
              "updates": n, "wall_s": round(time.time() - t0, 1)}
        trials.append(tr)
        json.dump(tr, open(os.path.join(out, f"trial_seed{seed:02d}.json"), "w"), indent=1)
        print(f"[isaac_c42] seed {seed}: {'ok' if ok else 'FAIL'} {final} steps {steps} wall {tr['wall_s']}", flush=True)

    g = GATES
    c = info["composite"]
    # per seed and state: every view with enough moving, seen samples passes, and at least one view has them
    lag_ok = []
    for tr in trials:
        for name, _, _ in STATES:
            rows = [tr["render_lag"][k][name] for k in tr["render_lag"]]
            used = [r_ for r_ in rows if r_["n_moving_seen"] >= g["min_moving"]]
            lag_ok.append(bool(used) and all(abs(r_["dt_s"]) <= g["timing_s"] and r_["median_err_px"] <= g["track_px"] for r_ in used))
    checks = {
        "arm_success_all_seeds": all(tr["success"] for tr in trials),
        "steps_on_log_time": all(len(tr["steps"]) == len(fs.LOG_STEPS) and tr["workpiece_motion"]["outside_steps"] == 0
                                 and all(abs(s_["duration_s"] - s_["log_duration_s"]) <= g["timing_s"] and abs(s_["start_s"] - s_["log_start_s"]) <= g["timing_s"] for s_ in tr["steps"])
                                 and abs(tr["dtau_min"] - DT) <= g["dt_s"] and abs(tr["dtau_max"] - DT) <= g["dt_s"] for tr in trials),
        "render_matches_sim_time": all(lag_ok),
        "spare_rests_on_collider": all((tr["spare"]["fell_mm"] > 20 or not tr["spare"]["dropped_this_trial"]) and abs(tr["spare"]["final_err_mm"]) <= g["rest_mm"]
                                       and tr["spare"]["min_err_after_settle_mm"] >= -g["sink_mm"] and tr["spare"]["slide_mm"] <= g["slide_mm"]
                                       and tr["spare"]["tilt_deg"] <= g["tilt_deg"] for tr in trials),
        "composite_all_views": all(x["splat_mean"] > 10 and x["inside_changed"] >= g["inside_changed_min"]
                                   and x["outside_changed"] <= g["outside_changed_max"] for x in c.values())}
    vid_ok = all(v_["frames"] == v_["written"] and v_["ffmpeg_rc"] == 0 and abs(v_["fps"] - FPS) < 1e-6 for tr in trials for v_ in tr["video"].values())
    info.update({"trials": trials, "checks": {k: bool(v) for k, v in checks.items()}, "gates": g,
                 "smoke_ok": bool(all(c_["splat_mean"] > 10 for c_ in c.values()) and all(tr["black_frames"] == 0 for tr in trials) and vid_ok)})
    json.dump(info, open(os.path.join(out, "c42_isaac.json"), "w"), indent=1, default=float)
    print("[isaac_c42]", json.dumps(info["checks"]), "smoke_ok", info["smoke_ok"], flush=True)
    app.close()


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif sys.argv[1:2] == ["--preview"]:
        preview(*sys.argv[2:6])
    elif sys.argv[1:2] == ["--score"]:
        score(*sys.argv[2:5])
    else:
        run(*sys.argv[1:8])
