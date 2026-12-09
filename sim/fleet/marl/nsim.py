"""N robots, M docks, K tasks in the point-mass abstraction of delivery_env.py: the same rules (5 Hz velocity actions,
dock owned by the first robot within 0.35 m, 3 s load, 1 s drop, 180 s cap), one episode at a time on numpy, so the
scripted rules and the CBS planner run on layouts the batched two-robot env does not cover (3 robots on 2 docks).

  python sim/fleet/marl/nsim.py     parity check against DeliveryEnv (2 robots, 1 and 2 docks, same end times)

Task rules (alloc): order (next task in the list), nearest (open task whose dock is nearest the free robot), nearest_free
(as nearest, skipping a dock another robot is still heading to unless every one is held); queues fix the assignment.
"""
import math

import numpy as np

DT, T_MAX, REACH = 0.2, 180.0, 0.35
KINDS = {"h1": (0.3, 0.6), "go2": (0.35, 0.8)}  # radius, top speed


class NSim:
    def __init__(self, starts, kinds, docks, task_dock, task_drop, alloc="order", queues=None):
        self.n, self.kinds = len(starts), kinds
        self.r = [KINDS[k][0] for k in kinds]
        self.vmax = np.array([KINDS[k][1] for k in kinds])
        self.pos = np.array(starts, float)
        self.docks, self.task_dock, self.task_drop = np.array(docks, float), list(task_dock), np.array(task_drop, float)
        self.k = len(task_dock)
        self.alloc, self.queues, self.qptr = alloc, queues, [0] * self.n
        self.task = [-1] * self.n
        self.stop, self.dwell = [0] * self.n, [0.0] * self.n
        self.owner = [-1] * len(docks)
        self.open = list(range(self.k))
        self.done, self.t, self.events = 0, 0.0, []
        self._assign()

    def dock_of(self, i):
        return self.task_dock[self.task[i]] if self.task[i] >= 0 else 0

    def _assign(self):
        for a in range(self.n):
            if self.task[a] >= 0:
                continue
            if self.queues is not None:
                if self.qptr[a] >= len(self.queues[a]):
                    continue
                pick = self.queues[a][self.qptr[a]]
                self.qptr[a] += 1
            else:
                if not self.open:
                    continue
                cand = list(self.open)
                if self.alloc in ("nearest", "nearest_free"):
                    if self.alloc == "nearest_free":
                        held = {self.task_dock[self.task[o]] for o in range(self.n) if o != a and self.task[o] >= 0 and self.stop[o] == 0}
                        cand = [k for k in cand if self.task_dock[k] not in held] or cand
                    pick = min(cand, key=lambda k: (float(np.linalg.norm(self.pos[a] - self.docks[self.task_dock[k]])), k))
                else:
                    pick = cand[0]
                self.open.remove(pick)
            self.task[a], self.stop[a], self.dwell[a] = pick, 0, 0.0
            self.events.append((round(self.t, 3), a, pick))

    def target(self, i):
        if self.task[i] < 0:
            return self.pos[i].copy()
        return self.docks[self.task_dock[self.task[i]]] if self.stop[i] == 0 else self.task_drop[self.task[i]]

    def finished(self):
        return self.done >= self.k or self.t >= T_MAX - 1e-6

    def step(self, act):
        tgt0 = [self.target(i) for i in range(self.n)]
        d0 = [float(np.linalg.norm(tgt0[i] - self.pos[i])) for i in range(self.n)]
        a = np.clip(np.asarray(act, float), -1, 1) * self.vmax[:, None]
        sp = np.linalg.norm(a, axis=1, keepdims=True)
        a = np.where(sp > self.vmax[:, None], a / np.maximum(sp, 1e-9) * self.vmax[:, None], a)
        self.pos = self.pos + a * DT
        self.t += DT
        dist = [float(np.linalg.norm(tgt0[i] - self.pos[i])) for i in range(self.n)]
        for i in range(self.n):
            has = self.task[i] >= 0
            at = has and dist[i] < REACH and d0[i] < REACH
            at_dock = at and self.stop[i] == 0
            di = self.dock_of(i)
            for dd in range(len(self.docks)):
                if self.owner[dd] == i and np.linalg.norm(self.pos[i] - self.docks[dd]) > 0.5:
                    self.owner[dd] = -1
            if at_dock and self.owner[di] < 0:
                self.owner[di] = i
            loading = at_dock and self.owner[di] == i
            unloading = at and self.stop[i] == 1
            if loading or unloading:
                self.dwell[i] += DT
            elif has:
                self.dwell[i] = 0.0
            if loading and self.dwell[i] >= 3.0 - 1e-6:
                self.stop[i], self.owner[di], self.dwell[i] = 1, -1, 0.0
            if unloading and self.dwell[i] >= 1.0 - 1e-6:
                self.task[i] = -1
                self.done += 1
        self._assign()


