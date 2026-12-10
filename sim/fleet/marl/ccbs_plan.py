"""Published continuous-time MAPF solver (CCBS, Andreychuk et al., IJCAI 2019 and AIJ 2022, github.com/PathPlanning/
Continuous-CBS, MIT) as the path planner for the N-robot point-mass delivery sim (nsim.py).

CCBS plans moves and waits of any duration on a roadmap, so unlike the grid bridge of lacam_plan.py it needs no cells and
no step time. What it cannot express, and this bridge fixes (declared before any card runs):
- One speed and one radius for every agent. Speed: the roadmap is in metres and CCBS moves at 1 m per time unit, so a time
  unit is 1 / SPEED s with SPEED = 0.6 m/s (the h1's top speed; the go2 keeps that speed, which costs time on the seeds
  where it sets the pace). Radius: AGENT_SIZE = 0.375 m, so two robots are kept at least 0.75 m apart, the 0.65 m contact
  threshold plus the 0.10 m margin of card 48's CBS.
- Roadmap: a 1 m lattice over the stations and starts (margin 3 m) with edges up to 2.3 m, the five stations joined to each
  other and to every lattice node within 2.3 m, plus, at every replan, one node at each robot's exact position joined to
  the nodes within 2.3 m. All of it is open floor, so any straight segment is allowed; CCBS checks every pair of moves.
- Goals: one CCBS call per replan plans every robot from where it is to the node of its current stop. A robot loading or
  unloading, or with no task, is an agent whose start and goal are its own position (it stays; the others plan around it).
  If the stop is held by another robot's stationary position, the goal is the lattice node nearest to it that is at least
  HOLD_CLEAR (0.8 m) from every stationary robot.
- Replanning: whenever any robot's (task, stop) changes; between those events robots follow the last plan in real time.
  A call that fails (time limit TL s, or a crash) leaves the robots holding, is counted and is retried on the next tick, up to MAX_RETRY times in a trial.
  Planned separation is 2 * AGENT_SIZE = 0.75 m; a robot that starts a replan inside another's clearance may only move away, so the
  closest centres seen in dev runs were 0.707 m, 0.057 m above the 0.65 m contact.
"""
import math
import os
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import numpy as np

SPEED, AGENT_SIZE, TL, REACH_EDGE, LATTICE, HOLD_CLEAR, MAX_RETRY = 0.6, 0.375, 10, 2.3, 1.0, 0.8, 5
BIN = os.environ.get("CCBS_BIN", os.path.expanduser("~/jobs/rtos/fleet/third_party/Continuous-CBS/build/CCBS"))
CONFIG = f"""<?xml version="1.0" ?>
<root><algorithm><use_cardinal>true</use_cardinal><use_disjoint_splitting>true</use_disjoint_splitting><hlh_type>2</hlh_type>
<connectedness>3</connectedness><focal_weight>1.0</focal_weight><agent_size>{AGENT_SIZE}</agent_size><timelimit>{TL}</timelimit>
<precision>0.0000001</precision></algorithm></root>"""


def lattice(stations, starts):
    pts = np.vstack([np.asarray(stations, float), np.asarray(starts, float)])
    lo, hi = np.floor(pts.min(0) - 3), np.ceil(pts.max(0) + 3)
    return [(x, y) for x in np.arange(lo[0], hi[0] + 1e-9, LATTICE) for y in np.arange(lo[1], hi[1] + 1e-9, LATTICE)]


def write_graph(path, nodes, edges):
    r = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<graphml xmlns="http://graphml.graphdrawing.org/xmlns"><key id="key0" for="node" attr.name="coords" attr.type="string" />',
         '<key id="key1" for="edge" attr.name="weight" attr.type="double" />',
         '<graph id="G" edgedefault="directed" parse.nodeids="free" parse.edgeids="canonical" parse.order="nodesfirst">']
    r += [f'<node id="n{i}"><data key="key0">{x:.5f},{y:.5f}</data></node>' for i, (x, y) in enumerate(nodes)]
    r += [f'<edge id="e{k}" source="n{a}" target="n{b}"><data key="key1">{math.dist(nodes[a], nodes[b]):.5f}</data></edge>' for k, (a, b) in enumerate(edges)]
    path_w = open(path, "w")
    path_w.write("\n".join(r + ["</graph></graphml>"]))
    path_w.close()


def seg_dist(p, a, b):
    a, b, p = np.asarray(a, float), np.asarray(b, float), np.asarray(p, float)
    d = b - a
    f = 0.0 if float(d @ d) == 0 else min(max(float((p - a) @ d) / float(d @ d), 0.0), 1.0)
    return float(np.linalg.norm(p - (a + f * d)))


