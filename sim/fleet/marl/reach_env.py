"""Pipeline sanity task for the fleet IPPO scaffold: one agent (h1_0, 0.6 m/s, 5 Hz velocity actions, as in
delivery_env) starts anywhere in the delivery grid's box and must reach the dock (within 0.35 m). Reward per step:
progress toward the dock in metres, -0.002, and +1 on arrival (episode ends); 30 s cap. If IPPO with card 20's settings
cannot learn this, the training pipeline is broken (observations, actions, wrapper), not the delivery task.

  python sim/fleet/marl/reach_env.py      self-check (straight-line policy reaches the dock from every start)
"""
import numpy as np
import torch

try:
    import gymnasium
except ImportError:
    gymnasium = None

DOCK, CENTRE = (-6.65, 1.01), (-6.8, 0.7)
BOX = ((-10.5, -3.0), (-3.0, 4.5))  # arena box around the stations (x range, y range)
DT, VMAX, REACH, T_MAX = 0.2, 0.6, 0.35, 30.0


class ReachEnv:
    possible_agents = ["h1_0"]
    agents = possible_agents

    def __init__(self, num_envs=1024, device="cpu", auto_reset=True):
        self.num_envs, self.device, self.auto_reset = num_envs, torch.device(device), auto_reset
        d = self.device
        self.dock, self.centre = torch.tensor(DOCK, device=d), torch.tensor(CENTRE, device=d)
        self.lo = torch.tensor([BOX[0][0], BOX[1][0]], device=d)
        self.hi = torch.tensor([BOX[0][1], BOX[1][1]], device=d)
        self.pos = torch.zeros(num_envs, 2, device=d)
        self.t = torch.zeros(num_envs, dtype=torch.float64, device=d)
        self.gen = torch.Generator(device="cpu")
        if gymnasium:
            self.observation_spaces = {"h1_0": gymnasium.spaces.Box(-np.inf, np.inf, (4,), np.float32)}
            self.action_spaces = {"h1_0": gymnasium.spaces.Box(-1.0, 1.0, (2,), np.float32)}
            self.state_space = gymnasium.spaces.Box(-np.inf, np.inf, (4,), np.float32)

    @property
    def unwrapped(self):
        return self

    def _reset_envs(self, ids):
        u = torch.rand(len(ids), 2, generator=self.gen).to(self.device)
        self.pos[ids] = self.lo + u * (self.hi - self.lo)
        self.t[ids] = 0.0

    def reset(self, seed=None):
        if seed is not None:
            self.gen.manual_seed(int(seed))
        self._reset_envs(torch.arange(self.num_envs, device=self.device))
        return self._obs(), {}

    def _obs(self):
        return {"h1_0": torch.cat([(self.pos - self.centre) / 5, (self.dock - self.pos) / 5], -1)}

    def state(self):
        return self._obs()["h1_0"]

    def step(self, actions):
        d0 = (self.dock - self.pos).norm(dim=-1)
        a = actions["h1_0"].clamp(-1, 1) * VMAX
        sp = a.norm(dim=-1, keepdim=True)
        a = torch.where(sp > VMAX, a / sp.clamp(min=1e-9) * VMAX, a)
        self.pos += a * DT
        self.t += DT
        d1 = (self.dock - self.pos).norm(dim=-1)
        reached = d1 < REACH
        rew = (d0 - d1) - 0.002 + reached.float()
        trunc = (self.t >= T_MAX - 1e-6) & ~reached
        ended = (reached | trunc).nonzero().flatten()
        if len(ended) and self.auto_reset:  # training: finished envs restart at once (Isaac Lab style)
            self._reset_envs(ended)
        return self._obs(), {"h1_0": rew}, {"h1_0": reached}, {"h1_0": trunc}, {"reached": reached}

    def close(self):
        pass


def evaluate(policy, n=200, seed=0):
    """Share of n seeded random starts that reach the dock inside 30 s, and the mean time of those that do."""
    env = ReachEnv(num_envs=n, auto_reset=False)
    obs, _ = env.reset(seed=seed)
    done = torch.zeros(n, dtype=torch.bool)
    t_hit = torch.full((n,), float("nan"))
    for _ in range(int(T_MAX / DT)):
        obs, _, term, trunc, _ = env.step(policy(env, obs))
        new = term["h1_0"] & ~done
        t_hit[new] = env.t[new].float()
        done |= term["h1_0"]
        env.pos[done] = env.dock  # finished envs stay put
    return {"n_starts": n, "reach_rate": round(done.float().mean().item(), 4),
            "mean_time_to_dock_s": round(t_hit[done].mean().item(), 3) if done.any() else None}


def straight(env, obs):
    v = env.dock - env.pos
    return {"h1_0": v / v.norm(dim=-1, keepdim=True).clamp(min=1e-6)}


if __name__ == "__main__":
    r = evaluate(straight)
    assert r["reach_rate"] == 1.0 and 0 < r["mean_time_to_dock_s"] < 12, r  # farthest corner about 6.6 m: 11 s at 0.6 m/s
    lazy = evaluate(lambda env, obs: {"h1_0": torch.zeros(env.num_envs, 2)})
    assert lazy["reach_rate"] < 0.05, lazy  # standing still almost never counts
    e = ReachEnv(num_envs=64)
    e.reset(seed=0)
    for _ in range(400):
        o, rew, te, tr, _ = e.step({"h1_0": torch.rand(64, 2) * 2 - 1})
    assert o["h1_0"].shape == (64, 4) and rew["h1_0"].shape == (64,)
    print("ok", r)
