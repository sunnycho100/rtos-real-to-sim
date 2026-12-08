"""Success predicates for T2 lift_box (docs/architecture-v2.md section 4.2). Sealed with sim/manip/tasks/lift_box.json.

lift_box(task, ticks, hold, ctx) -> {predicate: bool}
  ticks  every control tick of the episode: t, box_pos (xyz), box_quat (wxyz)
  hold   the control ticks of the final hold window: t, box_pos, box_vel, box_quat, suction_on, tool_pos, others_disp
  ctx    target_xy, table_top_z and box_start_z in the world frame
A trial succeeds only if every predicate is True.
"""
import numpy as np


def tilt_deg(q):
    w, x, y, z = q
    return float(np.degrees(np.arccos(np.clip(1 - 2 * (x * x + y * y), -1.0, 1.0))))  # box z axis against world z


def lift_box(task, ticks, hold, ctx):
    s = task["success"]
    if not hold:
        return {"hold_window": False}
    up = [k["box_pos"][2] >= ctx["box_start_z"] + s["lift_min_height_m"] and tilt_deg(k["box_quat"]) < s["max_tilt_deg"]
          for k in ticks]
    longest, start = 0.0, None
    for k, ok in zip(ticks, up):
        if ok:
            start = k["t"] if start is None else start
            longest = max(longest, k["t"] - start)
        else:
            start = None
    box = np.array([k["box_pos"] for k in hold])
    vel = np.array([k["box_vel"] for k in hold])
    tool = np.array([k["tool_pos"] for k in hold])
    rest_z = ctx["table_top_z"] + task["objects"]["box"]["size_m"][2] / 2
    top = box + [0, 0, task["objects"]["box"]["size_m"][2] / 2]
    others = [d for k in hold for d in k["others_disp"]]
    return {
        "hold_window": hold[-1]["t"] - hold[0]["t"] >= s["hold_s"] - 0.05,
        "lifted": longest >= s["lift_hold_s"] - 1e-6,
        "on_target": bool((np.linalg.norm(box[:, :2] - ctx["target_xy"], axis=1) <= s["box_xy_to_target_max_m"]).all()),
        "resting": bool((np.abs(box[:, 2] - rest_z) <= s["box_resting_z_tol_m"]).all()
                        and (np.linalg.norm(vel, axis=1) <= s["box_resting_max_speed_m_s"]).all()
                        and all(tilt_deg(k["box_quat"]) < s["max_tilt_deg"] for k in hold)),
        "released": bool(not any(k["suction_on"] for k in hold)
                         and (np.linalg.norm(tool - top, axis=1) >= s["tool_min_dist_from_box_top_m"]).all()),
        "others_still": bool(max(others, default=0.0) <= s["others_max_displacement_m"]),
        "within_time": hold[-1]["t"] <= task["time_limit_s"] + 1e-6,
    }


if __name__ == "__main__":
    import json, os
    task = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks", "lift_box.json")))
    ctx = {"target_xy": np.array([0.3, 0.2]), "table_top_z": 0.75, "box_start_z": 0.825}
    flat = [1.0, 0.0, 0.0, 0.0]
    tipped = [np.cos(np.radians(10)), np.sin(np.radians(10)), 0.0, 0.0]  # 20 degrees about x
    lift = lambda t, z, q=flat: {"t": t, "box_pos": [0.0, 0.0, z], "box_quat": q}
    ticks = [lift(i / 60, 0.825) for i in range(60)] + [lift(1 + i / 60, 1.05) for i in range(150)] + \
            [lift(3.5 + i / 60, 0.825) for i in range(60)]
    held = lambda t, **kw: {"t": t, "box_pos": [0.32, 0.2, 0.825], "box_vel": [0, 0, 0], "box_quat": flat,
                            "suction_on": False, "tool_pos": [0.32, 0.2, 1.0], "others_disp": [], **kw}
    hold = [held(10 + i / 60) for i in range(61)]
    assert all(lift_box(task, ticks, hold, ctx).values()), lift_box(task, ticks, hold, ctx)
    short = [lift(i / 60, 1.05) for i in range(100)]  # 1.65 s up
    assert not lift_box(task, short, hold, ctx)["lifted"]
    tilted = [lift(i / 60, 1.05, tipped) for i in range(150)]
    assert not lift_box(task, tilted, hold, ctx)["lifted"]
    assert not lift_box(task, ticks, hold[:-1] + [held(11, box_pos=[0.45, 0.2, 0.825])], ctx)["on_target"]
    assert not lift_box(task, ticks, hold[:-1] + [held(11, suction_on=True)], ctx)["released"]
    assert not lift_box(task, ticks, hold[:-1] + [held(11, tool_pos=[0.32, 0.2, 0.92])], ctx)["released"]
    assert not lift_box(task, ticks, hold[:-1] + [held(11, box_quat=tipped)], ctx)["resting"]
    assert not lift_box(task, ticks, [held(29.5 + i / 60) for i in range(61)], ctx)["within_time"]
    assert not lift_box(task, ticks, [], ctx)["hold_window"]
    print("ok")
