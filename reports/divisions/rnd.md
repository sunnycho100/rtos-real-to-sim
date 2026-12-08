# rnd division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/rnd.md`).

## 20261208-01-ws30-lift-route

- Tried (D2): the IN-camera frame of CarDA WS30 cycle 003, lifted to 3D with MoGe-2 depth (scale fixed to the calibrated floor) and rendered at the OUT camera pose, scored against the real OUT frame at t = 1, 25 and 40 s with the compare_eval scorer. Control: the OUT frame lifted and rendered back at its own pose.
- Predicted: lpips 0.62 (range 0.50 to 0.75), coverage 0.40 (0.25 to 0.60), psnr_hit 13.0 (10.0 to 16.0); the upper half black and the carrier area wrong.
- Observed: lpips 0.74, coverage 0.44, psnr_hit 13.4. Control lpips 0.08, coverage 1.0, so the pipeline is sound and the gap is the viewpoint. Supported, at the top of the lpips range.
- Evidence: `experiments/rnd/20261208-01-ws30-lift-route/evidence/sheet_t25.jpg` (and t01, t40): the belt, lane lines and yellow edge strips land on the right OUT pixels; everything above the belt is black or smeared.
- Keep or drop: drop. The bar (lpips at most 0.36, the delivery_area splat's number, and coverage at least 0.80) is far off. Recommendation: no splat route exists from the two fixed CarDA cameras; a photoreal WS30 twin needs a walk-around capture of a station (a decision for Sunghwan). The fixed cameras can still texture the floor and belt of the authored twin.
- Needs from others: RTOS to put the walk-around capture question to Sunghwan at the review. Recon: the architecture decision that WS30 stays an authored twin holds.

