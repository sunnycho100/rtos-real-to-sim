"""Published MAPF solver (LaCAM3, Okumura, AAMAS-24, github.com/Kei18/lacam3, MIT) as the path planner for the N-robot
point-mass delivery sim (nsim.py).

The sim is continuous, the solver is grid MAPF, so the bridge is declared and fixed here, before any card runs:
- Grid: square cells of CELL = 1.00 m. Two robots moving at once, one into the cell the other leaves at a right angle, come
  within CELL / sqrt(2) = 0.71 m, which clears the largest sum of two body radii (go2 + go2, 0.70 m), so a plan with no
  shared cell and no swap executes without contact. (A first try with 0.70 m cells touched in exactly that corner case.)
  The grid origin is the offset that puts every station within 0.31 m of a cell centre (a search over offsets; the sim's
  reach is 0.35 m, the sealed 0.5 m).
- Motion: one cell per MAPF step, a step is STEP_TICKS = 9 sim ticks (1.8 s), so the slowest robot (h1, 0.6 m/s) needs
  0.56 m/s. Moves are 4-connected; a robot that has not left a cell holds it.
- Goals: a robot's goal cell is the cell of its current stop (dock or drop). A robot loading or unloading is not an agent:
  its cell is an obstacle for the others until its stop changes. If the goal cell is held by such a robot, the goal is the
  nearest free cell. An idle robot is an agent with its own cell as goal.
- Replanning: LaCAM3 (default LaCAM*, time limit TL s) runs from the current cells whenever the set of goals or obstacles
  changes; between those events the robots follow the last plan. A plan that fails leaves the robots holding.
"""
import math
import os
import subprocess
import tempfile

import numpy as np

CELL, STEP_TICKS, TL = 1.00, 9, 0.3
BIN = os.environ.get("LACAM3_BIN", os.path.expanduser("~/jobs/rtos/fleet/third_party/lacam3/build/main"))
MARGIN_CELLS = 4


def best_offset(points, cell=CELL, n=141):
    """Grid offset (ox, oy) minimising the largest distance from a station to its nearest cell centre."""
    pts, best, bo = np.asarray(points, float), 9.0, (0.0, 0.0)
    for ox in np.linspace(0, cell, n):
        for oy in np.linspace(0, cell, n):
            q = pts - [ox, oy]
            m = float(np.max(np.hypot(*(q - np.round(q / cell) * cell).T)))
            if m < best:
                best, bo = m, (float(ox), float(oy))
    return bo, best


class Grid:
    def __init__(self, stations, starts):
        (self.ox, self.oy), self.snap_max = best_offset(stations)
        pts = np.vstack([np.asarray(stations, float), np.asarray(starts, float)])
        ij = np.round((pts - [self.ox, self.oy]) / CELL).astype(int)
        self.i0, self.j0 = int(ij[:, 0].min()) - MARGIN_CELLS, int(ij[:, 1].min()) - MARGIN_CELLS
        self.w, self.h = int(ij[:, 0].max()) + MARGIN_CELLS - self.i0 + 1, int(ij[:, 1].max()) + MARGIN_CELLS - self.j0 + 1

    def cell(self, p):
        i, j = np.round((np.asarray(p, float) - [self.ox, self.oy]) / CELL).astype(int)
        return int(i) - self.i0, int(j) - self.j0

    def centre(self, c):
        return np.array([self.ox + (c[0] + self.i0) * CELL, self.oy + (c[1] + self.j0) * CELL])

    def free_near(self, c, taken):
        """The free in-bounds cell nearest to c by Manhattan distance (ties: fewer diagonal steps, then by index)."""
        best = None
        for di in range(-6, 7):
            for dj in range(-6, 7):
                n = (c[0] + di, c[1] + dj)
                if n in taken or not (0 <= n[0] < self.w and 0 <= n[1] < self.h):
                    continue
                key = (abs(di) + abs(dj), abs(di) * abs(dj), n)
                if best is None or key < best[0]:
                    best = (key, n)
        return best[1] if best else c


