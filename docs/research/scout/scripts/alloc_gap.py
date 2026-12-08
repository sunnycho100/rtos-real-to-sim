"""No-GPU allocation check on fleet's sealed scenario grid_deliveries.json (stdlib only; imports the runner's auction()).
Event model: a robot walks at an effective speed to a station (it counts as arrived `controller_reach_m` short), holds it for
the dwell; a station holds one robot at a time (a later arrival waits where it stands); robots are served in order of
the time they become free. No avoidance, no jitter, no arc-turn detail. Two effective speeds (H1, Go2) are fitted by grid
search to the mean per-task completion times of fleet card 07 (1 H1) and card 12 (H1 + Go2), both nearest-first.
Then every assignment and order of the 6 tasks over N robots is enumerated and compared with nearest-first and auction."""
import glob, itertools, json, math, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "sim", "fleet"), os.path.join(ROOT, "sim", "sunny-isaac-sim", "demos")]
import run_fleet as rf
S = json.load(open(os.path.join(ROOT, "sim/fleet/scenarios/grid_deliveries.json")))
ST, TASKS, REACH = S["stations"], S["tasks"], S["controller_reach_m"]
ROB = [{"body": f"{r['kind']}_{i}", "kind": r["kind"], "x": r["start"][0], "y": r["start"][1], "yaw": 0}
       for i, r in enumerate(S["robots"])]

def walk(a, b, v): return max(0.0, math.dist(a, b) - REACH) / v

def simulate(n, vs, starts, queues=None):
    """queues=None: nearest-first (a free robot takes the lowest-index open task; every first stop is the dock, so ties go by index).
    Returns (makespan, {task: done time}, assignment)."""
    t = [0.0] * n; pos = list(starts); free = {}; done = {}; q = [list(x) for x in queues] if queues else None
    opn = list(range(len(TASKS))); assign = [[] for _ in range(n)]
    while len(done) < len(TASKS):
        i = min((i for i in range(n) if q is None or q[i]), key=lambda i: t[i])
        k = opn.pop(0) if q is None else q[i].pop(0); assign[i].append(k)
        for name in TASKS[k]["stops"]:
            x, y, dwell = ST[name]
            t[i] = max(t[i] + walk(pos[i], (x, y), vs[i]), free.get(name, 0.0)) + dwell
            free[name] = t[i]; pos[i] = (x, y)
        done[k] = t[i]
    return max(done.values()), done, assign

def optimum(n, vs, starts):
    best, cnt = (1e9, None), 0
    for perm in itertools.permutations(range(len(TASKS))):
        for cuts in itertools.combinations_with_replacement(range(len(TASKS) + 1), n - 1):
            b = (0,) + cuts + (len(TASKS),); qs = [list(perm[b[i]:b[i + 1]]) for i in range(n)]
            m = simulate(n, vs, starts, qs)[0]; cnt += 1
            if m < best[0] - 1e-9: best = (m, qs)
    return best, cnt

def measured(card):
    rows = [json.loads(l) for l in open(os.path.join(ROOT, "experiments/fleet", card, "trials.jsonl"))]
    return [sum(r["task_done_s"][str(k)] for r in rows) / len(rows) for k in range(6)], sum(r["end_s"] for r in rows) / len(rows)

def fit():
    m7, e7 = measured("20261208-07-deliveries-1-nearest-chtc"); m12, e12 = measured("20261208-12-deliveries-2-arcturn-chtc")
    p = [(r["x"], r["y"]) for r in ROB]; best = None
    for vh in [x / 1000 for x in range(200, 1001, 5)]:
        d7 = simulate(1, [vh], p[:1])[1]; e = sum((d7[k] - m7[k]) ** 2 for k in range(6))
        if best is None or e < best[0]: best = (e, vh)
    vh = best[1]; best = None
    for vg in [x / 1000 for x in range(200, 1501, 5)]:
        d = simulate(2, [vh, vg], p[:2])[1]; e = sum((d[k] - m12[k]) ** 2 for k in range(6))
        if best is None or e < best[0]: best = (e, vg)
    return vh, best[1], (m7, e7), (m12, e12)

if __name__ == "__main__":
    vh, vg, (m7, e7), (m12, e12) = fit(); p = [(r["x"], r["y"]) for r in ROB]
    f = lambda d: [round(d[k], 1) for k in range(6)]
    print(f"fitted effective speed: H1 {vh:.3f} m/s, Go2 {vg:.3f} m/s (runner nominal 0.6 and 0.8)")
    print("card 07 measured per-task done", [round(x, 1) for x in m7], "model", f(simulate(1, [vh], p[:1])[1]))
    print("card 12 measured per-task done", [round(x, 1) for x in m12], "model", f(simulate(2, [vh, vg], p[:2])[1]))
    out = {"v_h1": vh, "v_go2": vg, "card07_mean_task_done": m7, "card12_mean_task_done": m12}
    for n in (1, 2, 3):
        vs = [vh if r["kind"] == "h1" else vg for r in ROB[:n]]; st = p[:n]
        mn, _, qn = simulate(n, vs, st)
        qa = rf.auction(ROB[:n], TASKS, ST); ma = simulate(n, vs, st, qa)[0]
        (mo, qo), cnt = optimum(n, vs, st)
        out[str(n)] = dict(nearest_s=mn, auction_s=ma, optimal_s=mo, n_schedules=cnt, nearest_queues=qn, auction_queues=qa, optimal_queues=qo)
        print(f"N={n}: nearest {mn:.1f}s ({21600/mn:.0f}/h)  auction {ma:.1f}s ({21600/ma:.0f}/h)  optimal {mo:.1f}s ({21600/mo:.0f}/h)  "
              f"gap nearest {100*(mn/mo-1):.1f}%  auction {100*(ma/mo-1):.1f}%  [{cnt} schedules]\n   nearest {qn}  auction {qa}  optimal {qo}")
    json.dump(out, open(os.path.join(os.path.dirname(__file__), "alloc_gap_output.json"), "w"), indent=1)
