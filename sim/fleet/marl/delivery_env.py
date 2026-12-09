"""Two-agent delivery on the sealed grid_deliveries layout, as point masses: the abstraction where a scripted fleet
controller and a trained IPPO policy are compared on identical seeds before any legged robot.

  python sim/fleet/marl/delivery_env.py            self-check (scripted policy finishes every seed, no contact)

Batched torch, shaped like an Isaac Lab DirectMARLEnv so skrl's "isaaclab-multi-agent" wrapper takes it: reset(seed),
step({agent: action}) -> obs, rewards, terminated, truncated, extras, with envs that finish resetting themselves.
Agents: h1_0 (radius 0.3 m, top speed 0.6 m/s) and go2_1 (0.35 m, 0.8 m/s), holonomic, action = velocity in [-1, 1]^2
times top speed, 5 Hz. Task rules as run_fleet: six deliveries, each a 3 s load at the one dock (one robot at a time:
the first robot within 0.35 m owns it until it leaves) then a 1 s drop at its drop-off; tasks are handed out in order
(nearest-first, since every task starts at the dock). Episode ends when all six are delivered, or at 180 s.
Reward (shared by the team): +1 per delivery, +0.3 per finished load, -0.5 per step while the two are closer than
0.65 m (their radii, the scorer's contact), -0.002 per step; plus progress_w (default 0.1) times each agent's own
progress toward its next stop in metres.
"""
import math
import os

import numpy as np
import torch

try:
    import gymnasium
except ImportError:  # scripted evaluation does not need it
    gymnasium = None

DOCK2 = (-8.13, 0.81)  # grid_deliveries_2dock: tasks 1, 3, 5 load here, the others at the first dock
LAYOUT = {"dock": (-6.65, 1.01, 3.0), "drops": [(-8.56, -1.76, 1.0), (-9.20, 3.20, 1.0), (-4.42, 1.30, 1.0)]}
TASK_DROPS = [0, 1, 2, 0, 1, 2]  # grid_deliveries tasks: dock then dropA, dropB, dropC, dropA, dropB, dropC
STARTS = [(-4.61, 2.78), (-8.88, 0.72)]  # h1_0 and go2_1, as grid_deliveries robots 0 and 1
RADIUS, VMAX = (0.3, 0.35), (0.6, 0.8)
DT, T_MAX, REACH, CONTACT = 0.2, 180.0, 0.35, 0.65
CENTRE = torch.tensor([-6.8, 0.7])


