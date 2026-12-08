"""Sensitivity of predict_2dock.py to the two fitted speeds (H1 0.55-0.70, Go2 0.5-0.8), 4 seeds per cell. Run with the decim venv."""
import sys, json, os; sys.argv = sys.argv[:1]
import numpy as np, contention_model as c
TWO = json.load(open(os.path.join(c.ROOT, "sim/fleet/scenarios/grid_deliveries_2dock.json"))); c.S.clear(); c.S.update(TWO)
print("tasks per hour, nearest-first, 2 docks: [2 robots / 3 robots]")
res = []
for vh in (0.55, 0.62, 0.70):
    for vg in (0.50, 0.65, 0.80):
        r = [21600 / np.nanmean(c.run(n, "nearest", vh, vg, range(4))[0]) for n in (2, 3)]; res.append(r)
        print(f"H1 {vh:.2f} Go2 {vg:.2f}: {r[0]:.0f} / {r[1]:.0f}", flush=True)
res = np.array(res); print("range 2 robots", res[:, 0].min().round(), res[:, 0].max().round(), "3 robots", res[:, 1].min().round(), res[:, 1].max().round())
