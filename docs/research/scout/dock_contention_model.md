# Dock and avoidance contention model, and a prediction for fleet card 15

Method: run the fleet runner's own controller (`sim/fleet/run_fleet.py` Fleet plus `demos/fleet.py` command: dock held by one robot, right of way, walk-back rule, giving way) on its kinematic backend on the sealed `grid_deliveries.json`, 10 seeds with the runner's jitter. Only the robots' top speeds are free: fitted by grid search to the per-task done times of card 07 (1 H1) and card 12 (H1 + Go2), giving H1 0.62 and Go2 0.68 m/s. Script `scripts/contention_model.py`, output `scripts/contention_output.txt` (avoidance on) and `contention_output_noavoid.txt`, sensitivity `contention_sensitivity.txt`. This supersedes the allocation-only model in `scripts/alloc_gap.py`, which had no avoidance and predicted 529 per hour for three robots.

Check against measured: card 07 end 99.8 s, model 100.2; card 12 end 62.5 s, model 62.4 (per-task done times within 1 s). Card 12 was a fit target, so this is a consistency check on the dock and walk-back logic, not a held-out test.

## Predictions

| team | model end s | tasks per hour | min separation | cards |
|---|---|---|---|---|
| 1 H1 nearest | 100.2 | 215 | | 07 (measured 216.5) |
| 2 nearest | 62.4 | 346 | 1.15 m | 12 (measured 345.4) |
| 2 auction | 74.5 | 290 | 1.11 m | 14 |
| 3 nearest | 61.1 (60.3 to 62.0) | 353 | 1.15 m | **15** |
| 3 auction | 63.8 | 338 | 0.88 m | 16 |

**Card 15: 353 tasks per hour (about 61 s per trial, 118 per robot), success 1.0, closest approach about 1.1 m.** Plausible range 330 to 380 from the sensitivity grid around the fit (H1 0.5 to 0.75, Go2 0.4 to 0.9 spans 302 to 389, but speeds far from the fit break the card 07 and 12 match). The card's own prediction is 345 (250 to 440), so it sits inside the range and the model agrees with it. A third robot adds about 2% over card 12 (346).

Why: the dock is a serial server. Task done times with three robots are 14.9, 23.7, 30.1, 43.5, 53.5, 61.1 s, a delivery every 6 to 13 s after the first. Each cycle is the next robot's walk to the dock (the walk-back rule sends a waiting robot at least 1.5 m clear, so it cannot sit on the dock) plus the 3 s load plus the walk out, and the third robot only shortens the walk in. Without avoidance (`contention_output_noavoid.txt`) three robots would reach 358 per hour, so avoidance costs about 1% here; the limit is the dock queue, not collision avoidance.

Cards 14 and 16 from the same model: auction on two robots 290 per hour, 16% below nearest, against card 14's prediction 300 (and the kinematic preview 293). On three robots auction 338 against nearest 353, a 4% deficit, so card 16's decision rule (auction must beat nearest by 5%) predicts nearest-first stays. The auction loss is not allocation quality: with avoidance off the same auction scores 344 and 378 per hour but the robots come within 0.24 and 0.16 m (a collision), so what the avoidance and dock queue absorb is the auction's up-front plan having two robots arrive at the dock together. The earlier allocation-only model (auction ahead of nearest) missed this.

## Limits (unverified)

- Kinematic points, not gait: no falls, no arc-turn slowdown beyond what the fitted speed absorbs, no Go2 locking. Real contention could add stalls.
- Two cards fit two speeds; the 3-robot prediction rests on the third robot being a second H1 with the same speed as the first.
- The sensitivity grid is 5 seeds per cell. Off the fit point the auction on three robots swings from 193 to 419 per hour (and times out for one seed at H1 0.75, Go2 0.4), so card 16's sign is the least certain call.
- Idle share (card 15 predicts 0.5) is not modelled here.

Division to act: fleet. Score the cards 14 to 16 results against this table; a card 15 result near 353 and an auction deficit confirm the dock as the limit, and a result below 300 means gait-level avoidance, not the dock.

## Refit on card 14's result, predictions for cards 15 and 16 (locked 2026-12-08 08:06 CST, before cards 15 and 16 results)

