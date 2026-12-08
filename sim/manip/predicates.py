"""Success predicates for the manipulation tasks (docs/architecture-v2.md section 4.2). Sealed with the task files.

pick_place_cube(task, ticks, ctx) -> {predicate: bool}
  task      sim/manip/tasks/pick_place_cube.json
  ticks     the control ticks of the final hold window, each a dict:
            t, cube_pos (xyz), cube_vel (xyz), finger_width, tip_pos (xyz), others_disp (list of metres)
  ctx       target_xy and table_top_z in the world frame
A trial succeeds only if every predicate is True.
"""
import numpy as np


def pick_place_cube(task, ticks, ctx):
    s = task["success"]
    if not ticks:
        return {"hold_window": False}
    cube = np.array([k["cube_pos"] for k in ticks])
    vel = np.array([k["cube_vel"] for k in ticks])
    tip = np.array([k["tip_pos"] for k in ticks])
    rest_z = ctx["table_top_z"] + task["objects"]["cube"]["size_m"] / 2
    others = [d for k in ticks for d in k["others_disp"]]
    return {
        "hold_window": ticks[-1]["t"] - ticks[0]["t"] >= s["hold_s"] - 0.05,
        "in_zone": bool((np.linalg.norm(cube[:, :2] - ctx["target_xy"], axis=1) <= s["cube_xy_to_target_max_m"]).all()),
        "resting": bool((np.abs(cube[:, 2] - rest_z) <= s["cube_resting_z_tol_m"]).all()
                        and (np.linalg.norm(vel, axis=1) <= s["cube_resting_max_speed_m_s"]).all()),
        "released": bool(all(k["finger_width"] >= s["gripper_open_min_width_m"] for k in ticks)
                         and (np.linalg.norm(tip - cube, axis=1) >= s["fingertip_min_dist_from_cube_m"]).all()),
        "others_still": bool(max(others, default=0.0) <= s["others_max_displacement_m"]),
        "within_time": ticks[-1]["t"] <= task["time_limit_s"] + 1e-6,
    }


if __name__ == "__main__":
    import json, os
    task = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks", "pick_place_cube.json")))
    ctx = {"target_xy": np.array([0.5, 0.1]), "table_top_z": 0.75}
    tick = lambda t, **kw: {"t": t, "cube_pos": [0.51, 0.1, 0.775], "cube_vel": [0, 0, 0], "finger_width": 0.08,
                            "tip_pos": [0.51, 0.1, 0.9], "others_disp": [], **kw}
    good = [tick(10 + i / 60) for i in range(61)]
    assert all(pick_place_cube(task, good, ctx).values()), pick_place_cube(task, good, ctx)
    assert not pick_place_cube(task, good[:30], ctx)["hold_window"]
    assert not pick_place_cube(task, good[:-1] + [tick(11, cube_pos=[0.6, 0.1, 0.775])], ctx)["in_zone"]
    assert not pick_place_cube(task, good[:-1] + [tick(11, finger_width=0.05)], ctx)["released"]
    assert not pick_place_cube(task, good[:-1] + [tick(11, tip_pos=[0.51, 0.1, 0.8])], ctx)["released"]
    assert not pick_place_cube(task, good[:-1] + [tick(11, cube_pos=[0.51, 0.1, 0.80])], ctx)["resting"]
    assert not pick_place_cube(task, good[:-1] + [tick(11, others_disp=[0.03])], ctx)["others_still"]
    assert not pick_place_cube(task, [tick(19.5 + i / 60) for i in range(61)], ctx)["within_time"]
    print("ok")
