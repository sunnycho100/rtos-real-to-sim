"""Laptop diagnostics for card 42's failed checks (run from the repo root): python3 .../evidence/run/diagnose_c42.py
Seed tracking: the held workpiece against the commanded target, schedule rebuilt with isaac_c42.schedule from an
approximate start (0.3, 0, 0.5); transport targets are absolute. Lag: card 42's lag_fit per moving segment of the
close-view unload, each with its own offset (the locked fit uses one offset for the whole state)."""
import json, os, sys
import numpy as np
E = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(E, "..", "..", "..", "..", "..")
sys.argv = sys.argv[:1]
sys.path[:0] = [os.path.join(R, "sim", "sunny-scene-recon", "chtc"), os.path.join(R, "sim", "manip")]
import isaac_c42 as c  # noqa: E402

out = {}
for s in (0, 1, 2):
    P = json.load(open(os.path.join(E, f"poses_seed0{s}.json")))
    t = np.array([p["t"] for p in P]); W = np.array([p["wp"] for p in P]); w = np.array([p["width"] for p in P])
    plan = json.load(open(os.path.join(E, "..", "plans", f"seed_0{s}.json")))["plan"]
    sch, _, _ = c.schedule(plan, np.array([0.3, 0.0, 0.5]))
    n = min(len(sch), len(W))
    e = np.linalg.norm(W[:n] - np.array([x[0] for x in sch[:n]]), axis=1)
    held = (w[:n] < 0.06) & (t[:n] > 60)
    tray = np.array(plan["steps"][1]["skills"][2]["target"][:2])
    d = {"transport_err_max_mm": round(1e3 * float(e[held & (t[:n] < 72)].max()), 1),
         "err_median_72_76_mm": round(1e3 * float(np.median(e[held & (t[:n] >= 72) & (t[:n] < 76)])), 1)}
    m = (t > 65) & (t < 85)
    i = np.where(m & (w > 0.053))[0][0]
    d.update({"open_t_s": round(float(t[i]), 6), "open_z_m": round(float(W[i, 2]), 4),
              "open_off_tray_m": round(float(np.hypot(*(W[i, :2] - tray))), 3)})
    if s == 2:
        mm = m & (t < 81)
        dt = np.hypot(*(W[:, :2] - tray).T)
        k = np.argmin(np.where(mm, dt, np.inf))
        d.update({"closest_to_tray_t_s": round(float(t[k]), 6), "closest_to_tray_m": round(float(dt[k]), 3),
                  "floor_t_s": round(float(t[np.where(m & (W[:, 2] < -0.72))[0][0]]), 6)})
    A = np.load(os.path.join(E, f"tracks_seed0{s}.npz"))["close"]
    seg = {}
    for a, b in ((14, 28), (28, 32), (32, 42)):
        q = (A[:, 0] >= a) & (A[:, 0] < b)
        dt_, e_, nu, o = c.lag_fit(A[q, 0], A[q, 1:3], A[q, 3:5])
        seg[f"{a}_{b}"] = None if dt_ is None else {"dt_s": round(dt_, 6), "err_px": round(e_, 3), "n": nu}
    d["close_unload_segment_lag"] = seg
    out[f"seed{s}"] = d
json.dump(out, open(os.path.join(E, "diagnose_c42.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
