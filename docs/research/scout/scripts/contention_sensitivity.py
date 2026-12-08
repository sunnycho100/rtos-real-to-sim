"""Sensitivity of contention_model.py predictions to the fitted speeds (H1 and Go2 effective speed, m/s). Avoidance on."""
import sys; sys.argv = sys.argv[:1]
import numpy as np, contention_model as c
print("vh   vg   | 2 nearest | 2 auction | 3 nearest | 3 auction   (tasks per hour; end s)")
for vh in (0.5, 0.62, 0.75):
    for vg in (0.4, 0.68, 0.9):
        r = []
        for n, a in ((2, "nearest"), (2, "auction"), (3, "nearest"), (3, "auction")):
            e = c.run(n, a, vh, vg, seeds=range(5))[0]; r.append(f"{21600/np.nanmean(e):4.0f} ({np.nanmean(e):5.1f})")
        print(f"{vh:.2f} {vg:.2f} | " + " | ".join(r), flush=True)
