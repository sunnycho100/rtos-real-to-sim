"""Hungarian and CBBA allocators on the two-dock job (2 robots, H1 + Go2), run in the scout kinematic model next to nearest_free.
Both give fixed per-robot queues (a CBBA bundle path / Hungarian rounds), run through the same Fleet controller as enum_opt_2dock.py.
CBBA code: keep9oing/consensus-based-bundle-algorithm (MIT, cbba_keep9oing/LICENSE), used unmodified; task = point at its first stop.
Run: ~/jobs/rtos/venvs/decim/bin/python hungarian_cbba_2dock.py   (cwd = this directory; writes hungarian_cbba_2dock.json)"""
import sys, json, os, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "cbba_keep9oing"))
FLEET = os.path.expanduser('~/jobs/rtos/fleet/marl/repo/sim/fleet'); sys.path.insert(0, FLEET)
import numpy as np, run_fleet as rf, contention_model as c
from scipy.optimize import linear_sum_assignment
from CBBA import CBBA_agent
TWO = json.load(open(os.path.join(c.ROOT, "sim/fleet/scenarios/grid_deliveries_2dock.json")))
c.S.clear(); c.S.update(TWO); rf.VMAX["h1"], rf.VMAX["go2"] = 0.62, 0.65
_c = rf.command; rf.command = lambda *a, **k: _c(*a, clearance=1.2, **k)
ST, TASKS, V = TWO["stations"], TWO["tasks"], rf.VMAX

def cost(kind, pos, free_t, k, dock_free=None):
    """finish time of task k for a robot at pos free at free_t; with dock_free, wait for the dock to be released."""
    t, p = free_t, pos
    for n, s in enumerate(TASKS[k]["stops"]):
        x, y, dw = ST[s]; t += math.dist(p, (x, y)) / V[kind]
        if dock_free is not None and n == 0: t = max(t, dock_free.get(s, 0.0))
        t += dw; p = (x, y)
        if dock_free is not None and n == 0: dock_free[s] = t
    return t, p

def hungarian(robots, aware):
    n = len(robots); free = [0.0] * n; pos = [(r["x"], r["y"]) for r in robots]; open_ = list(range(6)); q = [[] for _ in range(n)]
    dock = {}
    while open_:
        M = np.array([[cost(robots[i]["kind"], pos[i], free[i], k, dict(dock) if aware else None)[0] for k in open_] for i in range(n)])
        rr, cc = linear_sum_assignment(M)
        for i, j in sorted(zip(rr, cc), key=lambda a: M[a]):
            k = open_[j]; free[i], pos[i] = cost(robots[i]["kind"], pos[i], free[i], k, dock if aware else None); q[i].append(k)
        open_ = [k for k in open_ if not any(k in x for x in q)]
    return q

def cbba(robots, L_t):
    pts = np.array([ST[t["stops"][0]][:2] for t in TASKS], float); n = len(robots)
    ag = [CBBA_agent(id=i, vel=V[r["kind"]], task_num=6, agent_num=n, L_t=L_t) for i, r in enumerate(robots)]
    for a, r in zip(ag, robots): a.set_state(np.array([[r["x"], r["y"]]]))
    for it in range(50):
        for a in ag: a.build_bundle(pts)
        pool = [a.send_message() for a in ag]
        for i, a in enumerate(ag): a.receive_message({j: pool[j] for j in range(n) if j != i})
        if sum(bool(a.update_task()) for a in ag) == n: break
    return [list(map(int, a.p)) for a in ag], it + 1

PLAN = {}
_init = rf.Fleet.__init__
def init(self, scen, robots, alloc):
    _init(self, scen, robots, "nearest")
    if PLAN: self.queue = [list(PLAN["q"][0]), list(PLAN["q"][1])]; self.open = set()
def end(seed):
    c.seen_cur.clear(); d, t, sep = c.trial(2, seed, "nearest", 0.62, 0.65); return t if len(d) == 6 else float("nan")
SEEDS = range(10); out = {}
nf = [c.run(2, "nearest_free", 0.62, 0.65, [s])[0][0] for s in SEEDS]; out["nearest_free"] = {"mean": float(np.mean(nf))}
rf.Fleet.__init__ = init
rules = {"hungarian": lambda r: (hungarian(r, False), 0), "hungarian_dock_aware": lambda r: (hungarian(r, True), 0),
         "cbba_L6": lambda r: cbba(r, 6), "cbba_L2": lambda r: cbba(r, 2)}
for name, f in rules.items():
    ends, qs, its = [], set(), []
    for s in SEEDS:
        robots = rf.sample_robots(TWO, s, 2); q, it = f(robots)
        if sorted(sum(q, [])) != list(range(6)): print(name, "seed", s, "queues miss tasks", q); ends.append(float("nan")); continue  # CBBA L_t=2 covers 4 tasks
        PLAN["q"] = q; ends.append(end(s)); qs.add(str(q)); its.append(it)
    ok = [e for e in ends if e == e]
    out[name] = {"mean": float(np.mean(ok)) if ok else None, "n_ok": len(ok), "queues": sorted(qs), "iters": its, "ends": ends}
    print(f"{name:22s} n_ok {len(ok)}/10 mean end {out[name]['mean']} s  queues {sorted(qs)}", flush=True)
print("nearest_free mean", round(out["nearest_free"]["mean"], 1), "s;  enumerated best 47.5 s, median 89.4 s")
json.dump(out, open("hungarian_cbba_2dock.json", "w"), indent=1)