Card 14 measured (from the lead; its commit 358d2312 is not in this checkout, so unverified here): auction 285.5 per hour, mean finish 75.7 s, against nearest-first 345.4 per hour (62.5 s, cards 12 and 18). The queue-free allocation model (`alloc_gap.py`) had auction ahead; the dock model above already had it behind (290 against 346). Script `scripts/fit_dock_contention.py`, output `scripts/fit_dock_contention.txt` and `.json`.

Contention term tested: extra seconds the dock stays occupied per visit (release and settle latency, 0 to 4 s), with H1 speed refitted to card 07 and Go2 speed to the two-robot ends of cards 12 and 14. rms error on the two ends: 0 s extra 0.39 s, 1 s 1.89, 2 s 3.29, 3 s 7.27, 4 s 12.9. The data want no extra term: dock ownership, the walk-back rule and avoidance already carry the contention, and an added term only fits by pushing the Go2 to the speed cap. Final fit: H1 0.62, Go2 0.65 m/s (was 0.68), extra 0.

| team | model end s | tasks per hour | measured |
|---|---|---|---|
| 1 H1 nearest | 100.2 | 215 | card 07: 216.5 |
| 2 nearest | 63.0 (62.2 to 63.9) | 343 | cards 12, 18: 345.4 |
| 2 auction | 75.5 (75.2 to 75.7) | 286 | card 14: 285.5, end 75.7 |
| **3 nearest (card 15)** | 61.4 (60.6 to 62.3) | **352** | pending |
| **3 auction (card 16)** | 64.3 (63.4 to 65.1) | **336** | pending |

Predictions: card 15 352 per hour (about 61 s, plausible 330 to 375); card 16 336 per hour (about 64 s), 4.5% below card 15, so card 16's 5% rule keeps nearest-first, but this sign and size are the least certain call (sensitivity grid above, 193 to 419). Minimum separation 1.15 m (card 15) and 0.88 m (card 16). Card 14 was a fit target, so only cards 15 and 16 are held-out tests.

## Scored against cards 15 and 16, refit, and predictions for the two-dock card (locked 2026-12-08 09:00 CST, before any two-dock card runs)

Scripts: `scripts/refit_cards15_16.py` (output `refit_cards15_16.txt`), `scripts/predict_2dock.py` (`predict_2dock.txt`), `scripts/predict_2dock_sensitivity.py` (`predict_2dock_sensitivity.txt`). Measured from `experiments/fleet/20261208-15-deliveries-3-nearest-arc-chtc` and `...-16-deliveries-3-auction-arc-chtc` (main b45ae9e): `metrics.json`, `trials.jsonl`, `raw/seed_*.json` (assign events), `evidence/seed_09_top_sheet.jpg`.

### Score of the locked predictions

| card | predicted | measured | error |
|---|---|---|---|
| 15, 3 nearest | 352/h, end 61.4 s, min sep 1.15 m | 346.4/h, end 62.4 s, min sep 1.041 m, 0 collisions | +1.6% (inside 330 to 375); sep 0.1 m high |
| 16, 3 auction | 336/h, end 64.3 s, min sep 0.88 m | 289.9/h, end 77.2 s, min sep 0.548 m, 3 collisions, success 0.8 | 46/h high (16%); inside the 193 to 419 sensitivity grid, far from the fit point |

### Refit

Adding card 15's end time (62.36 s) to the fit targets leaves the speeds where they were: H1 0.62, Go2 0.65 m/s, rms error 0.62 s over cards 12, 14, 15 ends (grid in `refit_cards15_16.txt`). Nearest-first is therefore calibrated; the model sits 1 s fast on card 15 (61.4 against 62.4).

### Why the auction missed

