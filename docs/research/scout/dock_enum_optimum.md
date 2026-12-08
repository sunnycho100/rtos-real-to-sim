# Enumerated optimum for the two-dock job, 2 robots (scout, 2026-12-08)

Question (step 4 of the plan in `dock_2dock_scored.md`): is `nearest_free` at the ceiling for H1 + Go2 on `grid_deliveries_2dock.json`, or does a better allocator exist?

Method: my kinematic model (H1 0.62, Go2 0.65 m/s, clearance 1.2 m, fleet's `run_fleet.py` controller with its dock ownership and avoidance), seeds 0 to 9. Every fixed schedule was run: all 720 task orders times 7 split points = 5,040 queue pairs (robot 0 takes the first queue, robot 1 the second). Script `scripts/enum_opt_2dock.py`, output `scripts/enum_opt_2dock_output.txt`, `enum_opt_2dock.json`. 3,022 s on one mini core.

| schedule | mean end | per hour |
|---|---|---|
| best of 5,040 (H1: tasks 4, 3, 1; Go2: 5, 2, 0) | 47.5 s | 455 |
| second best (H1: 0, 2, 4; Go2: 1, 3, 5) | 48.5 s | 445 |
| `nearest_free` (model) | 48.5 s | 445 |
| card 25 measured (Isaac, `nearest_free`) | 48.8 s | 443 |
| median schedule | 89.4 s | 241 |
| worst | 115.6 s | 187 |

Read: the best schedule beats `nearest_free` by 1.0 s, 2.1 percent, below the 3 percent bar I set (10-seed spread 2 to 4 percent). The second best equals `nearest_free`, whose order is E W W E W E (task parity gives the dock). So allocation is closed for 2 robots on this scenario: no Hungarian, CBBA or auction can gain more than about 2 percent in the model, and the median schedule is plain nearest's 241/h, which is why the rule mattered (259 to 443 in cards 24 and 25). I did not run Hungarian or CBBA themselves, since the bound makes them moot here.

Limits: the schedules are fixed in advance (a dynamic rule can only reach what a fixed one can, given the jitter is small); the model matched card 25 within 0.6 percent but was 9 percent low at 3 robots, so the bound is for 2 robots only; the best schedule's gain is inside model error and is not a prediction for Isaac.