class DeliveryEnv:
    possible_agents = ["h1_0", "go2_1"]
    agents = possible_agents

    def __init__(self, num_envs=1024, device="cpu", jitter=0.15, progress_w=0.1, swept_contact=False, two_dock=False, alloc="order"):
        self.num_envs, self.device, self.jitter, self.progress_w = num_envs, torch.device(device), jitter, progress_w
        self.swept_contact = swept_contact  # charge the contact penalty on the closest approach inside each step, not the step end
        n, d = num_envs, self.device
        self.two_dock, self.alloc = two_dock, alloc  # two_dock: odd tasks load at DOCK2; alloc: order, nearest (nearest first stop) or nearest_free (skips a held dock)
        self.docks = torch.tensor([LAYOUT["dock"][:2]] + ([DOCK2] if two_dock else []), device=d)
        self.dock = self.docks[0]
        self.task_dock = torch.tensor([k % 2 if two_dock else 0 for k in range(6)], device=d)
        self.drops = torch.tensor([p[:2] for p in LAYOUT["drops"]], device=d)
        self.task_drop = torch.tensor(TASK_DROPS, device=d)
        self.vmax = torch.tensor(VMAX, device=d)
        self.start = torch.tensor(STARTS, device=d)
        self.centre = CENTRE.to(d)
        self.pos = torch.zeros(n, 2, 2, device=d)
        self.task = torch.full((n, 2), -1, dtype=torch.long, device=d)  # task index per agent, -1 none
        self.stop = torch.zeros(n, 2, dtype=torch.long, device=d)        # 0 heading to the dock, 1 to the drop-off
        self.dwell = torch.zeros(n, 2, device=d)
        self.owner = torch.full((n, len(self.docks)), -1, dtype=torch.long, device=d)   # owner of each dock
        self.open = torch.ones(n, 6, dtype=torch.bool, device=d)  # tasks not yet handed out (two-dock rule)
        self.next_task = torch.zeros(n, dtype=torch.long, device=d)
        self.done = torch.zeros(n, dtype=torch.long, device=d)
        self.t = torch.zeros(n, dtype=torch.float64, device=d)  # float32 sums of 0.2 drift past the 180 s cap
        self.queues = None  # evaluation only: fixed task queues per agent (a planner's assignment), else tasks go in order
        self.qptr = [0, 0]
        self.events = []  # (env, t, agent, task) assignments, for the scorer's 'assign' list
        self.gen = torch.Generator(device="cpu")
        if gymnasium:
            box = lambda k: gymnasium.spaces.Box(-np.inf, np.inf, (k,), np.float32)  # noqa: E731
            self.observation_spaces = {a: box(16) for a in self.possible_agents}
            self.action_spaces = {a: gymnasium.spaces.Box(-1.0, 1.0, (2,), np.float32) for a in self.possible_agents}
            self.state_space = box(32)

    @property
    def unwrapped(self):
        return self

    # ---- episode bookkeeping
    def _reset_envs(self, ids, starts=None):
        k = len(ids)
        if starts is None:
            off = (torch.rand(k, 2, 2, generator=self.gen) * 2 - 1) * self.jitter
            self.pos[ids] = self.start + off.to(self.device)
        else:
            self.pos[ids] = starts
        self.task[ids], self.stop[ids], self.dwell[ids] = -1, 0, 0.0
        self.owner[ids], self.next_task[ids], self.done[ids], self.t[ids] = -1, 0, 0, 0.0
        self.open[ids] = True

    def reset(self, seed=None, starts=None):
        if seed is not None:
            self.gen.manual_seed(int(seed))
        self._reset_envs(torch.arange(self.num_envs, device=self.device), starts)
        self._assign()
        return self._obs(), {}

    def _assign(self):
        if self.queues is not None:
            for a in range(2):
                e = 0
                if self.task[e, a] < 0 and self.qptr[a] < len(self.queues[a]):
                    k = self.queues[a][self.qptr[a]]
                    self.qptr[a] += 1
                    self.task[e, a], self.stop[e, a], self.dwell[e, a] = k, 0, 0.0
                    self.events.append((e, round(float(self.t[e]), 3), a, k))
            return
        if self.two_dock:
            for a in range(2):
                e = 0
                if self.num_envs != 1 or self.task[e, a] >= 0 or not self.open[e].any():
                    continue
                o = 1 - a
                held = {int(self.task_dock[self.task[e, o]])} if self.task[e, o] >= 0 and self.stop[e, o] == 0 else set()
                cand = [k for k in range(6) if self.open[e, k]]
                if self.alloc in ("nearest", "nearest_free"):  # as run_fleet: the open task whose first stop is nearest the robot
                    if self.alloc == "nearest_free":  # skip tasks whose dock the other robot holds, unless every one is held
                        cand = [k for k in cand if int(self.task_dock[k]) not in held] or cand
                    pick = min(cand, key=lambda k: (float((self.pos[e, a] - self.docks[self.task_dock[k]]).norm()), k))
                else:  # "order": the next task in the list
                    pick = cand[0]
                self.open[e, pick] = False
                self.task[e, a], self.stop[e, a], self.dwell[e, a] = pick, 0, 0.0
                self.events.append((e, round(float(self.t[e]), 3), a, pick))
            return
        free = (self.task < 0) & (self.next_task.unsqueeze(1) < 6)
        for a in range(2):  # agent 0 first when both are free in the same step
            m = free[:, a] & (self.next_task < 6)
            if m.any():
                self.task[m, a], self.stop[m, a], self.dwell[m, a] = self.next_task[m], 0, 0.0
                if self.num_envs <= 16:  # evaluation runs keep the events for the scorer
                    for e in m.nonzero().flatten().tolist():
                        self.events.append((e, round(float(self.t[e]), 3), a, int(self.next_task[e])))
                self.next_task[m] += 1

    def dock_of(self, i):
        return self.task_dock[self.task[:, i].clamp(min=0)]

    def owner_at(self, i):
        """Owner of the dock agent i's current task loads at (dock 0 when it has none)."""
        return self.owner.gather(1, self.dock_of(i).unsqueeze(1)).squeeze(1)

    def target(self):
        has = self.task >= 0
        drop = self.drops[self.task_drop[self.task.clamp(min=0)]]
        dock = self.docks[self.task_dock[self.task.clamp(min=0)]]  # (n, 2, 2): the dock of each agent's task
        tgt = torch.where((self.stop == 0).unsqueeze(-1), dock, drop)
        return torch.where(has.unsqueeze(-1), tgt, self.pos)  # idle agents target where they stand

    def _obs(self):
        tgt, out = self.target(), {}
        for a, name in enumerate(self.possible_agents):
            o = 1 - a
            phase = torch.stack([(self.task[:, a] < 0), (self.task[:, a] >= 0) & (self.stop[:, a] == 0),
                                 (self.task[:, a] >= 0) & (self.stop[:, a] == 1)], -1).float()
            ow = self.owner_at(a)
            own = torch.stack([(ow == a), (ow == o), (ow < 0)], -1).float()
            out[name] = torch.cat([(self.pos[:, a] - self.centre) / 5, (tgt[:, a] - self.pos[:, a]) / 5, phase,
                                   (self.dwell[:, a] / 3).unsqueeze(-1), (self.pos[:, o] - self.pos[:, a]) / 5,
                                   (tgt[:, o] - self.pos[:, o]) / 5, own, ((6 - self.done) / 6).unsqueeze(-1)], -1)
        return out

    def state(self):
        o = self._obs()
        return torch.cat([o[a] for a in self.possible_agents], -1)

    # ---- dynamics
    def step(self, actions):
        tgt0 = self.target()
        d0 = (tgt0 - self.pos).norm(dim=-1)
        a = torch.stack([actions[n] for n in self.possible_agents], 1).clamp(-1, 1) * self.vmax.view(1, 2, 1)
        speed = a.norm(dim=-1, keepdim=True)
        a = torch.where(speed > self.vmax.view(1, 2, 1), a / speed.clamp(min=1e-9) * self.vmax.view(1, 2, 1), a)
        pos0 = self.pos.clone()
        self.pos += a * DT
        self.t += DT
        rew = torch.zeros(self.num_envs, device=self.device)
        dist = (tgt0 - self.pos).norm(dim=-1)
        for i in range(2):
            has = self.task[:, i] >= 0
            at = has & (dist[:, i] < REACH) & (d0[:, i] < REACH)  # the whole step inside reach counts as dwell time
            at_dock = at & (self.stop[:, i] == 0)
            # the dock: the first agent within reach owns it; an owner that walks off lets go
            di = self.dock_of(i)
            for dd in range(len(self.docks)):
                self.owner[:, dd] = torch.where((self.owner[:, dd] == i) & ((self.pos[:, i] - self.docks[dd]).norm(dim=-1) > 0.5), -1, self.owner[:, dd])
                take = at_dock & (di == dd) & (self.owner[:, dd] < 0)
                self.owner[:, dd] = torch.where(take, i, self.owner[:, dd])
            loading = at_dock & (self.owner_at(i) == i)
            unloading = at & (self.stop[:, i] == 1)
            self.dwell[:, i] = torch.where(loading | unloading, self.dwell[:, i] + DT,
                                           torch.where(has, torch.zeros_like(self.dwell[:, i]), self.dwell[:, i]))
            loaded = loading & (self.dwell[:, i] >= 3.0 - 1e-6)
            self.stop[:, i] = torch.where(loaded, 1, self.stop[:, i])
            for dd in range(len(self.docks)):
                self.owner[:, dd] = torch.where(loaded & (di == dd), -1, self.owner[:, dd])
            self.dwell[:, i] = torch.where(loaded, 0.0, self.dwell[:, i])
            delivered = unloading & (self.dwell[:, i] >= 1.0 - 1e-6)
            self.task[:, i] = torch.where(delivered, -1, self.task[:, i])
            self.done += delivered.long()
            rew += 0.3 * loaded.float() + 1.0 * delivered.float()
        sep = (self.pos[:, 0] - self.pos[:, 1]).norm(dim=-1)
        close = sep
        if self.swept_contact:  # the discs move in straight lines inside a step: closest approach of the relative segment
            r0, r1 = pos0[:, 0] - pos0[:, 1], self.pos[:, 0] - self.pos[:, 1]
            dr = r1 - r0
            u = (-(r0 * dr).sum(-1) / (dr * dr).sum(-1).clamp(min=1e-12)).clamp(0, 1)
            close = (r0 + u.unsqueeze(-1) * dr).norm(dim=-1)
        rew += -0.5 * (close < CONTACT).float() - 0.002
        self._assign()
        progress = d0 - (tgt0 - self.pos).norm(dim=-1)  # toward the stop held at the start of the step
        terminated = self.done >= 6
        truncated = (self.t >= T_MAX - 1e-6) & ~terminated
        rewards = {n: rew + self.progress_w * progress[:, k].clamp(-1, 1) for k, n in enumerate(self.possible_agents)}
        extras = {"sep": sep, "done_tasks": self.done.clone(), "t": self.t.clone(), "terminated": terminated.clone()}
        ended = (terminated | truncated).nonzero().flatten()
        obs_before = None
        if len(ended) and self.num_envs > 16:  # training: finished envs restart at once (Isaac Lab style)
            self._reset_envs(ended)
            self._assign()
        obs = self._obs()
        term = {n: terminated for n in self.possible_agents}
        trunc = {n: truncated for n in self.possible_agents}
        return obs, rewards, term, trunc, extras

    def close(self):
        pass


