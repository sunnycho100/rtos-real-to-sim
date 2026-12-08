"""Physics-only proxy for LIBERO sim cost: stock Menagerie Panda scene, 25 mj_step per control step
(500 Hz physics, 20 Hz control as robosuite/LIBERO). No rendering. Usage: mujoco_ctrl_step_time.py SCENE_XML"""
import sys, time, mujoco
m = mujoco.MjModel.from_xml_path(sys.argv[1]); d = mujoco.MjData(m)
m.opt.timestep = 0.002
for _ in range(200): mujoco.mj_step(m, d)
n = 400; t = time.perf_counter()
for _ in range(n):
    for _ in range(25): mujoco.mj_step(m, d)
dt = (time.perf_counter() - t) / n
print({"scene": sys.argv[1], "ngeom": m.ngeom, "ms_per_control_step": round(dt * 1e3, 3)})
