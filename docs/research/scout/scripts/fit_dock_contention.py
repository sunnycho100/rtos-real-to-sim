"""Fit a dock contention term (extra seconds the dock stays occupied per visit: release and settle latency) on top of contention_model.py.
Targets: card 07 per-task done times (1 H1), card 12/18 end 62.5 s (345.4/h), card 14 end 75.7 s (285.5/h, from the lead's message; its commit
358d2312 is not in this checkout). For each extra e: fit H1 speed to card 07, then Go2 speed to card 12 end + card 14 end. Prints the loss
per e and the 3 robot predictions at the best e."""
import sys, json; sys.argv = sys.argv[:1]
import numpy as np, contention_model as c
T12, T14 = 21600 / 345.4, 21600 / 285.5
m7, e7 = c.measured("20261208-07-deliveries-1-nearest-chtc"); m12, _ = c.measured("20261208-12-deliveries-2-arcturn-chtc")
base = c.S["stations"]["dock"][2]
def run(n, a, vh, vg, e, seeds):
    c.S["stations"]["dock"][2] = base + e
    return c.run(n, a, vh, vg, seeds)
rows = []
for e in (0.0, 1.0, 2.0, 3.0, 4.0):
    sd = range(4)
    vh = min(np.arange(0.40, 0.80, 0.02), key=lambda v: float(np.nanmean((run(1, "nearest", v, .7, e, sd)[1].mean(0) - m7.mean(0)) ** 2)))
    best = None
    for vg in np.arange(0.30, 1.01, 0.05):
        t12 = np.nanmean(run(2, "nearest", vh, vg, e, sd)[0]); t14 = np.nanmean(run(2, "auction", vh, vg, e, sd)[0])
        loss = (t12 - T12) ** 2 + (t14 - T14) ** 2
        if best is None or loss < best[0]: best = (loss, vg, t12, t14)
    rows.append((e, vh, best)); print(f"extra {e:.1f} s: vh {vh:.2f} vg {best[1]:.2f} -> end12 {best[2]:.1f} (meas {T12:.1f}) end14 {best[3]:.1f} (meas {T14:.1f}) rms {np.sqrt(best[0]/2):.2f} s", flush=True)
e, vh, b = min(rows, key=lambda r: r[2][0]); vg = b[1]
out = {"extra_dock_s": e, "v_h1": round(vh, 3), "v_go2": round(float(vg), 3)}
print(f"\nbest extra {e} s, H1 {vh:.2f}, Go2 {vg:.2f}; 10 seeds:")
for n, a in ((1, "nearest"), (2, "nearest"), (2, "auction"), (3, "nearest"), (3, "auction")):
    ends, d, sep = run(n, a, vh, vg, e, range(10)); tph = 21600 / np.nanmean(ends)
    out[f"{n}_{a}"] = dict(end=float(np.nanmean(ends)), lo=float(np.nanmin(ends)), hi=float(np.nanmax(ends)), tph=float(tph), min_sep=float(sep.min()))
    print(f"N={n} {a:8s} end {np.nanmean(ends):5.1f} [{np.nanmin(ends):.1f}, {np.nanmax(ends):.1f}] {tph:4.0f}/h sep {sep.min():.2f}")
json.dump(out, open("fit_dock_contention.json", "w"), indent=1)