def scripted(env):
    """Scripted nearest-first in this abstraction: head straight for the next stop at top speed; wait in place for a
    dock the other agent owns; the go2 (lower priority) steps right around the h1 when they meet within 1.2 m ahead,
    the h1 stops if the go2 is within 0.8 m ahead. Returns the action dict."""
    tgt = env.target()
    out = {}
    for i, name in enumerate(env.possible_agents):
        o = 1 - i
        d = tgt[:, i] - env.pos[:, i]
        dist = d.norm(dim=-1, keepdim=True)
        u = d / dist.clamp(min=1e-6)
        v = u * (dist / 0.4).clamp(max=1.0)  # slow down inside 0.4 m of the stop
        waiting = (env.task[:, i] >= 0) & (env.stop[:, i] == 0) & (env.owner_at(i) == o) & (dist.squeeze(-1) < 1.6)
        v = torch.where(waiting.unsqueeze(-1), torch.zeros_like(v), v)
        rel = env.pos[:, o] - env.pos[:, i]
        r = rel.norm(dim=-1, keepdim=True)
        ahead = (u * rel).sum(-1, keepdim=True) > 0.3 * r
        if i == 1:  # give way: sidestep to the right of the direction of travel
            right = torch.stack([u[:, 1], -u[:, 0]], -1)
            meet = ahead & (r < 1.2)
            v = torch.where(meet, 0.6 * right + 0.2 * u, v)
        else:
            v = torch.where(ahead & (r < 0.8), torch.zeros_like(v), v)
        out[name] = v
    return out