def solve(grid, starts, goals, blocked, tl=TL):
    """LaCAM3 on the grid: list of configurations (one cell per agent), or None. blocked: cells no agent may enter."""
    with tempfile.TemporaryDirectory() as d:
        rows = [["@" if (i, j) in blocked else "." for i in range(grid.w)] for j in range(grid.h)]
        open(os.path.join(d, "m.map"), "w").write(f"type octile\nheight {grid.h}\nwidth {grid.w}\nmap\n" + "\n".join("".join(r) for r in rows) + "\n")
        lines = ["version 1"] + [f"{k}\tm.map\t{grid.w}\t{grid.h}\t{s[0]}\t{s[1]}\t{g[0]}\t{g[1]}\t1" for k, (s, g) in enumerate(zip(starts, goals))]
        open(os.path.join(d, "s.scen"), "w").write("\n".join(lines) + "\n")
        out = os.path.join(d, "out.txt")
        subprocess.run([BIN, "-m", os.path.join(d, "m.map"), "-i", os.path.join(d, "s.scen"), "-N", str(len(starts)), "-t", str(tl), "-s", "0", "--no-multi-thread", "-o", out],
                       check=True, capture_output=True)
        txt = open(out).read().split("solution=\n")
        if len(txt) < 2 or "solved=1" not in txt[0]:
            return None
        conf = []
        for ln in txt[1].strip().splitlines():
            body = ln.split(":", 1)[1]
            conf.append([tuple(int(v) for v in c.strip("()").split(",")) for c in body.rstrip(",").replace("),(", ")|(").split("|")])
        return conf


class Controller:
    """nsim policy: LaCAM3 paths on the declared grid, followed one cell per STEP_TICKS ticks."""

    def __init__(self, sim, grid):
        self.g, self.sim, self.fail, self.replans = grid, sim, 0, 0
        n = sim.n
        taken, self.cell = set(), []
        for i in range(n):  # snap each start to a free cell (the first step walks there)
            c = grid.free_near(grid.cell(sim.pos[i]), taken)
            taken.add(c)
            self.cell.append(c)
        self.cur = [sim.pos[i].copy() for i in range(n)]
        self.nxt = [grid.centre(self.cell[i]) for i in range(n)]
        self.plan, self.ptr, self.sig, self.agents, self.started = None, 0, None, [], False

    def _goals(self):
        """(agents, goal cells, blocked cells) from the sim state at a step boundary."""
        sim, g, n = self.sim, self.g, self.sim.n
        held, agents = {}, []
        for i in range(n):
            tgt_d = float(np.linalg.norm(sim.target(i) - sim.pos[i])) if sim.task[i] >= 0 else math.inf
            if sim.task[i] >= 0 and tgt_d < 0.35:
                held[i] = self.cell[i]
            else:
                agents.append(i)
        blocked = set(held.values())
        goals, taken = {}, set(blocked)
        for i in [i for i in agents if sim.task[i] >= 0] + [i for i in agents if sim.task[i] < 0]:  # tasked first, idle displaced last
            want = g.cell(sim.target(i)) if sim.task[i] >= 0 else self.cell[i]
            goals[i] = want if want not in taken else g.free_near(want, taken)
            taken.add(goals[i])
        return agents, goals, blocked

    def _boundary(self):
        sim = self.sim
        if not self.started:  # the first step only walks each robot from its jittered start to its cell centre
            self.started = True
            return
        self.cur = [self.nxt[i].copy() for i in range(sim.n)]
        agents, goals, blocked = self._goals()
        sig = (tuple(agents), tuple(goals[i] for i in agents), tuple(sorted(blocked)), tuple(self.cell[i] for i in agents) if self.plan is None else None)
        settled = self.plan is not None and all(self.cell[i] == goals[i] for i in agents)
        if sig != self.sig or (self.plan is None and not settled) or (self.ptr >= len(self.plan or []) - 1 and not settled):
            self.replans += 1
            conf = solve(self.g, [self.cell[i] for i in agents], [goals[i] for i in agents], blocked) if agents else None
            self.sig, self.plan, self.ptr, self.agents = sig, conf, 0, agents
            if agents and conf is None:
                self.fail += 1
        if self.plan is not None and self.ptr < len(self.plan) - 1:
            self.ptr += 1
            for k, i in enumerate(self.agents):
                self.cell[i] = self.plan[self.ptr][k]
        for i in range(sim.n):
            self.nxt[i] = self.g.centre(self.cell[i])

    def __call__(self, sim):
        tick = int(round(sim.t / 0.2))
        if tick % STEP_TICKS == 0:
            self._boundary()
        f = (tick % STEP_TICKS + 1) / STEP_TICKS
        want = [self.cur[i] + f * (self.nxt[i] - self.cur[i]) for i in range(sim.n)]
        return np.array([(want[i] - sim.pos[i]) / (sim.vmax[i] * 0.2) for i in range(sim.n)])