def scripted(sim):
    """The scripted controller of delivery_env.scripted for N robots: head for the stop, wait for a held dock, robot 0
    stops for any robot ahead within 0.8 m, the others sidestep to the right for any robot ahead within 1.2 m."""
    out = np.zeros((sim.n, 2))
    for i in range(sim.n):
        d = sim.target(i) - sim.pos[i]
        dist = float(np.linalg.norm(d))
        u = d / max(dist, 1e-6)
        v = u * min(dist / 0.4, 1.0)
        own = sim.owner[sim.dock_of(i)]
        if sim.task[i] >= 0 and sim.stop[i] == 0 and own >= 0 and own != i and dist < 1.6:
            v = np.zeros(2)
        for j in range(sim.n):
            if j == i:
                continue
            rel = sim.pos[j] - sim.pos[i]
            r = float(np.linalg.norm(rel))
            ahead = float(u @ rel) > 0.3 * r
            if i == 0 and ahead and r < 0.8:
                v = np.zeros(2)
            elif i > 0 and ahead and r < 1.2:
                v = 0.6 * np.array([u[1], -u[0]]) + 0.2 * u
        out[i] = v
    return out


def rollout(sim, policy):
    """(rows per step: list of (t, positions), assign events, info)."""
    frames, min_gap = [(0.0, sim.pos.copy())], math.inf
    while not sim.finished():
        sim.step(policy(sim))
        frames.append((round(sim.t, 3), sim.pos.copy()))
        for i in range(sim.n):
            for j in range(i + 1, sim.n):
                min_gap = min(min_gap, float(np.linalg.norm(sim.pos[i] - sim.pos[j])) - (sim.r[i] + sim.r[j]))
    return frames, [{"t": t, "robot": a, "task": k} for t, a, k in sim.events], \
        {"done": sim.done, "t": round(sim.t, 3), "min_gap_m": round(min_gap, 4)}


def from_scenario(scen, robots, alloc="order", queues=None):
    """NSim for a grid_deliveries scenario file and its sampled robots."""
    st, tasks = scen["stations"], scen["tasks"]
    names = sorted({t["stops"][0] for t in tasks}, key=lambda s: list(st).index(s))
    docks = [st[n][:2] for n in names]
    return NSim([(r["x"], r["y"]) for r in robots], [r["kind"] for r in robots], docks,
                [names.index(t["stops"][0]) for t in tasks], [st[t["stops"][1]][:2] for t in tasks], alloc, queues)


def _parity():
    import json
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    import run_fleet
    import delivery_env as de
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scenarios")
    for name, two, alloc in (("grid_deliveries.json", False, "order"), ("grid_deliveries_2dock.json", True, "order"),
                             ("grid_deliveries_2dock.json", True, "nearest"), ("grid_deliveries_2dock.json", True, "nearest_free")):
        scen = json.load(open(os.path.join(base, name)))
        for seed in range(3):
            robots = run_fleet.sample_robots(scen, seed, 2)
            sim = from_scenario(scen, robots, alloc)
            _, _, info = rollout(sim, scripted)
            _, _, _, ref = de.rollout(lambda env, obs: de.scripted(env), seed, two_dock=two, alloc=alloc)
            assert info["done"] == ref["done"] == 6 and abs(info["t"] - ref["t"]) < 0.25, (name, alloc, seed, info, ref)
    print("ok parity")


if __name__ == "__main__":
    _parity()