1. **Not trip assignment.** Both cards give every robot exactly 2 trips (20 per robot over 10 seeds, from the assign events), and the model plans the same counts. The auction's first-round plan (robot 0 task 5, robot 1 task 2, robot 2 task 1) appears in 7 of 10 seeds, the other 3 (including seed 8) swap in task 1 for robot 0.
2. **It is avoidance at crossing routes, not dock idle time.** Nearest-first keeps each robot on one drop (A, B, C), so dock to drop paths never cross. The auction sends the same robot to different drops (robot 0 drop C then A, robot 1 drop C then B, robot 2 drop B then A), so returns cross outbound legs. Measured deliveries 4 and 3 in seed 0 land 16.6 and 16.5 s apart against 6 to 13 s for nearest-first. Contact: 3 collisions and 31 near misses against 0 and 0 on card 15, min separation 0.55 to 0.64 m in 9 of 10 seeds (model 0.88).
3. **The gap in numbers** (mean end 77.2 s against model 64.3 s, 12.9 s): seed 9 alone is 130.0 s and contributes 6.6 s; the other nine seeds average 71.3 s, 7.0 s over the model for 6.3 s on the mean. Seed 8 (the different plan) finishes at 62.7 s with no collision, so it is not a constant slowdown: it is the crossing plan. Seed 9's overhead sheet (frames 622 to 1864 of 4349) shows all three robots within about 1 m of the dock for over 30 s; the dog's first delivery took 64 s against about 20 s elsewhere. No STALL was logged and I could not open the trajectory CSV (not on the mini), so the exact lock sequence is unverified.
4. **The model's missing piece is avoidance slack.** Widening the model's avoidance clearance from the runner's 1.2 m to 1.5 m, nothing else changed, gives auction 70.4 s (measured 71.3 s without seed 9) and nearest 63.4 s (measured 62.4 s). At 1.8 m the model deadlocks (8 of 10 seeds unfinished), the same direction as seed 9. So the kinematic points follow commands exactly, the legged robots take more room to turn and give way, and a plan with crossing routes pays for it while one without crossings does not.

The metric (mean of per-trial rates, 289.9) and 21600 over the mean end (279.9) differ for card 16 because of seed 9.

### Predictions: fleet's next card, the same job with two docks (sealed `grid_deliveries_2dock.json`, 6 deliveries, 3 from each dock), nearest-first

Same fit (H1 0.62, Go2 0.65), runner jitter, 10 seeds. Docks are 1.49 m apart, just inside the runner's 1.5 m walk-back radius.

| team | tasks per hour | mean end s | success | min separation | per robot |
|---|---|---|---|---|---|
| 2 robots (H1 + Go2) | **241** (range 200 to 330) | about 90 | 0.9 (0.6 to 1.0) | about 0.9 m (model 1.16); expect near misses, possibly a collision | 120/h |
| 3 robots (H1, Go2, H1) | **385** (range 330 to 420) | about 56 | 1.0 (0.9 to 1.0) | about 1.0 m (model 1.16) | 128/h |

Mechanism, from a timeline of seed 0 in the model (`predict_2dock.py`): nearest-first picks the open task whose dock is nearest the robot's position. The two drops that lie west (A and B) are next to dock2, so after the first deliveries both robots choose dock2 and queue there, while the dock east holds three untouched tasks until about 48 s. The H1 waiting for dock2 parks at drop A, which the dog needs to deliver to, and the pair spends about 25 s giving way around it. The third robot starts near the east dock and takes its tasks, so with three robots both docks run. Hence the **second dock does not help two robots (below the 345 one-dock card 12, about 30% lower) and raises three robots by about 11% over card 15 (346 to 385)**. The third robot is worth about 60% at two docks (241 to 385) and 0% at one dock (345 to 346). Nearest-first is the cause, not dock capacity: in the model an auction on two robots at two docks reaches 409/h (`predict_2dock_auction_note.txt`; auction on three robots 330/h with separation 0.89 m, so not a general win).

Confidence: the 3-robot figure is moderate (sensitivity grid 295 to 421, centred near 385; model error on nearest-first at one dock was 2%). The 2-robot figure is low: it rests on a head-on give-way episode of about 25 s that real gait avoidance may lengthen (card 16's lesson) or avoid (grid 197 to 264, widening the clearance to 1.5 m gives 234). If the 2-robot result lands near or above 345, the dock-choice logic is not what I think. If the 3-robot result is under 330, gait-level avoidance near the docks (1.49 m apart) dominates.

Limits (unverified): same kinematic caveats as above; docks closer than the 1.5 m walk-back radius is a model input I did not vary; idle share not modelled (guess 0.5 for 3 robots, as card 15's 0.556).
