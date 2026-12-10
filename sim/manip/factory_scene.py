"""Smart Factory pick and place (log case WF_111_0) as a Franka task: scene, pose noise, plans and the plan check.

  python factory_scene.py plans OUT_DIR SEEDS        # OUT_DIR/{scripted,neon}/seed_NN.json; Neon runs here, on the laptop
  python factory_scene.py --self-check

Layout: minilab's replay of WF_111_0 (sim/logsim/smartfactory/out/replay3d_states.json on div/minilab, shop floor 1,
top-down metres, x right, z down). The workpiece's rack slot, the belt end where the vacuum gripper picks it and the
oven tray where it drops it are moved so their circumcentre is the robot base and scaled by SCALE, so all three sit
0.5 m from the base; the belt end lies on +x. Box sizes and heights are assumed (the log has none at this scale).
The robot never sees this file's numbers except through the plan: isaac_factory.py executes plan JSON only.
Gemini Neon runs through ~/.local/bin/gem with the user's own login; this script never reads or writes its key.
"""
import json
import math
import os
import subprocess
import sys
import tempfile
import time

import numpy as np

LOG_POINTS = {"warehouse_slot": (0.1968, 0.5954), "belt_end": (0.4922, 0.3767), "oven_tray": (0.1817, 0.1808)}
LOG_STEPS = [  # main event log, case WF_111_0 (2022-02-26), both complete with state success
    {"name": "Unload from High-Bay Warehouse", "service": "/hbw/unload", "resource": "hbw_1", "duration_s": 48.334},
    {"name": "Transport to Oven", "service": "/vgr/pick_up_and_transport", "resource": "vgr_1",
     "from": "hbw_1_pos", "to": "ov_1_pos", "duration_s": 34.772}]
RADIUS = 0.5  # metres from the base to each station after scaling
BOX = {"warehouse_slot": {"size": [0.12, 0.12, 0.20], "rgba": [0.35, 0.45, 0.65, 1],
                          "about": "hbw_1 rack slot 1, the workpiece starts on it"},
       "belt_end": {"size": [0.12, 0.12, 0.08], "rgba": [0.25, 0.25, 0.25, 1],
                    "about": "hbw_1 output belt end, logged as hbw_1_pos, where the vacuum gripper picks up"},
       "oven_tray": {"size": [0.14, 0.14, 0.12], "rgba": [0.9, 0.55, 0.15, 1], "about": "ov_1 oven tray, logged as ov_1_pos"}}
WP = 0.05          # workpiece cube edge (the Fischertechnik part is about 3 cm; the task cube is kept for the Franka grasp)
NOISE_XY = 0.02    # uniform +- on every box centre and on the workpiece within its slot
NOISE_YAW = 0.3    # workpiece yaw, uniform +- rad
REACH = (0.25, 0.80, 0.0, 0.6)  # plan check: horizontal radius from the base and TCP height, metres
SKILLS = ("move_to", "grasp", "place")
MAX_SKILLS = 12


def _layout():
    pts = {k: np.array([x, -z]) for k, (x, z) in LOG_POINTS.items()}  # top-down photo to x right, y up
    A, B, C = pts.values()
    d = 2 * (A[0] * (B[1] - C[1]) + B[0] * (C[1] - A[1]) + C[0] * (A[1] - B[1]))
    u = np.array([(A @ A) * (B[1] - C[1]) + (B @ B) * (C[1] - A[1]) + (C @ C) * (A[1] - B[1]),
                  (A @ A) * (C[0] - B[0]) + (B @ B) * (A[0] - C[0]) + (C @ C) * (B[0] - A[0])]) / d
    r_log = float(np.linalg.norm(A - u))
    rot = -math.atan2(*(pts["belt_end"] - u)[::-1])
    R = np.array([[math.cos(rot), -math.sin(rot)], [math.sin(rot), math.cos(rot)]])
    return RADIUS / r_log, {k: R @ (p - u) * RADIUS / r_log for k, p in pts.items()}


SCALE, NOMINAL_XY = _layout()


def sample(seed):
    """Per-trial scene: box top centres, box yaws (facing the base) and the workpiece pose. Same draws on laptop and CHTC."""
    r = np.random.default_rng(seed)
    boxes = {}
    for k in ("warehouse_slot", "belt_end", "oven_tray"):
        xy = NOMINAL_XY[k] + r.uniform(-NOISE_XY, NOISE_XY, 2)
        boxes[k] = {"top_centre": [round(float(xy[0]), 4), round(float(xy[1]), 4), BOX[k]["size"][2]],
                    "yaw_rad": round(math.atan2(xy[1], xy[0]), 4), "size": BOX[k]["size"]}
    s = boxes["warehouse_slot"]["top_centre"]
    wxy = np.array(s[:2]) + r.uniform(-NOISE_XY, NOISE_XY, 2)
    wp = {"centre": [round(float(wxy[0]), 4), round(float(wxy[1]), 4), round(s[2] + WP / 2, 4)],
          "yaw_rad": round(float(r.uniform(-NOISE_YAW, NOISE_YAW)), 4), "size": WP}
    return {"seed": seed, "boxes": boxes, "workpiece": wp}


