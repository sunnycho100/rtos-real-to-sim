"""UR20 with a suction cup in MuJoCo, and the scripted T2 lift_box skill.

The arm is built from Universal Robots' published DH parameters for the UR20 (d1 0.2363, a2 -0.862, a3 -0.7287,
d4 0.201, d5 0.1593, d6 0.1543 m), so its reach is the real one (1.75 m). Links are capsules with approximate masses
(about 64 kg in all); joints are position servos with gravity compensation, as a UR controller compensates gravity.
Not Universal Robots' meshes and not the Isaac Sim asset. Suction is MuJoCo's adhesion actuator on a 16 x 10 cm vacuum pad.
"""
import math

import mujoco
import numpy as np

DH = [  # (d, a, alpha) per joint, Universal Robots UR20
    (0.2363, 0.0, math.pi / 2), (0.0, -0.862, 0.0), (0.0, -0.7287, 0.0),
    (0.201, 0.0, math.pi / 2), (0.1593, 0.0, -math.pi / 2), (0.1543, 0.0, 0.0)]
MASS = [16.0, 18.0, 10.0, 3.5, 3.5, 2.0]
RADIUS = [0.10, 0.09, 0.07, 0.055, 0.055, 0.05]
FORCE = [800, 800, 400, 120, 120, 120]
HOME = [0.0, -1.0, 1.6, -2.17, -1.571, 0.0]  # elbow up, tool straight down, tip 0.35 m over the table in front (FK checked)
CUP_LEN = 0.05
# robot geoms never collide with each other (each link is a grandchild of the last through a frame body, so MuJoCo's
# parent-child exclusion does not cover the overlapping spheres at the joints), but do collide with the scene (contype 1)
SELF = {"contype": 2, "conaffinity": 1}


def quat_x(a):
    return [math.cos(a / 2), math.sin(a / 2), 0, 0]


def add_ur20(spec, base_pos, base_yaw=math.pi, suction_n=150.0):
    """Add the UR20 to spec.worldbody. base_yaw pi points the arm along +x (DH zero pose extends along -x)."""
    parent = spec.worldbody.add_body(name="ur_base", pos=list(base_pos), quat=[math.cos(base_yaw / 2), 0, 0, math.sin(base_yaw / 2)])
    parent.add_geom(type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[0.11, 0.05, 0], pos=[0, 0, 0.05], rgba=[0.3, 0.3, 0.35, 1],
                    contype=0, conaffinity=0)
    for i, (d, a, alpha) in enumerate(DH):
        b = parent.add_body(name=f"ur_link{i + 1}", gravcomp=1)
        lim = (2 * math.pi if i != 2 else math.pi) * (180 / math.pi if spec.compiler.degree else 1)  # MjSpec angles default to degrees
        b.add_joint(name=f"ur_j{i + 1}", axis=[0, 0, 1], range=[-lim, lim], damping=5.0, armature=0.5)
        end = [a, 0, d]
        r = RADIUS[i]
        b.add_geom(type=mujoco.mjtGeom.mjGEOM_SPHERE, size=[r, 0, 0], rgba=[0.2, 0.45, 0.75, 1], mass=MASS[i] * 0.3, **SELF)
        if np.linalg.norm(end) > 1e-6:
            b.add_geom(type=mujoco.mjtGeom.mjGEOM_CAPSULE, fromto=[0, 0, 0, *end], size=[r * 0.8, 0, 0],
                       rgba=[0.85, 0.85, 0.88, 1], mass=MASS[i] * 0.7, **SELF)
        nxt = b.add_body(name=f"ur_frame{i + 1}", pos=end, quat=quat_x(alpha), gravcomp=1)
        parent = nxt
    cup = parent.add_body(name="cup", pos=[0, 0, 0], gravcomp=1)
    # a 16 x 10 cm vacuum pad: a single small round cup lets the box pivot on it; the pad fits the 20 cm box at any yaw
    cup.add_geom(name="cup", type=mujoco.mjtGeom.mjGEOM_BOX, size=[0.08, 0.05, CUP_LEN / 2], pos=[0, 0, CUP_LEN / 2],
                 rgba=[0.15, 0.15, 0.15, 1], mass=0.5, margin=0.01, gap=0.01, friction=[1.2, 0.005, 0.0001], **SELF)
    for i in range(6):
        kp = FORCE[i] * 25
        spec.add_actuator(name=f"ur_a{i + 1}", target=f"ur_j{i + 1}", trntype=mujoco.mjtTrn.mjTRN_JOINT,
                          gaintype=mujoco.mjtGain.mjGAIN_FIXED, biastype=mujoco.mjtBias.mjBIAS_AFFINE,
                          gainprm=[kp] + [0] * 9, biasprm=[0, -kp, -kp / 10] + [0] * 7,
                          forcelimited=True, forcerange=[-FORCE[i], FORCE[i]])
    spec.add_actuator(name="suction", target="cup", trntype=mujoco.mjtTrn.mjTRN_BODY,
                      gaintype=mujoco.mjtGain.mjGAIN_FIXED, gainprm=[suction_n] + [0] * 9,
                      ctrllimited=True, ctrlrange=[0, 1])


