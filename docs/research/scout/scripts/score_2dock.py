"""Post-hoc: my kinematic model (H1 0.62, Go2 0.65, clearance 1.2 and 1.5) on the two-dock scenario with plain nearest and nearest_free,
2 and 3 robots, 10 seeds. Run after fleet's cards 24-26 were read, so these are fits-after-the-fact, not predictions.
Run: ~/jobs/rtos/venvs/decim/bin/python score_2dock.py"""
import sys, json, os; sys.argv = sys.argv[:1]
FLEET = os.path.expanduser('~/jobs/rtos/fleet/marl/repo/sim/fleet')  # fleet's run_fleet.py, which has nearest_free (not in div/scout)
sys.path.insert(0, FLEET)
import numpy as np, run_fleet as rf, contention_model as c
assert hasattr(rf, 'Fleet') and rf.__file__.startswith(FLEET), rf.__file__
TWO = json.load(open(os.path.join(c.ROOT, "sim/fleet/scenarios/grid_deliveries_2dock.json")))
c.S.clear(); c.S.update(TWO); _c = rf.command; rf.VMAX["h1"], rf.VMAX["go2"] = 0.62, 0.65
for clr in (1.2, 1.5):
    rf.command = lambda *a, _clr=clr, **k: _c(*a, clearance=_clr, **k)
    for alloc in ("nearest", "nearest_free"):
        for n in (2, 3):
            e, d, sep = c.run(n, alloc, 0.62, 0.65, range(10))
            print(f"clearance {clr} | {alloc:12s} | {n} robots: end {np.nanmean(e):5.1f} {21600/np.nanmean(e):4.0f}/h  min sep {sep.min():.2f}  unfinished {int(np.isnan(e).sum())}", flush=True)
