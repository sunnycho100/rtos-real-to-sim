"""Refit the dock model on cards 15 and 16 (fleet, main b45ae9e) and explain the auction miss.
Part 1: held-out error of the locked 2026-12-08 08:06 predictions (H1 0.62, Go2 0.65 m/s).
Part 2: per-robot trips in the measured raw/seed_*.json (assign events) against the model's.
Part 3: refit H1 and Go2 speed on cards 07, 12, 14 and 15 end times.
Part 4: auction on 3 robots: which model knob (avoidance clearance) moves the end time toward measured; measured ends split by seed.
Run with a venv that has numpy: ~/jobs/rtos/venvs/decim/bin/python refit_cards15_16.py"""
import sys, json, collections, os; sys.argv = sys.argv[:1]
import numpy as np, contention_model as c
import run_fleet as rf
EX = os.path.join(c.ROOT, "experiments/fleet/")
def trials(card): return [json.loads(l) for l in open(EX + card + "/trials.jsonl")]
def raw(card, s): return json.load(open(EX + card + f"/raw/seed_{s:02d}.json"))
C15, C16, C12, C14 = ("20261208-15-deliveries-3-nearest-arc-chtc", "20261208-16-deliveries-3-auction-arc-chtc",
                      "20261208-12-deliveries-2-arcturn-chtc", "20261208-14-deliveries-2-auction-arc-chtc")
m = {k: np.array([t["end_s"] for t in trials(k)]) for k in (C12, C14, C15, C16)}

print("== Part 1: locked predictions vs measured")
for name, k, pred in (("card 15 nearest x3", C15, 352), ("card 16 auction x3", C16, 336)):
    t = trials(k); tph = float(np.mean([x["throughput_tasks_per_hour"] for x in t])); print(f"{name}: predicted {pred}/h, measured {21600/m[k].mean():.1f}/h (mean end {m[k].mean():.2f} s), error {pred - 21600/m[k].mean():+.1f}/h")

print("\n== Part 2: trips per robot (assign events), measured vs model, seeds 0-9")
for name, k, alloc in (("card 15", C15, "nearest"), ("card 16", C16, "auction")):
    meas = collections.Counter(); mod = collections.Counter(); plans = collections.Counter()
    for s in range(10):
        a = raw(k, s)["assign"]; plans[tuple((e["robot"], e["task"]) for e in a[:3])] += 1
        for e in a: meas[e["robot"]] += 1
        rf.VMAX["h1"], rf.VMAX["go2"] = 0.62, 0.65
        q = rf.Fleet(c.S, rf.sample_robots(c.S, s, 3), alloc).queue
        if alloc == "auction":
            for i, qq in enumerate(q): mod[i] += len(qq)
        else:
            for i in range(3): mod[i] += 2
    print(f"{name}: measured trips per robot {dict(meas)}; model {dict(mod)}; first-round (robot, task) plans: {dict(plans)}")

print("\n== Part 3: refit H1 and Go2 speed on card 07 per-task times, card 12 end, card 14 end, card 15 end")
m7, _ = c.measured("20261208-07-deliveries-1-nearest-chtc"); sd = range(4)
vh = min(np.arange(0.40, 0.80, 0.02), key=lambda v: float(np.nanmean((c.run(1, "nearest", v, .7, sd)[1].mean(0) - m7.mean(0)) ** 2)))
rows = []
for vg in np.arange(0.40, 1.01, 0.05):
    e12, e14, e15 = (np.nanmean(c.run(n, a, vh, vg, sd)[0]) for n, a in ((2, "nearest"), (2, "auction"), (3, "nearest")))
    loss = ((e12 - m[C12].mean()) ** 2 + (e14 - m[C14].mean()) ** 2 + (e15 - m[C15].mean()) ** 2) / 3
    rows.append((loss, vg, e12, e14, e15)); print(f"  H1 {vh:.2f} Go2 {vg:.2f}: end12 {e12:.1f} ({m[C12].mean():.1f}) end14 {e14:.1f} ({m[C14].mean():.1f}) end15 {e15:.1f} ({m[C15].mean():.1f}) rms {np.sqrt(loss):.2f}")
loss, vg, *_ = min(rows); print(f"refit: H1 {vh:.2f}, Go2 {vg:.2f}, rms {np.sqrt(loss):.2f} s (card 15 now a fit target)")
json.dump({"v_h1": round(float(vh), 3), "v_go2": round(float(vg), 3), "rms_s": round(float(np.sqrt(loss)), 3)}, open("refit_cards15_16.json", "w"), indent=1)

print("\n== Part 4: auction x3 against measured; measured ends by seed and the avoidance clearance knob")
e16 = m[C16]; print("measured ends", e16.round(1).tolist(), "mean", round(e16.mean(), 1), "mean without seed 9", round(np.delete(e16, 9).mean(), 1), "median", np.median(e16))
t16 = trials(C16); print("collisions", [x["collisions"] for x in t16], "near misses", [x["near_misses"] for x in t16], "min sep", [round(x["min_separation_m"], 2) for x in t16])
_c = rf.command
for clr in (1.2, 1.5, 1.8, 2.1):
    rf.command = lambda *a, _clr=clr, **k: _c(*a, clearance=_clr, **k)
    r = {}
    for n, a in ((3, "nearest"), (3, "auction")):
        e, _, sp = c.run(n, a, 0.62, 0.65, range(10)); r[a] = (np.nanmean(e), np.nanmax(e), sp.min(), int(np.isnan(e).sum()))
    print(f"clearance {clr}: nearest end {r['nearest'][0]:.1f} sep {r['nearest'][2]:.2f} | auction end {r['auction'][0]:.1f} max {r['auction'][1]:.1f} sep {r['auction'][2]:.2f} fails {r['auction'][3]}")
rf.command = _c
