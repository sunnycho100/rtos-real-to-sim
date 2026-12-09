"""Conflict-based search for the two-agent delivery task in the point-mass abstraction (delivery_env.py).

Each agent follows straight legs at top speed (dock, then drop-off, per task) with optional waits before a leg and an
optional sidestep waypoint; the dock hold is 3 s and the drop hold 1 s, counted as the env counts them (steps that start
and end within REACH of the stop). Low level: Dijkstra over (leg, step) for one agent that avoids windows of the other
agent's current path; high level: CBS over the first swept contact (closest approach inside a 0.2 s step below 0.65 m),
branching on which agent avoids the other. The plan is verified conflict-free before it is returned.
  assign "given": tasks go to the robots as the scripted rule gave them (isolates path planning);
  assign "joint": every split of the six tasks between the two robots is planned and the best makespan kept (a brute-force
  stand-in for searching assignment and conflicts together).
This is a window-constraint adaptation of CBS, not the VAMP-MR or Omega-CBSA implementation.
"""
import heapq
import itertools
import math

import numpy as np

from delivery_env import CONTACT, DOCK2, DT, LAYOUT, REACH, STARTS, TASK_DROPS, VMAX

MARGIN = 0.02
WINDOW = 12  # steps of the other agent's path an agent must avoid around a conflict, each side
MAX_WAIT = 80
HOLD = {"dock": 15, "drop": 5}  # 3 s and 1 s of steps inside reach
DOCK = np.array(LAYOUT["dock"][:2])
TWO_DOCK = False  # export --two-dock: odd tasks load at DOCK2
VM = list(VMAX)  # per-robot top speeds and radii (nrobot_export sets them for 3 robots)
RADII = [0.3, 0.35]
MAX_NODES = 300  # high-level nodes before CBS gives up on a split
DROPS = [np.array(p[:2]) for p in LAYOUT["drops"]]


def leg(p, q, step, via=None):
    """Positions after each step moving from p through via to q, stopping within REACH - 0.05 of q."""
    pts, cur = [], np.array(p, float)
    goals = ([np.asarray(via, float)] if via is not None else []) + [np.asarray(q, float)]
    for gi, goal in enumerate(goals):
        last = gi == len(goals) - 1
        stop_at = (REACH - 0.05) if last else 0.0
        while True:
            d = goal - cur
            dist = float(np.linalg.norm(d))
            if dist <= stop_at + 1e-9:
                break
            cur = cur + d / dist * min(step, dist - stop_at)
            pts.append(cur.copy())
    return pts


def swept_min(a0, a1, b0, b1):
    r0, dr = a0 - b0, (a1 - a0) - (b1 - b0)
    d2 = float(dr @ dr)
    u = 0.0 if d2 < 1e-12 else min(1.0, max(0.0, -float(r0 @ dr) / d2))
    return float(np.linalg.norm(r0 + u * dr))


def at(traj, k):
    return traj[min(k, len(traj) - 1)]


def plan_agent(i, start, tasks, avoid):
    """Cheapest timed path for agent i through its tasks avoiding the windows in avoid (list of (k0, k1, other traj))."""
    step = VM[i] * DT
    stops = []
    for k in tasks:
        stops += [(np.array(DOCK2) if TWO_DOCK and k % 2 else DOCK, "dock"), (DROPS[TASK_DROPS[k]], "drop")]

    def ok(traj_seg, t0):  # avoid windows are (k0, k1, other trajectory, contact distance)  # traj_seg[0] is the position at step t0; check each step against the windows
        for s in range(len(traj_seg) - 1):
            k = t0 + s
            for (k0, k1, o, c) in avoid:
                if k0 <= k <= k1 and swept_min(traj_seg[s], traj_seg[s + 1], at(o, k), at(o, k + 1)) < c + MARGIN:
                    return False
        return True

    start = np.array(start, float)
    best = {(0, 0): (0, [start], None)}  # (leg index, step) -> (cost, traj so far)
    heap = [(0, 0, 0)]
    seen = set()
    while heap:
        t, li, _ = heapq.heappop(heap)
        if (li, t) in seen:
            continue
        seen.add((li, t))
        traj = best[(li, t)][1]
        if li == len(stops):
            return traj
        cur = traj[-1]
        q, kind = stops[li]
        # wait one step, or start the leg now (straight, or around via a sidestep)
        if t < MAX_WAIT * (li + 1) + 400:
            seg = [cur, cur]
            if (li, t + 1) not in seen and ok(seg, t):
                if (li, t + 1) not in best or best[(li, t + 1)][0] > t + 1:
                    best[(li, t + 1)] = (t + 1, traj + [cur.copy()], None)
                    heapq.heappush(heap, (t + 1, li, 1))
        vias = [None]
        mid, dvec = (cur + q) / 2, q - cur
        n = float(np.linalg.norm(dvec))
        if n > 1.0:
            perp = np.array([-dvec[1], dvec[0]]) / n
            vias += [mid + perp * 0.9, mid - perp * 0.9]
        for via in vias:
            pts = leg(cur, q, step, via)
            hold = [pts[-1] if pts else cur] * HOLD[kind]
            seg = [cur] + pts + hold
            if not ok(seg, t):
                continue
            t2 = t + len(seg) - 1
            if (li + 1, t2) not in best or best[(li + 1, t2)][0] > t2:
                best[(li + 1, t2)] = (t2, traj + seg[1:], None)
                heapq.heappush(heap, (t2, li + 1, 0))
    return None