def sample_starts(seed, jitter=0.15):
    """The same start jitter as run_fleet.sample_robots for robots 0 and 1 (positions only)."""
    r = np.random.default_rng(seed)
    out = []
    for (x, y) in STARTS:
        dx, dy = r.uniform(-jitter, jitter, 2)
        r.uniform(-10, 10)  # run_fleet draws a yaw jitter next; keep the stream aligned
        out.append((x + dx, y + dy))
    return torch.tensor(out, dtype=torch.float32)


def rollout(policy, seed, device="cpu", queues=None, two_dock=False, alloc="order"):
    """One seeded episode: (rows for a traj CSV, assign events, frames' sim times, info)."""
    env = DeliveryEnv(num_envs=1, device=device, two_dock=two_dock, alloc=alloc)
    env.queues = queues
    obs, _ = env.reset(starts=sample_starts(seed).to(device))
    rows, frame_t = [], []
    min_sep = math.inf
    while True:
        for i, name in enumerate(env.possible_agents):
            x, y = env.pos[0, i].tolist()
            rows.append((round(float(env.t[0]), 3), name, x, y, 0.4 if i else 1.0, 1.0, 0.0, 0.0, 0.0))
        frame_t.append(round(float(env.t[0]), 3))
        act = policy(env, obs)
        obs, _, term, trunc, ex = env.step(act)
        min_sep = min(min_sep, float(ex["sep"][0]))
        if bool(term["h1_0"][0]) or bool(trunc["h1_0"][0]):
            for i, name in enumerate(env.possible_agents):
                x, y = env.pos[0, i].tolist()
                rows.append((round(float(env.t[0]), 3), name, x, y, 0.4 if i else 1.0, 1.0, 0.0, 0.0, 0.0))
            frame_t.append(round(float(env.t[0]), 3))
            return rows, [{"t": t, "robot": a, "task": k} for _, t, a, k in env.events], frame_t, \
                {"done": int(ex["done_tasks"][0]), "t": float(ex["t"][0]), "min_sep": min_sep}


def _selfcheck():
    for s in range(10):
        rows, ev, ft, info = rollout(lambda env, obs: scripted(env), s)
        print(s, info)
        assert info["done"] == 6 and info["min_sep"] >= CONTACT, (s, info)
        assert len(ev) == 6 and sorted(e["task"] for e in ev) == list(range(6)), ev
    env = DeliveryEnv(num_envs=64)
    obs, _ = env.reset(seed=0)
    for _ in range(1000):  # random actions: shapes hold and finished envs restart
        obs, rew, term, trunc, ex = env.step({a: torch.rand(64, 2) * 2 - 1 for a in env.possible_agents})
    assert obs["h1_0"].shape == (64, 16) and env.state().shape == (64, 32) and rew["go2_1"].shape == (64,)
    print("ok", info)


if __name__ == "__main__":
    _selfcheck()
