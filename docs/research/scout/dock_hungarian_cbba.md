# Hungarian and CBBA on the two-dock job, 2 robots (scout, 2026-12-08)

Question: do the two standard allocators beat `nearest_free` (48.5 s model, 48.8 s card 25) on `grid_deliveries_2dock.json`, H1 + Go2? Same kinematic model, controller and seeds 0 to 9 as `dock_enum_optimum.md`. Script `scripts/hungarian_cbba_2dock.py`, output `scripts/hungarian_cbba_2dock_output.txt`, `hungarian_cbba_2dock.json`.

| allocator | queues (H1 / Go2) | mean end | per hour |
|---|---|---|---|
| enumerated best of 5,040 | 4,3,1 / 5,2,0 | 47.5 s | 455 |
| `nearest_free` | order E W W E W E | 48.5 s | 445 |
| Hungarian, 3 rounds (min sum of finish times) | 2,4,5 / 3,1,0 | 68.3 s | 316 |
| Hungarian with dock-busy wait in the cost | same queues | 68.3 s | 316 |
| CBBA (keep9oing, unmodified), bundle 6 | none / 1,3,5,0,2,4 | 91.2 s | 237 |
| CBBA, bundle 2 | 0,2 / 1,3 | incomplete (4 of 6 tasks) | n/a |
| median of 5,040 schedules | | 89.4 s | 241 |

Read: neither beats `nearest_free`; Hungarian is 41 percent slower, CBBA is at the median schedule. Both are worse than the 2.1 percent bound from the enumeration, so the enumeration stands: allocation is closed at 2 robots, keep `nearest_free`.

Why they lose (my reading, from the queues):
- Hungarian minimises the sum of finish times per round, so it puts H1 on dock, dock, dock2 and Go2 on dock2, dock2, dock. Both robots then work the same dock at the same time and queue; `nearest_free` alternates docks by design. Adding the dock-busy wait to the cost gave the identical plan, because round one has no busy docks and the later rounds pick the same pairs. The makespan objective (min-max) is what a dock-aware plan needs, not the sum.
- CBBA scores a task by a discounted reward (lambda 0.95 per second) at the task's point. Tasks 0, 2, 4 share the dock point and 1, 3, 5 share dock2, so after the first win the next task at the same point costs zero travel and scores highest; the Go2 (nearest dock2, higher bid) wins all six, H1 gets none, and the end is one robot's serial time. With bundle limit 2 the consensus finishes with 4 tasks assigned; CBBA needs repeated rounds as tasks finish, which I did not build.

Adaptation notes (labelled, not published numbers): task = point at its first stop, drop and dwell ignored in the CBBA score, no dynamic reallocation. A CBBA with makespan scoring and dock occupancy would be a different method.

License: CBBA code from `keep9oing/consensus-based-bundle-algorithm`, LICENSE file read: MIT, Copyright (c) 2022 Minjae Jung. Copied unmodified with the license to `scripts/cbba_keep9oing/`. Hungarian is scipy 1.17.1 `linear_sum_assignment` (BSD).

Limits: 2 robots, fixed queues, model not Isaac; model is 9 percent low at 3 robots (card 26).
