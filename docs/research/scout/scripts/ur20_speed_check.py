"""Peak commanded joint speed of the scripted T2 lift (cosine blend: peak = pi/2 * dq / T) against the UR20 datasheet
limits (base, shoulder 120, elbow 150, wrists 210 deg/s). Kinematic only: no stepping, no rendering.
  python ur20_speed_check.py   (needs mujoco; run with the repo's sim/manip on the path)"""
import math, os, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
sys.path.insert(0, ROOT + "/sim/manip"); sys.path.insert(0, ROOT + "/sim/manip/controllers")
import json, mujoco
import run_lift
from controllers.scripted_ur20 import UR20, lift_place
LIM = np.array([120, 120, 150, 210, 210, 210.0])
task = json.load(open(ROOT + "/sim/manip/tasks/lift_box.json"))

class Dry(UR20):
    def go(self, target, seconds):
        q1 = self.ik(target); q0 = self.d.qpos[self.jq].copy()
        self.peak = np.maximum(self.peak, np.degrees(np.abs(q1 - q0)) * math.pi / 2 / seconds)
        self.d.qpos[self.jq] = q1
        mujoco.mj_forward(self.m, self.d)
    def wait(self, s): pass
    def suction(self, on): pass

for move in (1.0, 0.4):
    worst = np.zeros(6)
    for seed in range(20):
        bxy, yaw, txy = run_lift.sample(task, seed)
        m, d, origin = run_lift.build(task, bxy, yaw, txy)
        r = Dry(m, d); r.peak = np.zeros(6)
        top = origin + [*bxy, task["objects"]["box"]["size_m"][2]]
        lift_place(r, top, origin[:2] + txy, origin[2] + task["objects"]["box"]["size_m"][2], move=move)
        worst = np.maximum(worst, r.peak)
    print(f"move {move}: worst peak deg/s per joint {np.round(worst,1).tolist()}  vs limit {LIM.tolist()}  ratio {np.round(worst/LIM,2).tolist()}")
