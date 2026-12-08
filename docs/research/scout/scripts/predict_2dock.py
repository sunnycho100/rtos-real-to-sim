"""Predict fleet's two-dock card (sim/fleet/scenarios/grid_deliveries_2dock.json, sealed c0d9c94): 2 vs 3 robots, nearest-first.
Same fitted model as contention_model.py (H1 0.62, Go2 0.65 m/s, refit_cards15_16.txt), 10 seeds with the runner's jitter.
Variants: avoidance clearance 1.2 m (runner default, the fit) and 1.5 m (matches card 16's contested seeds, refit_cards15_16.txt part 4).
Also prints per-robot trips and the 1 dock control on the same code path. Run: ~/jobs/rtos/venvs/decim/bin/python predict_2dock.py"""
import sys, json, os, collections, math; sys.argv = sys.argv[:1]
import numpy as np, contention_model as c, run_fleet as rf
ONE = json.loads(json.dumps(c.S)); TWO = json.load(open(os.path.join(c.ROOT, "sim/fleet/scenarios/grid_deliveries_2dock.json")))
_c = rf.command
rf.VMAX["h1"], rf.VMAX["go2"] = 0.62, 0.65
def setscen(S): c.S.clear(); c.S.update(S)
def trips(n, seed):
    """nearest-first: replay the Fleet, count tasks per robot and dock use."""
    robots = rf.sample_robots(c.S, seed, n); fl = rf.Fleet(c.S, robots, "nearest")
    pose = np.array([[r["x"], r["y"], r["yaw"]] for r in robots], float); t = 0.0
    while t <= c.S["time_limit_s"] and not (fl.finished() and t > 2.5):
        cmd = fl.update([tuple(p) for p in pose], t)
        for p, (vx, vy, wz) in zip(pose, cmd):
            cs, sn = math.cos(p[2]), math.sin(p[2]); p += rf.CTRL_DT * np.array([cs * vx - sn * vy, sn * vx + cs * vy, wz])
        t += rf.CTRL_DT
    cnt = collections.Counter(e["robot"] for e in fl.events); return [cnt[i] for i in range(n)]
out = {}
for clr in (1.2, 1.5):
    rf.command = lambda *a, _clr=clr, **k: _c(*a, clearance=_clr, **k)
    for name, S in (("1 dock", ONE), ("2 dock", TWO)):
        setscen(S)
        for n in (2, 3):
            e, d, sep = c.run(n, "nearest", 0.62, 0.65, range(10))
            tr = np.array([trips(n, s) for s in range(10)]).sum(0)
            tph = 21600 / np.nanmean(e); idle = None
            out[f"clr{clr}_{name}_{n}"] = dict(end=float(np.nanmean(e)), lo=float(np.nanmin(e)), hi=float(np.nanmax(e)), tph=float(tph), min_sep=float(sep.min()), fails=int(np.isnan(e).sum()), trips_10_seeds=tr.tolist())
            print(f"clearance {clr} | {name} | {n} robots: end {np.nanmean(e):5.1f} [{np.nanmin(e):.1f}, {np.nanmax(e):.1f}] {tph:4.0f}/h  min sep {sep.min():.2f}  trips per robot over 10 seeds {tr.tolist()}  unfinished {int(np.isnan(e).sum())}", flush=True)
json.dump(out, open("predict_2dock.json", "w"), indent=1)
