"""Bound on any allocator for the two-dock job (2 robots, H1 + Go2): run every fixed queue pair in my kinematic model and compare with nearest_free.
A queue pair = an order of the 6 tasks and a split point (robot 0 takes the first k, in order; robot 1 the rest in order... enumerated as
every ordered split: 6! orders x 7 splits, de-duplicated). Seeds 0-2 (runner jitter), clearance 1.2, H1 0.62, Go2 0.65.
Run: ~/jobs/rtos/venvs/decim/bin/python enum_opt_2dock.py  (sys.argv: seeds, e.g. 0 1 2)"""
import sys, json, os, itertools, time
SEEDS = [int(a) for a in sys.argv[1:]] or [0, 1, 2]; sys.argv = sys.argv[:1]
FLEET = os.path.expanduser('~/jobs/rtos/fleet/marl/repo/sim/fleet'); sys.path.insert(0, FLEET)
import numpy as np, run_fleet as rf, contention_model as c
TWO = json.load(open(os.path.join(c.ROOT, "sim/fleet/scenarios/grid_deliveries_2dock.json")))
c.S.clear(); c.S.update(TWO); rf.VMAX["h1"], rf.VMAX["go2"] = 0.62, 0.65
_c = rf.command; rf.command = lambda *a, **k: _c(*a, clearance=1.2, **k)
_init = rf.Fleet.__init__
PLAN = {}
def init(self, scen, robots, alloc):
    _init(self, scen, robots, "nearest")
    if PLAN: self.queue = [list(PLAN["q"][0]), list(PLAN["q"][1])]; self.open = set()
rf.Fleet.__init__ = init
def end(seed):
    seen = c.seen_cur; seen.clear(); d, t, sep = c.trial(2, seed, "nearest", 0.62, 0.65)
    return t if len(d) == 6 else float("nan")
res = {}
# baseline: nearest_free through the normal path
PLAN.clear(); rf.Fleet.__init__ = _init
nf = [c.run(2, "nearest_free", 0.62, 0.65, [s])[0][0] for s in SEEDS]
rf.Fleet.__init__ = init
print("nearest_free ends", np.round(nf, 1), "mean", round(float(np.mean(nf)), 1), flush=True)
plans = set()
for perm in itertools.permutations(range(6)):
    for k in range(7): plans.add((tuple(perm[:k]), tuple(perm[k:])))
t0 = time.time(); rows = []
for q in sorted(plans):
    PLAN["q"] = q; e = [end(s) for s in SEEDS]; rows.append((float(np.mean(e)), q))
rows.sort(); print("plans", len(rows), "seconds", round(time.time() - t0))
for m, q in rows[:5]: print(f"best  {m:5.1f} s {21600/m:4.0f}/h  H1 {q[0]}  Go2 {q[1]}")
print(f"median {rows[len(rows)//2][0]:.1f} s; worst {rows[-1][0]:.1f} s")
json.dump({"seeds": SEEDS, "nearest_free_mean": float(np.mean(nf)), "best": rows[:10], "n": len(rows)}, open("enum_opt_2dock.json", "w"), indent=1)