def first_conflict(trajs):
    """(step, i, j) of the first swept contact between any two robots, or None."""
    n = max(len(t) for t in trajs)
    for k in range(n):
        for i in range(len(trajs)):
            for j in range(i + 1, len(trajs)):
                if swept_min(at(trajs[i], k), at(trajs[i], k + 1), at(trajs[j], k), at(trajs[j], k + 1)) < RADII[i] + RADII[j] + MARGIN:
                    return k, i, j
    return None


def cbs(starts, queues, max_nodes=None):
    max_nodes = max_nodes or MAX_NODES
    m = len(starts)
    cons = [[] for _ in range(m)]
    trajs = [plan_agent(i, starts[i], queues[i], cons[i]) for i in range(m)]
    if None in trajs:
        return None
    cost = lambda tr: (max(len(t) for t in tr), sum(len(t) for t in tr))  # noqa: E731
    heap, cnt = [(cost(trajs), 0, cons, trajs)], 1
    while heap and cnt < max_nodes:
        c, _, cs, tr = heapq.heappop(heap)
        hit = first_conflict(tr)
        if hit is None:
            return tr
        k, a_, b_ = hit
        for i, o in ((a_, b_), (b_, a_)):
            ncs = [list(x) for x in cs]
            ncs[i].append((max(0, k - WINDOW), k + WINDOW, tr[o], RADII[i] + RADII[o]))
            ntr = list(tr)
            ntr[i] = plan_agent(i, starts[i], queues[i], ncs[i])
            if ntr[i] is not None:
                heapq.heappush(heap, (cost(ntr), cnt, ncs, ntr))
                cnt += 1
    return None


def plan(starts, queues=None, assign="given", n_tasks=6, n_samples=None, seed=0):
    """Returns (trajs, queues): per-agent list of positions per 0.2 s step, and the task queues used.
    joint: every split of the tasks over the robots (each does its tasks in index order) for two robots; for more
    robots, or when n_samples is set, the given queues plus n_samples seeded random splits."""
    starts = [np.asarray(x, float) for x in starts]
    m = len(starts)
    if assign == "given":
        tr = cbs(starts, queues)
        return (tr, queues) if tr else (None, queues)
    if m == 2 and n_samples is None:
        splits = [[[k for k in range(n_tasks) if (mask >> k) & 1], [k for k in range(n_tasks) if not (mask >> k) & 1]]
                  for mask in range(2 ** n_tasks)]
    else:
        rng = np.random.default_rng(seed)
        splits = [queues] if queues else []
        for _ in range(n_samples or 200):
            owner = rng.integers(0, m, n_tasks)
            splits.append([[k for k in range(n_tasks) if owner[k] == i] for i in range(m)])
    best = None
    for q in splits:
        tr = cbs(starts, q, max_nodes=60)
        if tr is None:
            continue
        key = (max(len(t) for t in tr), sum(len(t) for t in tr))
        if best is None or key < best[0]:
            best = (key, tr, q)
    return (best[1], best[2]) if best else (None, None)


def policy(trajs):
    """policy(env, obs) for delivery_env.rollout: step each robot to its planned position."""
    import torch

    def act(env, obs):
        k = int(round(float(env.t[0]) / DT))
        out = {}
        for i, name in enumerate(env.possible_agents):
            nxt = torch.tensor(at(trajs[i], k + 1), dtype=torch.float32)
            out[name] = ((nxt - env.pos[0, i]) / (VM[i] * DT)).clamp(-1, 1).unsqueeze(0)
        return out
    return act
