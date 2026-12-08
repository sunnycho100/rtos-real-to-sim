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
