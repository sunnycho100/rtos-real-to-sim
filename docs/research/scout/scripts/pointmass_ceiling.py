"""Ceiling for fleet card 23 (IPPO vs scripted, point masses, 2 robots, H1 0.6 and Go2 0.8 m/s, sealed grid_deliveries).
Reuses alloc_gap.simulate/optimum (event model, no avoidance, no start jitter) at the env's nominal speeds."""
import alloc_gap as ag
vs = [0.6, 0.8]; st = [(r["x"], r["y"]) for r in ag.ROB[:2]]
mn, dn, qn = ag.simulate(2, vs, st)
(mo, qo), cnt = ag.optimum(2, vs, st)
print(f"nearest-first {mn:.1f} s ({21600/mn:.0f}/h) {qn}")
print(f"optimal       {mo:.1f} s ({21600/mo:.0f}/h) {qo}  [{cnt} schedules]")
print(f"scripted point-mass measured (card 22): 42.1 s mean end, 513.1/h")
print(f"dock-bound floor: 6 loads x 3 s = 18 s plus first walk to dock")