class UR20:
    def __init__(self, m, d, on_tick=None):
        self.m, self.d, self.on_tick = m, d, on_tick
        self.jq = np.array([m.jnt_qposadr[m.joint(f"ur_j{i + 1}").id] for i in range(6)])
        self.jv = np.array([m.jnt_dofadr[m.joint(f"ur_j{i + 1}").id] for i in range(6)])
        self.act = np.array([m.actuator(f"ur_a{i + 1}").id for i in range(6)])
        self.suc = m.actuator("suction").id
        self.cup = m.body("cup").id
        d.qpos[self.jq] = HOME
        d.ctrl[self.act] = HOME
        mujoco.mj_forward(m, d)
        self.down = np.zeros(4)  # cup axis (local z) pointing straight down, local x along world +x
        mujoco.mju_mat2Quat(self.down, np.array([[1, 0, 0], [0, -1, 0], [0, 0, -1]], float).flatten())

    def tip(self, d=None):
        d = d or self.d
        return d.xpos[self.cup] + d.xmat[self.cup].reshape(3, 3)[:, 2] * CUP_LEN

    def step(self, n):
        for i in range(n):
            mujoco.mj_step(self.m, self.d)
            if i % 8 == 0 and self.on_tick:
                self.on_tick()

    def wait(self, seconds):
        self.step(int(seconds / self.m.opt.timestep))

    def ik(self, target):
        d = mujoco.MjData(self.m)
        d.qpos[:] = self.d.qpos
        jp, jr = np.zeros((3, self.m.nv)), np.zeros((3, self.m.nv))
        err = np.ones(6)
        for _ in range(300):
            mujoco.mj_kinematics(self.m, d)
            mujoco.mj_comPos(self.m, d)
            neg, dq, rot = np.zeros(4), np.zeros(4), np.zeros(3)
            mujoco.mju_negQuat(neg, d.xquat[self.cup])
            mujoco.mju_mulQuat(dq, self.down, neg)
            mujoco.mju_quat2Vel(rot, dq, 1)
            err = np.concatenate([np.asarray(target) - self.tip(d), rot])
            if np.linalg.norm(err) < 1e-5:
                break
            mujoco.mj_jac(self.m, d, jp, jr, self.tip(d), self.cup)
            J = np.vstack([jp, jr])[:, self.jv]
            d.qpos[self.jq] += J.T @ np.linalg.solve(J @ J.T + 1e-4 * np.eye(6), err)
        if np.linalg.norm(err[:3]) > 0.005:
            raise ValueError(f"target {np.round(target, 3).tolist()} is out of reach")
        return d.qpos[self.jq].copy()

    def go(self, target, seconds):
        q1, q0 = self.ik(target), self.d.ctrl[self.act].copy()
        steps = max(1, int(seconds / self.m.opt.timestep))
        for i in range(steps):
            self.d.ctrl[self.act] = q0 + (1 - math.cos(math.pi * (i + 1) / steps)) / 2 * (q1 - q0)
            self.step(1)
        self.wait(0.2)

    def suction(self, on):
        self.d.ctrl[self.suc] = 1.0 if on else 0.0
        self.wait(0.5)


def lift_place(robot, box_top, target_xy, rest_top_z, lift_m=0.30, hold_s=2.5, move=1.0):
    """Top-down suction at the box top centre, lift and hold, carry, set down, release, retreat.
    move scales the travel durations (1.0 nominal); the lift hold stays hold_s."""
    p = np.asarray(box_top, float)
    robot.go(p + [0, 0, 0.15], 2.0 * move)
    robot.go(p + [0, 0, -0.003], 1.0 * move)  # cup face just into the top, so adhesion has contacts
    robot.suction(True)
    robot.go(p + [0, 0, lift_m], 1.5 * move)
    robot.wait(hold_s)
    x, y = target_xy
    robot.go([x, y, p[2] + lift_m], 2.0 * move)
    robot.go([x, y, rest_top_z + 0.002], 1.5 * move)
    robot.suction(False)
    robot.go([x, y, rest_top_z + 0.15], 1.0 * move)
