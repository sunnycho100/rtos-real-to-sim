# fleet division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/fleet.md`).

## 20261208-08-deliveries-2-nearest-chtc

Tried: F3, the delivery job (six deliveries through one dock) with an H1 and a Go2, nearest-first, on CHTC in Isaac Sim 6.0.1, one seed per job.

Predicted: success rate 0.95, throughput 340 tasks per hour.

Observed: 0 of 7 seeds succeeded. Every seed made 3 of 6 deliveries (tasks done share 0.5) and timed out at 180 s, throughput 60.0 tasks per hour. Seeds 5, 7 and 9 landed on nodes that cannot start Vulkan (nodes on the newer CUDA driver, and one node that reports the older one) and wrote no trial. The prediction failed, and not because of team size: a harness defect. In every seed the Go2 delivers once, then pivots in place toward the dock after its dwell at drop-off B and locks in a splayed stance for the rest of the trial while it holds the dock, so the H1 waits forever. A dev run with PhysX sleep switched off froze the same way, so it is the stock Go2 policy failing on a large turn in place, not sleep.

Evidence: one contact sheet per seed in `experiments/fleet/20261208-08-deliveries-2-nearest-chtc/evidence/` (the Go2 parked on the far blue disc from the third frame on), and the seed 0 video under `$RTOS_ARTIFACTS/evidence/20261208-08-deliveries-2-nearest-chtc/`.

Decision: drop. The runner now flags a robot commanded to move whose pose does not change, refuses a trial without camera frames, and CHTC jobs stay on the older driver. Replacements: arc turns (`20261208-12-deliveries-2-arcturn-chtc`) against slower turns (`20261208-13-deliveries-2-slowturn-chtc`), head to head on the same seeds.

Needs from others: none.

## 20261208-02-deliveries-1-nearest

Superseded before any seed ran, as were `20261208-03-deliveries-2-nearest`, `20261208-04-deliveries-2-auction`, `20261208-05-deliveries-3-nearest` and `20261208-06-deliveries-3-auction`: the lead moved F3 from the paid AWS box to free CHTC, and these cards named the AWS backend. Each has a `result.json` with verdict inconclusive, decision drop and `superseded_by`. Replacements: the `-chtc` cards of the same names.

## 20261208-01-grid-handoff

Tried: F1's harness check and the no-scan control for F2. The 2026-10-31 hand-off (two H1s and a Go2 take the yellow spot in turn for 2 s, then walk to their own exits) as 20 seeds on NVIDIA's flat grid in Isaac Sim 6.1 on the AWS L40S, starts jittered 0.15 m and 10 degrees, scored by the sealed `sim/fleet/score_fleet.py` from poses only.

Predicted: success rate 0.95 (0.85 to 1.0), mean finish 19.0 s, closest approach 0.95 m.

Observed: 20 of 20 succeeded (success rate 1.0). Mean finish 18.7 s, closest approach 1.015 m (mean per-seed closest 1.06 m), 0 collisions, 0 near misses, 0 falls, throughput 576.7 tasks per hour, idle share 0.21. The blind video judge, seeing only the sheets, agreed on 20 of 20. The prediction held. The October single run in the scan ended at 22.2 s with a closest approach of 1.09 m; this is on a flat floor, so it is the control the scan will be compared against, not a better result.

Evidence: one contact sheet per seed in `experiments/fleet/20261208-01-grid-handoff/evidence/`, videos and trajectories under `$RTOS_ARTIFACTS/evidence/20261208-01-grid-handoff/`, judge answers in `judge.json`. Every seed ran with the shared user site switched off and records the same pip freeze hash. A first pass of 13 seeds, run while another division's Isaac Lab packages sat in the shared user site, was stopped, kept on the AWS box and not used (`result.json`, rerun).

Decision: keep. The harness works end to end: seeded trials, videos, contact sheets, judge, pose-only scoring.

Needs from others: recon, `twins/delivery_area/v0` for F2 (same layout in the scan).

## 