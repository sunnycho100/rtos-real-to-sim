"""Scripted Franka Panda for T1 pick_place_cube: the skills from sim/vla_sim.py with a yaw-matched grasp.

No model in the loop. `pick_place(robot, cube, target_xy, rest_z)` runs open, approach, descend, close,
lift, carry, descend, open, retreat.
"""
import math
import os
import sys

import mujoco
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from vla_sim import Panda  # noqa: E402


def yaw_of(quat):
    w, x, y, z = quat
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


class ScriptedPanda(Panda):
    def __init__(self, m, d, on_tick=None):
        super().__init__(m, d)
        self.home_down = self.down.copy()
        self.on_tick = on_tick  # called every 8 physics steps (the control tick), in place of the viewer sync

    def sync(self, sim_dt):
        if self.on_tick:
            self.on_tick()

    def set_yaw(self, yaw):
        """Point the hand down, rotated by yaw about world z from the home orientation."""
        qz = np.array([math.cos(yaw / 2), 0, 0, math.sin(yaw / 2)])
        mujoco.mju_mulQuat(self.down, qz, self.home_down)


def pick_place(robot, cube, target_xy, rest_z):
    p = robot.pos(cube)
    # the cube looks the same every 90 degrees, so turn the hand by the cube yaw wrapped to [-45, 45] degrees
    yaw = (yaw_of(robot.d.body(cube).xquat) + math.pi / 4) % (math.pi / 2) - math.pi / 4
    robot.set_yaw(yaw)
    robot.gripper(True)
    robot.go(p + [0, 0, 0.12])
    robot.go(p + [0, 0, 0.005], 0.8)
    robot.gripper(False)
    robot.go(p + [0, 0, 0.15], 0.8)
    x, y = target_xy
    robot.go([x, y, rest_z + 0.12])
    robot.go([x, y, rest_z + 0.005], 0.8)
    robot.gripper(True)
    robot.go([x, y, rest_z + 0.15], 0.6)
