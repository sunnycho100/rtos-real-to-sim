# Two-dock predictions scored on fleet's cards 24 to 26, and a baseline reproduction plan (scout, 2026-12-08)

Data: `~/jobs/rtos/fleet/sheets/20261208-{24,25,26}-*/card/trials.jsonl` and `raw/seed_*.json` on the mini (fleet's branch is not in my checkout; I computed the means from the per-trial rows, so they are mine, not fleet's `metrics.json`). Kinematic comparison runs: `~/jobs/rtos/fleet/marl/kin/*.log`. Judge verdicts pending, so these are unjudged numbers.

## Score of the locked predictions (09:00 CST)

| run | predicted | measured | read |
|---|---|---|---|
| card 24, 2 robots, plain nearest | 241/h (200 to 330), success 0.9, sep 0.9 m | 259.0/h (253 to 266), end 83.4 s, success 10/10, sep 1.073 m, 0 collisions, 0 near misses | inside range, +7.5%; success and separation better than I said |
| card 26, 3 robots, nearest_free | 385/h (330 to 420), success 1.0, sep 1.0 m | 420.5/h (404 to 437), end 51.4 s, 10/10, sep 1.073 m | +9.2%, at the top edge of my range; a small miss |
| card 25, 2 robots, nearest_free | not predicted (model auction 409/h) | 443.0/h (432 to 452), end 48.8 s | |

Two cautions on the lead's comparison. (1) There is no Isaac run of plain nearest with 3 robots, so 385 was never tested against plain nearest; my model gives the same 385 for nearest and nearest_free at 3 robots (`scripts/score_2dock_output.txt`), so card 26 is the fair test of it. (2) Fleet's kinematic backend gives plain nearest 3 robots 406.6/h, so my model was 5% low there and Isaac is another 3% above that.

## Mechanism check (from the assign events, 10 seeds each)

Task parity gives the dock (even index = east dock, odd = west dock2). Plain nearest: every seed assigns E W W W E E, and the second east-dock task starts at 41.3 s on average (39.7 to 43.3), so the east dock sits idle for about 41 s, which is the mechanism I wrote (I said about 48 s). Idle share 0.41. Nearest_free: every seed E W W E W E, second east start 14.5 s, idle share 0.15. Both 2-robot cards split trips 3 and 3; card 26 splits 2, 2, 2 (H1, Go2, H1), so the Go2 loses one trip to the second H1, as I said. The 3-robot card idles more (0.44) and ends later (51.4 s) than 2 robots at free choice (48.8 s). No stalls were logged in any of the three cards.

## Which reading does the data support

My falsifier was "a 2-robot result at or above 345 means dock choice, not capacity, drives it". Plain nearest on 2 robots came in at 259, so the falsifier did not fire, and the data go further:

- Same robots, same two docks, only the allocation rule changed: 259 to 443, +71%. That is the dock-choice effect.
- Capacity, once choice is right: one dock gave 345 (card 12), two docks with dock-aware choice gives 443, +28%. So the second dock does help, but only when the rule uses it.
- Capacity with a bad rule is negative: two docks plain nearest (259) is 25% below one dock (345).
- Third robot: 443 to 420.5, -5%. Two docks serve two robots with 15% idle; a third adds queue and crossing, not throughput. This is capacity again, now at the docks, and small.

So choice, not capacity, drives the two-robot result, and capacity matters in the other direction (the extra dock is only worth +28% when the rule reaches it). One caveat on my own record: I called a dock-aware rule the likely fix, but my model's example was an auction (409/h), not nearest_free. Running the same model with nearest_free after reading the cards (`scripts/score_2dock.py`, after the fact, not a prediction) gives 445/h at clearance 1.2 (434 at 1.5) against 443 measured, but 385 at 3 robots against 420.5. Fleet's note that Isaac clears the last crossing in about 3 s where the kinematic run lost about 12 s fits the 2-robot match being a coincidence of two errors I cannot separate (not verified; no trajectory CSVs on the mini).

Model status: nearest-first at one dock within 2%, the two-dock plain-nearest 2-robot within 7.5% (and 8% over fleet's own kinematic 262.7 at 0.3 turning speed, so the model matches fleet's backend), dock-aware 2 robots within 0.5%, 3 robots 9% low.

## Reproduction plan: a published allocation baseline for the multi-dock job

What I proposed earlier is in `task_allocation_alternatives.md` (Hungarian and CBBA, MIT code `kasperg3/trajallocpy` and `keep9oing/consensus-based-bundle-algorithm`, license field only) and `lorr_pibt_repro.md` (the League of Robot Runners planner, MIT). I did not find, and did not search for in this run, a published baseline built for several docks with one robot each; the closest published numbers (MRTA-RM, arXiv 2506.07293 Table 3) start at 100 robots. So the plan below reproduces the generic baselines on our scenario and labels them as adaptations.

1. Cost matrix. For each robot and open task, the time from its position to the task's dock plus dock to drop, from the kinematic model (H1 0.62, Go2 0.65 m/s), with a dock-busy penalty of the remaining load time. Pass: the matrix reproduces card 25's trip times within 2 s.
2. Hungarian on that matrix per decision step (scipy `linear_sum_assignment`, BSD), as a drop-in beside `nearest_free` in the model. No GPU, runs in seconds on the mini. Pass: it reaches at least 445/h (model nearest_free) on 2 robots; report the gap to nearest_free and to the enumerated optimum.
3. CBBA from `keep9oing/consensus-based-bundle-algorithm` on the same matrix, bundle length 2. Read its LICENSE file first (unverified).
4. Whichever beats nearest_free in the model by more than 3% (the 10-seed spread is 2 to 4%) goes to fleet as a candidate for an Isaac card; otherwise report that nearest_free is already at the model's optimum and allocation is closed for 2 robots.
5. The LoRR check in `lorr_pibt_repro.md` stays the planner-level comparison and needs the cmake install RTOS has not approved.

Expected: no gain, since nearest_free's trips alternate docks and the end is set by the longest chain (judgement). The useful number is the enumerated optimum for 6 tasks, 2 docks, 2 robots, which bounds any allocator.