def scripted_plan(scene):
    """The baseline planner: one fixed template filled from the same pose list Neon gets."""
    b, w = scene["boxes"], scene["workpiece"]
    hover = max(v["top_centre"][2] for v in b.values()) + WP + 0.15
    on = lambda k, dz=0.0: [*b[k]["top_centre"][:2], round(b[k]["top_centre"][2] + WP / 2 + dz, 4)]
    up = lambda p: [p[0], p[1], round(hover, 4)]
    legs = [(w["centre"], on("belt_end")), (on("belt_end"), on("oven_tray"))]
    return {"steps": [{"log_step": s["name"], "skills": [
        {"skill": "move_to", "target": up(src)}, {"skill": "grasp", "target": src},
        {"skill": "move_to", "target": up(dst)}, {"skill": "place", "target": dst}]}
        for s, (src, dst) in zip(LOG_STEPS, legs)]}


def inside_box(t, scene):
    """True if point t lies inside a box, or less than half the workpiece above its top over its footprint."""
    for b in scene["boxes"].values():
        x, y, top = b["top_centre"]
        c, s_ = math.cos(-b["yaw_rad"]), math.sin(-b["yaw_rad"])
        u, v = c * (t[0] - x) - s_ * (t[1] - y), s_ * (t[0] - x) + c * (t[1] - y)
        if abs(u) <= b["size"][0] / 2 and abs(v) <= b["size"][1] / 2 and t[2] < top + WP / 2 - 0.005:
            return True
    return False


def check_plan(plan, scene):
    """Plan validity: (ok, reasons). Two steps named as the log steps in order, each a list of known skills with
    3-number targets within reach and outside every box, one grasp then one place per step (a hand-off on the belt
    end), at most MAX_SKILLS per step, gripper empty at the end."""
    why = []
    if not isinstance(plan, dict) or not isinstance(plan.get("steps"), list) or \
            not all(isinstance(s, dict) and isinstance(s.get("skills"), list) for s in plan["steps"]):
        return False, ["no steps list of skill lists"]
    if [s.get("log_step") for s in plan["steps"]] != [s["name"] for s in LOG_STEPS]:
        why.append("steps do not match the two log steps in order")
    for i, s in enumerate(plan["steps"]):
        if len(s["skills"]) > MAX_SKILLS:
            why.append(f"step {i + 1} has {len(s['skills'])} skills")
        acts = []
        for k in s["skills"]:
            t = k.get("target") if isinstance(k, dict) else None
            if not isinstance(k, dict) or k.get("skill") not in SKILLS:
                why.append(f"unknown skill {k.get('skill') if isinstance(k, dict) else k!r}")
                continue
            if not (isinstance(t, list) and len(t) == 3 and all(type(v) in (int, float) for v in t)):
                why.append(f"{k['skill']} target is not 3 numbers")
                continue
            r = math.hypot(t[0], t[1])
            if not (REACH[0] <= r <= REACH[1] and REACH[2] <= t[2] <= REACH[3]):
                why.append(f"{k['skill']} target {t} out of reach (r {r:.3f} m)")
            if inside_box(t, scene):
                why.append(f"{k['skill']} target {t} inside a box")
            if k["skill"] != "move_to":
                acts.append(k["skill"])
        if acts != ["grasp", "place"]:
            why.append(f"step {i + 1} does {acts or 'no grasp or place'}, not one grasp then one place")
    return not why, why


