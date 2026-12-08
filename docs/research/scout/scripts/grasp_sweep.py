"""Hand-only Panda grasp-and-lift sweep in MuJoCo (CPU, seconds).
Usage: python grasp_sweep.py PATH_TO_menagerie/franka_emika_panda
The hand hangs on a stiff vertical slide joint (no arm), fingers down, a 4 cm cube on the floor.
Close with ctrl=0, lift 0.15 m, hold. Success = cube still within 2 cm of the hand after the hold."""
import sys, os, mujoco, numpy as np
P = sys.argv[1]
TCP = 0.1034
def run(mass, fric, kp_scale, size=0.02, condim=3, ctrl_close=0.0):
    spec = mujoco.MjSpec.from_file(os.path.join(P, "hand.xml"))
    hand = spec.body("hand"); hand.quat = [0, 1, 0, 0]; hand.pos = [0, 0, TCP + size]
    j = hand.add_joint(name="lift", type=mujoco.mjtJoint.mjJNT_SLIDE, axis=[0, 0, -1], damping=300)
    spec.worldbody.add_geom(type=mujoco.mjtGeom.mjGEOM_PLANE, size=[1, 1, .1])
    b = spec.worldbody.add_body(name="obj", pos=[0, 0, size]); b.add_freejoint()
    b.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, size=[size] * 3, mass=mass, friction=[fric, .005, .0001], condim=condim)
    spec.add_actuator(name="lift", target="lift", trntype=mujoco.mjtTrn.mjTRN_JOINT, biastype=mujoco.mjtBias.mjBIAS_AFFINE,
                      gainprm=[1e4] + [0] * 9, biasprm=[0, -1e4, 0] + [0] * 7)
    m = spec.compile(); d = mujoco.MjData(m)
    a = m.actuator("actuator8").id; al = m.actuator("lift").id
    m.actuator_biasprm[a, 1] *= kp_scale
    z0 = TCP + size; d.ctrl[a] = 255; d.ctrl[al] = 0
    mujoco.mj_forward(m, d)
    def step(t):
        for _ in range(int(t / m.opt.timestep)): mujoco.mj_step(m, d)
    step(0.3); d.ctrl[a] = ctrl_close; step(1.0)
    fn = 0.0
    for i in range(int(0.3 / m.opt.timestep)):  # normal force on the cube from the fingers, during squeeze
        mujoco.mj_step(m, d)
    for c in range(d.ncon):
        f = np.zeros(6); mujoco.mj_contactForce(m, d, c, f)
        g = d.contact[c]; names = {m.geom(g.geom1).bodyid.item(), m.geom(g.geom2).bodyid.item()}
        if m.body("obj").id in names and (m.body("left_finger").id in names or m.body("right_finger").id in names): fn += f[0]
    for i in range(300): d.ctrl[al] = 0.15 * (i + 1) / 300; step(0.004)
    step(1.0)
    rel = d.qpos[m.joint("lift").qposadr[0]] - 0  # slide
    obj_z = d.xpos[m.body("obj").id][2]; hand_z = d.xpos[m.body("hand").id][2]
    if os.environ.get("DBG"): print("dbg", round(obj_z, 3), round(hand_z, 3), round(rel, 3))
    return fn, abs((hand_z - TCP) - obj_z) < 0.02 and obj_z > size + 0.1
print("variant, mass_kg -> finger normal force N (sum), held")
for name, fric, kp in [("stock mu=1.0", 1.0, 1), ("stock mu=1.5", 1.5, 1), ("kp x10 mu=1.0", 1.0, 10), ("kp x30 mu=1.0", 1.0, 30)]:
    row = []
    for mass in [0.05, 0.1, 0.25, 0.5, 1.0]:
        fn, ok = run(mass, fric, kp); row.append(f"{mass}: {fn:5.1f}N {'HELD' if ok else 'drop'}")
    print(f"{name:15s} | " + " | ".join(row))
