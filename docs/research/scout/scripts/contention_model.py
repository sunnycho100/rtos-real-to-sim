"""No-GPU dock and avoidance contention model for fleet cards 14 to 16 (stdlib + numpy).
Runs the fleet runner's own controller (Fleet + demos/fleet.command: dock ownership, right of way, walk-back rule, avoidance) on
its kinematic backend (points that follow commands exactly) on the sealed grid_deliveries scenario, with the robots' top speeds
scaled to effective speeds. Speeds are fitted to card 07 (1 H1) and card 12 (H1 + Go2) per-task done times, then used to predict
the 3 robot team. `--no-avoid` removes giving way (command gets no neighbours) to split dock queueing from avoidance."""
import json, math, os, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "sim", "fleet"), os.path.join(ROOT, "sim", "sunny-isaac-sim", "demos")]
import run_fleet as rf
S = json.load(open(os.path.join(ROOT, "sim/fleet/scenarios/grid_deliveries.json")))
NOAVOID = "--no-avoid" in sys.argv
if NOAVOID:
    _c = rf.command
    rf.command = lambda p, g, higher, vmax, lower=(), **k: _c(p, g, [], vmax, (), **k)

def trial(n, seed, alloc, vh, vg):
    rf.VMAX["h1"], rf.VMAX["go2"] = vh, vg
    robots = rf.sample_robots(S, seed, n); fl = rf.Fleet(S, robots, alloc)
    done, seen = {}, {}
    pose = np.array([[r["x"], r["y"], r["yaw"]] for r in robots], float); t = 0.0; sep = 9.0; wait = 0.0
    while t <= S["time_limit_s"]:
        cmd = fl.update([tuple(p) for p in pose], t)
        for e in fl.events: seen[e["task"]] = e
        for i in range(n):
            for j in range(i):
                sep = min(sep, math.dist(pose[i][:2], pose[j][:2]))
        # task done = the step cur[i] clears; approximate by tracking robots that just finished
        for i in range(n):
            k = fl.cur[i]
            if k != seen_cur.get(i) and seen_cur.get(i) is not None: done[seen_cur[i]] = t
            seen_cur[i] = k
        if fl.finished() and t > 2.5: break
        for p, (vx, vy, wz) in zip(pose, cmd):
            c, s = math.cos(p[2]), math.sin(p[2]); p += rf.CTRL_DT * np.array([c * vx - s * vy, s * vx + c * vy, wz])
        t += rf.CTRL_DT
    return done, t, sep
seen_cur = {}

def run(n, alloc, vh, vg, seeds=range(10)):
    ends, dones, seps = [], [], []
    for s in seeds:
        seen_cur.clear(); d, t, sep = trial(n, s, alloc, vh, vg)
        ends.append(t if len(d) == 6 else float("nan")); dones.append([d.get(k, float("nan")) for k in range(6)]); seps.append(sep)
    return np.array(ends), np.array(dones), np.array(seps)

def measured(card):
    rows = [json.loads(l) for l in open(os.path.join(ROOT, "experiments/fleet", card, "trials.jsonl"))]
    return np.array([[r["task_done_s"][str(k)] for k in range(6)] for r in rows]), np.array([r["end_s"] for r in rows])

if __name__ == "__main__":
    m7, e7 = measured("20261208-07-deliveries-1-nearest-chtc"); m12, e12 = measured("20261208-12-deliveries-2-arcturn-chtc")
    best = None
    for vh in np.arange(0.30, 0.70, 0.02):
        e, d, _ = run(1, "nearest", vh, 0.8)
        err = float(np.nanmean((d.mean(0) - m7.mean(0)) ** 2))
        if best is None or err < best[0]: best = (err, vh)
    vh = best[1]; best = None
    for vg in np.arange(0.20, 1.01, 0.04):
        e, d, _ = run(2, "nearest", vh, vg)
        err = float(np.nanmean((d.mean(0) - m12.mean(0)) ** 2))
        if best is None or err < best[0]: best = (err, vg)
    vg = best[1]
    out = {"avoidance": not NOAVOID, "v_h1": round(vh, 3), "v_go2": round(vg, 3)}
    print(f"avoidance {'off' if NOAVOID else 'on'}; fitted effective speed H1 {vh:.2f}, Go2 {vg:.2f}")
    print("card 07 measured end", round(e7.mean(), 1), "task done", m7.mean(0).round(1).tolist())
    print("card 12 measured end", round(e12.mean(), 1), "task done", m12.mean(0).round(1).tolist())
    for n, alloc in ((1, "nearest"), (2, "nearest"), (2, "auction"), (3, "nearest"), (3, "auction")):
        e, d, sep = run(n, alloc, vh, vg)
        out[f"{n}_{alloc}"] = dict(end_mean=float(np.nanmean(e)), end_min=float(np.nanmin(e)), end_max=float(np.nanmax(e)), n_ok=int((~np.isnan(e)).sum()),
                                   tph=float(21600 / np.nanmean(e)), min_sep=float(sep.min()), task_done=np.nanmean(d, 0).round(1).tolist())
        print(f"N={n} {alloc:8s} end {np.nanmean(e):5.1f} s [{np.nanmin(e):.1f}, {np.nanmax(e):.1f}] ok {int((~np.isnan(e)).sum())}/10  {21600/np.nanmean(e):4.0f}/h  min sep {sep.min():.2f} m  task done {np.nanmean(d,0).round(1).tolist()}")
    json.dump(out, open(os.path.join(os.path.dirname(__file__), f"contention_output{'_noavoid' if NOAVOID else ''}.json"), "w"), indent=1)