def neon_prompt(scene):
    objs = {k: {"about": BOX[k]["about"], "top_centre_m": v["top_centre"], "size_m": v["size"]} for k, v in scene["boxes"].items()}
    objs["workpiece"] = {"about": "the part to move, a cube", "centre_m": scene["workpiece"]["centre"], "size_m": WP}
    return f"""You plan a robot arm task. Answer with one JSON object only, no prose.

A real factory logged these two steps for one workpiece (case WF_111_0):
{json.dumps(LOG_STEPS, indent=1)}

The unload brings the workpiece out of the rack to the warehouse output, hbw_1_pos (the belt end), where the
transport step picks it up and drops it on the oven tray. One Franka arm now does both steps: it puts the
workpiece down on the belt end in the first step and picks it up again in the second. Robot base at (0, 0, 0), z up, metres. The gripper points straight down; positions
are the fingertip centre. The arm reaches targets 0.25 to 0.80 m from the base horizontally and 0.0 to 0.6 m high.
Scene (top_centre_m is the centre of a box's top face):
{json.dumps(objs, indent=1)}

Skills (a skill's target is [x, y, z]):
- move_to: fingertip swings around the base to target (its distance from the base, angle about the base and height
  change together, at a steady rate); gripper unchanged.
- grasp: fingertip moves straight from where it is down to target (the object's centre), closes, returns to where it was.
- place: fingertip moves straight from where it is down to target (where the held object's centre should end up),
  opens, returns to where it was.
The gripper fingers open 0.08 m wide. The arm starts above the base, about 0.3 m in front of it and 0.5 m high.
Plan both log steps in order, keeping the arm and the held part clear of every box while moving. Output format:
{{"steps": [{{"log_step": "<log step name>", "skills": [{{"skill": "move_to", "target": [x, y, z]}}, ...]}}, ...]}}"""


def neon_plan(scene, timeout=300):
    """Ask Gemini Neon for a plan. Returns (plan or None, raw stdout, seconds, rc). stderr is dropped, never stored."""
    ws, t0 = tempfile.mkdtemp(), time.time()
    try:
        p = subprocess.run([os.path.expanduser("~/.local/bin/gem"), "-m", "gemini-4-neon", "-p", neon_prompt(scene)],
                           cwd=ws, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
        raw, rc = p.stdout, p.returncode
    except subprocess.TimeoutExpired:
        raw, rc = "", -9
    finally:
        os.rmdir(ws) if not os.listdir(ws) else None
    i, j = raw.find("{"), raw.rfind("}")
    try:
        plan = json.loads(raw[i:j + 1]) if i >= 0 else None
    except json.JSONDecodeError:
        plan = None
    return plan, raw, round(time.time() - t0, 1), rc


def write_plans(out, seeds):
    lo, hi = map(int, seeds.split("-"))
    for arm in ("scripted", "neon"):
        os.makedirs(os.path.join(out, arm), exist_ok=True)
    for seed in range(lo, hi + 1):
        scene = sample(seed)
        for arm in ("scripted", "neon"):
            path = os.path.join(out, arm, f"seed_{seed:02d}.json")
            if os.path.exists(path):
                continue
            if arm == "scripted":
                plan, raw, sec, rc = scripted_plan(scene), None, 0.0, 0
            else:
                plan, raw, sec, rc = neon_plan(scene)
            ok, why = check_plan(plan, scene)
            json.dump({"seed": seed, "arm": arm, "scene": scene, "plan": plan, "valid": ok, "reasons": why,
                       "parsed": plan is not None, "planner_s": sec, "rc": rc, "raw": raw}, open(path, "w"), indent=1)
            print(f"seed {seed} {arm}: {'valid' if ok else 'INVALID ' + '; '.join(why)} {sec} s", flush=True)


def self_check():
    d = [round(float(np.linalg.norm(v)), 6) for v in NOMINAL_XY.values()]
    assert all(abs(x - RADIUS) < 1e-6 for x in d) and abs(NOMINAL_XY["belt_end"][1]) < 1e-9, (d, NOMINAL_XY)
    assert sample(3) == sample(3) and sample(3) != sample(4)
    for seed in range(50):
        ok, why = check_plan(scripted_plan(sample(seed)), sample(seed))
        assert ok, (seed, why)
    p = scripted_plan(sample(0))
    p["steps"][0]["skills"][0]["skill"] = "teleport"
    assert not check_plan(p, sample(0))[0]
    p = scripted_plan(sample(0))
    p["steps"][1]["skills"][3]["target"] = [1.2, 0.0, 0.1]
    assert any("out of reach" in w for w in check_plan(p, sample(0))[1])
    p = scripted_plan(sample(0))
    p["steps"][0]["skills"].pop(1)  # no grasp in step 1
    assert any("not one grasp then one place" in w for w in check_plan(p, sample(0))[1])
    p = scripted_plan(sample(0))
    p["steps"][0]["skills"][3]["target"][2] = 0.05  # place inside the belt-end box
    assert any("inside a box" in w for w in check_plan(p, sample(0))[1])
    p = scripted_plan(sample(0))
    p["steps"][0]["skills"][1]["target"][0] = True
    assert any("not 3 numbers" in w for w in check_plan(p, sample(0))[1])
    assert check_plan(None, sample(0))[0] is False and check_plan({"steps": [1]}, sample(0))[0] is False
    print(f"ok scale {SCALE:.3f}", {k: [round(float(x), 4) for x in v] for k, v in NOMINAL_XY.items()})


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-check"]:
        self_check()
    elif sys.argv[1:2] == ["plans"]:
        write_plans(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
