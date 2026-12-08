# rnd division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/rnd.md`).

## 20261208-03-gs2d-moge-prior

- Tried (D3, step two): card 02's 2DGS run plus DN-Splatter-style prior losses from MoGe-2 (edge-aware log-L1 on metric depth scaled to the SfM points, weight 0.2; normal cosine, weight 0.1), same split, scorer and box.
- Predicted: F1 at 5 cm 0.55 (0.40 to 0.68), a gain of 0.10 over card 02; PSNR 20.8.
- Observed: F1 at 5 cm 0.369 (2 cm: 0.195), accuracy 0.321, completeness 0.433; PSNR 22.00, LPIPS 0.282. F1 at 5 cm tripled against card 02, a larger gain than predicted, while the absolute F1 is below the predicted range, so the card counts as falsified. Training 608 s.
- Evidence: `experiments/rnd/20261208-03-gs2d-moge-prior/evidence/heldout_sheet.jpg` beside card 02's sheet: the floaters are gone and floors become smooth depth ramps.
- Keep or drop: keep the prior. Next: the full-length D3 run with the prior, against the critic's bar (F1 at 5 cm 0.75).
- Needs from others: recon, a hand-off (MIT): add the same prior losses to the delivery_area splat as plan Task 5's depth and normal loss; the predicted splat-collider disagreement share and its range are in the card's result.json handoff block.

## 20261208-02-gs2d-reset-off

- Tried (D3, the critic's fair test, step one): gsplat 2DGS on ETH3D delivery_area with the opacity reset off, normal and distortion losses, 7k steps at one third resolution, median depth fused into a 1 cm TSDF, geometry by the ETH3D evaluator and appearance by the sealed scorer, on the shared AWS L40S.
- Predicted: F1 at 5 cm 0.45 (low 0.30), PSNR 21.0.
- Observed: geometry falsified, F1 at 5 cm 0.119 (accuracy 0.088, completeness 0.185), below 3DGRUT's 0.16; appearance in range, PSNR 20.26 and LPIPS 0.378, after 546 s of training. The depth convention checks out (median depth over SfM depth 0.986).
- Evidence: `experiments/rnd/20261208-02-gs2d-reset-off/evidence/heldout_sheet.jpg` (real, render, median depth per held-out view): near-camera floaters cover floor and walls in most views; `evidence/eval_mesh_points.txt`.
- Keep or drop: keep as the D3 baseline (its rule). The cause to attack next is floaters that nothing prunes once the opacity reset is off.
- Needs from others: none. The 2DGS-as-collider idea does not survive this; recon's PatchMatch plus TSDF path stays.

## 20261208-07-mappo-ippo-speed

- Tried (fleet's first R&D need, trained coordination): MAPPO against IPPO on Isaac Lab's two-agent Shadow Hand handover, skrl, seeds 42 and 43, 250 iterations each, on a CHTC L40S inside the existing Isaac Sim 6.0.1 image. Metric: timesteps until the mean object-to-goal distance falls under the 0.1 m success distance.
- Predicted: MAPPO reaches 0.1 m in 0.80 of IPPO's timesteps (range 0.55 to 1.25); IPPO at 2100 (1600 to 3000); final distances equal (delta 0.0, high 0.010).
- Observed: falsified. IPPO crossed at 2000 and 2160 (mean 2080) and ended at 0.022 m; MAPPO crossed once, at 3200 (seed 43), never on seed 42, and ended at 0.091 m. The ratio is undefined because one MAPPO run never crossed. Throughput 57021 env steps per second for MAPPO, peak 6.34 GB of GPU memory.
- Evidence: `experiments/rnd/20261208-07-mappo-ippo-speed/evidence/learning_curves.png` (IPPO dashed, MAPPO solid; MAPPO stalls well above the 0.1 m line), `evidence/attempts.log`.
- Keep or drop: drop the MAPPO hypothesis; recommend IPPO to fleet. No hand-off from this card: its play video failed (no moviepy in the image). Card 20261208-08 records an IPPO rollout and carries the hand-off.
- Needs from others: none. For anyone running Isaac on CHTC: the first Kit start in a job can segfault (getenv inside XOpenDisplay); a retry clears it.

## 20261208-06-mappo-handover

- Tried: the first MAPPO against IPPO run on the handover, 400 iterations per arm.
- Predicted: MAPPO success rate 0.15 (0.02 to 0.45), IPPO 0.12.
- Observed: inconclusive, not scored. The MAPPO arm segfaulted at Kit start, and the card's metric never reached the logs (the env reports success as a Python float, which skrl does not record). Peak 5.85 GB of GPU memory on an L40S.
- Evidence: `experiments/rnd/20261208-06-mappo-handover/evidence/train_MAPPO_crash.log`, `evidence/train_IPPO_tail.log`, `evidence/ippo_events.tfevents`.
- Keep or drop: drop; replaced by the speed card above.
- Needs from others: none.

## 20261208-01-ws30-lift-route

- Tried (D2): the IN-camera frame of CarDA WS30 cycle 003, lifted to 3D with MoGe-2 depth (scale fixed to the calibrated floor) and rendered at the OUT camera pose, scored against the real OUT frame at t = 1, 25 and 40 s with the compare_eval scorer. Control: the OUT frame lifted and rendered back at its own pose.
- Predicted: lpips 0.62 (range 0.50 to 0.75), coverage 0.40 (0.25 to 0.60), psnr_hit 13.0 (10.0 to 16.0); the upper half black and the carrier area wrong.
- Observed: lpips 0.74, coverage 0.44, psnr_hit 13.4. Control lpips 0.08, coverage 1.0, so the pipeline is sound and the gap is the viewpoint. Supported, at the top of the lpips range.
- Evidence: `experiments/rnd/20261208-01-ws30-lift-route/evidence/sheet_t25.jpg` (and t01, t40): the belt, lane lines and yellow edge strips land on the right OUT pixels; everything above the belt is black or smeared.
- Keep or drop: drop. The bar (lpips at most 0.36, the delivery_area splat's number, and coverage at least 0.80) is far off. Recommendation: no splat route exists from the two fixed CarDA cameras; a photoreal WS30 twin needs a walk-around capture of a station (a decision for Sunghwan). The fixed cameras can still texture the floor and belt of the authored twin.
- Needs from others: RTOS to put the walk-around capture question to Sunghwan at the review. Recon: the architecture decision that WS30 stays an authored twin holds.