def plan(base_nodes, station_ids, starts, goals, tl=TL, held=()):
    """CCBS from each start point to each goal point (both are node indices into base_nodes, or new points added here).
    starts, goals: lists of (x, y). held: points of stationary robots; roadmap edges that pass closer than 2 * AGENT_SIZE
    to one (or closer than their nearer end, for a robot that starts inside it) are dropped, so no agent routes through them (CCBS gives a zero-length path no collision check). Returns per agent a list of (t0, t1, p0, p1) in time units, or None."""
    nodes = list(base_nodes)
    nb = len(nodes)
    near = lambda p: [i for i in range(nb) if 0 < math.dist(nodes[i], p) <= REACH_EDGE]  # noqa: E731
    edges = [(a, b) for a in range(nb) for b in range(nb) if a != b and (math.dist(nodes[a], nodes[b]) <= REACH_EDGE or (a in station_ids and b in station_ids))]
    sid, gid = [], []
    for p, store in [(p, sid) for p in starts] + [(p, gid) for p in goals]:
        hit = [i for i in range(len(nodes)) if math.dist(nodes[i], p) < 1e-6]
        if hit:
            store.append(hit[0])
            continue
        nodes.append(tuple(p))
        k = len(nodes) - 1
        for i in near(p):
            edges += [(k, i), (i, k)]
        store.append(k)
    # an edge may not pass closer to a stationary robot than 2 * AGENT_SIZE, or than the robot's own start already is (a robot that
    # starts inside the clearance may only move away)
    def clear(h, a, b):
        ends = [nodes[k] for k in (a, b) if k >= nb]  # a node added for a robot's position
        need = min([2 * AGENT_SIZE] + [0.999 * math.dist(h, e) for e in ends])
        return seg_dist(h, nodes[a], nodes[b]) >= need
    edges = [(a, b) for a, b in edges if all(clear(h, a, b) for h in held)]
    with tempfile.TemporaryDirectory() as d:
        write_graph(os.path.join(d, "r.xml"), nodes, edges)
        open(os.path.join(d, "c.xml"), "w").write(CONFIG.replace(f"<timelimit>{TL}</timelimit>", f"<timelimit>{tl}</timelimit>"))
        open(os.path.join(d, "t.xml"), "w").write('<?xml version="1.0" ?><root>' + "".join(f'<agent start_id="{s}" goal_id="{g}"/>' for s, g in zip(sid, gid)) + "</root>")
        if subprocess.run([BIN, "r.xml", "t.xml", "c.xml"], cwd=d, capture_output=True).returncode != 0 or not os.path.exists(os.path.join(d, "t_log.xml")):
            return None  # a crash counts as a failed plan
        root = ET.parse(os.path.join(d, "t_log.xml")).getroot()
    log = root.find("log")
    if log is None or log.find("summary") is None:
        return None
    out = []
    for k, ag in enumerate(log.findall("agent")):
        path = ag.find("path")
        if path is None:
            return None
        t, secs = 0.0, []
        for s in path.findall("section"):
            dur = float(s.get("duration"))
            secs.append((t, t + dur, (float(s.get("start_i")), float(s.get("start_j"))), (float(s.get("goal_i")), float(s.get("goal_j")))))
            t += dur
        out.append(secs or [(0.0, 0.0, nodes[sid[k]], nodes[sid[k]])])  # start == goal: CCBS gives no section, the agent stays
    return out


def at(secs, u):
    """Position at plan time u (time units); the last position after the plan ends."""
    for t0, t1, p0, p1 in secs:
        if u <= t1:
            f = 0.0 if t1 <= t0 else (u - t0) / (t1 - t0)
            return np.array([p0[0] + f * (p1[0] - p0[0]), p0[1] + f * (p1[1] - p0[1])])
    return np.array(secs[-1][3])


class Controller:
    """nsim policy: CCBS paths on the roadmap, followed in real time and replanned when any robot's stop changes."""

    def __init__(self, sim, stations):
        self.sim, self.fail, self.replans = sim, 0, 0
        st = [tuple(map(float, s)) for s in stations]
        self.base = lattice(st, [tuple(p) for p in sim.pos]) + st
        self.station_ids = set(range(len(self.base) - len(st), len(self.base)))
        self.key, self.paths, self.t_plan = None, None, 0.0

    def _goals(self):
        """(agents, starts, goals, held points). Robots at their stop (loading or unloading) are held; robots with a task
        move to their stop (or a clear node nearby if it is taken); idle robots stay unless they sit within HOLD_CLEAR of
        another robot's goal, when they move to the nearest clear node."""
        sim = self.sim
        free = self.base[:len(self.base) - len(self.station_ids)]
        at_stop = [i for i in range(sim.n) if sim.task[i] >= 0 and float(np.linalg.norm(sim.target(i) - sim.pos[i])) < 0.35]
        movers = [i for i in range(sim.n) if sim.task[i] >= 0 and i not in at_stop]
        idle = [i for i in range(sim.n) if sim.task[i] < 0]
        held, agents, starts, goals = [tuple(sim.pos[i]) for i in at_stop], [], [], []
        for i in movers:
            g = tuple(sim.target(i))
            taken = held + goals
            if any(math.dist(g, q) < HOLD_CLEAR for q in taken):  # the stop is occupied or already another robot's goal: wait nearby
                g = min([p for p in free if all(math.dist(p, q) >= HOLD_CLEAR for q in taken)], key=lambda p: (math.dist(p, g), p))
            agents.append(i), starts.append(tuple(sim.pos[i])), goals.append(g)
        for i in idle:
            here = tuple(sim.pos[i])
            if any(math.dist(here, q) < HOLD_CLEAR for q in held + goals):
                taken = held + goals
                g = min([p for p in free if all(math.dist(p, q) >= HOLD_CLEAR for q in taken)], key=lambda p: (math.dist(p, here), p))
                agents.append(i), starts.append(here), goals.append(g)
            else:
                held.append(here)
        return agents, starts, goals, held

    def __call__(self, sim):
        key = tuple((sim.task[i], sim.stop[i]) for i in range(sim.n))
        if key != self.key:
            self.key = key
            self.replans += 1
            agents, starts, goals, held = self._goals()
            res = plan(self.base, self.station_ids, starts, goals, held=held) if agents else []
            self.t_plan = sim.t
            self.paths = None
            if res is None:
                self.fail += 1
                if self.fail <= MAX_RETRY:
                    self.key = None  # try again on the next tick
            else:
                self.paths = {i: r for i, r in zip(agents, res)}
        u = (sim.t + 0.2 - self.t_plan) * SPEED
        want = [at(self.paths[i], u) if self.paths and i in self.paths else sim.pos[i] for i in range(sim.n)]
        return np.array([(want[i] - sim.pos[i]) / (sim.vmax[i] * 0.2) for i in range(sim.n)])
