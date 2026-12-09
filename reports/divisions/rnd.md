# rnd division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/rnd.md`).

## 20261209-20-gs2d-mv-photo-terrace

- Tried (D3): card 19's terrace pair (outdoor scene) at 7000 steps, with and without the photometric term, after the prior self-check skipped non-finite cosines and the contact-sheet stacking handled unequal tile widths.
- Predicted: gain in F1 at the coarse tolerance of 0.10 (0.0 to 0.25), PSNR change -0.3.
- Observed: `f1_5cm` 0.7531 with the term against `0.5228` without, `f1_2cm` 0.6123 against `0.3041`, PSNR 23.966 against `24.27`. Gain in the coarse F1 is `0.230`, inside the range and above the point value; PSNR cost matches the prediction.
- Evidence: `experiments/rnd/20261209-20-gs2d-mv-photo-terrace/evidence/heldout_sheet_terrace_term.jpg` and `heldout_sheet_terrace_noterm.jpg`, `evidence/metrics_terrace_noterm.json`.
- Keep or drop: keep. With delivery_area and kicker (card 19) the term helps on three scenes, indoor and outdoor; the gain tracks baseline headroom. One seed and 3 held-out views here. The earlier recon hand-off stands.
- Needs from others: none.

## 20261208-19-gs2d-mv-photo-two-scenes

- Tried (D3): the photometric term with and without, at 7000 steps, on a second indoor scene (kicker) and an outdoor scene (terrace).
- Predicted: gain in F1 at the coarse tolerance of 0.10 on each scene (kicker range -0.02 to 0.25), PSNR change -0.3.
- Observed: kicker `f1_5cm` 0.7731 with the term against `0.721` without, `f1_2cm` 0.5808 against `0.5005`, PSNR 24.4234 (below the no-term arm, inside the guard). Gain `0.052` against 0.10 predicted, a miss at the low end; delivery_area's gain was far larger from a much lower baseline, so headroom looks like the driver (unproven from two scenes). Terrace not run: its 100-step smoke failed in the prior self-check (NaN cosine at the mask edge); the stop stands, the check is fixed in the trainer patch and terrace moves to a new card with its own smoke.
- Evidence: `experiments/rnd/20261208-19-gs2d-mv-photo-two-scenes/evidence/heldout_sheet_kicker_term.jpg` and `heldout_sheet_kicker_noterm.jpg`, `evidence/metrics_kicker_noterm.json`.
- Keep or drop: inconclusive as a two-scene test (drop of this card), the term still helps on both scenes run. The recon hand-offs of cards 16 and 17 stand.
- Needs from others: AWS lock for the terrace card after recon's queue clears.

## 20261208-18-gs2d-ncc-two-scale

- Tried (D3): card 16's run with a second 5x5 NCC patch scale averaged with the 7x7 term, aimed at the finer-tolerance gap.
- Predicted: `f1_2cm` 0.46 (0.40 to 0.52), `f1_5cm` 0.59 (0.54 to 0.64), PSNR 21.7.
- Observed: `f1_2cm` 0.398211 against card 16's 0.396534, `f1_5cm` 0.585837, PSNR 21.857879638671875, training 975 s. The finer tolerance did not move; prediction missed by just under the low end.
- Evidence: `experiments/rnd/20261208-18-gs2d-ncc-two-scale/evidence/heldout_sheet.jpg`, `evidence/eval_mesh_points.txt`.
- Keep or drop: drop. Patch size does not limit the finer tolerance. Untested and cheaper to read as a limit of the inputs (images at one third resolution) and the 1 cm TSDF than of the loss; next candidates are the term at full resolution and more neighbours.
- Needs from others: none.

## 20261208-17-gs2d-mv-photo-30k

- Tried (D3): card 16's photometric term with detached opacity at 30000 steps, head to head with the same flags without the term at 30000 steps (card 10's prior arm, rerun on AWS as `20261208-17b-prior-30k-baseline` because card 10 never left the CHTC queue).
- Predicted: `f1_5cm` 0.64 (0.55 to 0.72), gain over the baseline 0.08 (0.02 to 0.15), PSNR 22.3 (21.3 to 23.3), training 4200 s (3000 to 6000).
- Observed: `f1_5cm` 0.644655 and `f1_2cm` 0.481658. Same-length baseline without the term (`metrics_17b_baseline.json`): `0.358218` and `0.187806`. PSNR 21.354809761047363, about 0.4 dB under the baseline's `21.77` and inside the guard. Training 6731 s, above the predicted range. The gain is several times the predicted one. Without the term, 30000 steps give no more than 7000 (card 03 `0.368694` at 7000 steps). Splat-to-laser: `0.575` of opaque pixels within the laser tolerance against `0.288` without the term.
- Evidence: `experiments/rnd/20261208-17-gs2d-mv-photo-30k/evidence/heldout_sheet.jpg`, `evidence/eval_mesh_points.txt`, `evidence/splat_laser_20261208-17-gs2d-mv-photo-30k.json` and the baseline's `splat_laser_20261208-17b-prior-30k-baseline.json` and `metrics_17b_baseline.json`.
- Keep or drop: keep. The F1 gain survives the like-for-like length and the published reference points (0.24, 0.43) are passed, though their protocol is unmatched. Next: the 2 cm gap and a second scene, as in the design notes.
- Protocol check against the published `0.4287` (PGSR, arXiv 2509.16423 Figure 10): matched are the scene, the every-8th split, the tolerance of the coarse threshold and the median-depth TSDF; unknown or different are the evaluator, point sampling, crop, resolution and the paper's ETH3D training length. The paper reports no figure at the finer tolerance, so our finer-tolerance number has nothing to be quoted against. Details in `result.json` under `protocol_comparison`; quote the comparison only as unmatched.
- Needs from others: recon now has the 30000-step recipe as its geometry layer (`handoff` in `result.json`); the 30000-step numbers raise its expected lift. RTOS: the two CHTC jobs are still queued after most of a day and the mini cannot reach CHTC; if they never run, card 10 can be closed as superseded by this baseline.

## 20261208-16-gs2d-mv-photo-opdetach

- Tried (D3): card 15's photometric term fed a render whose opacities are detached, so it can move and turn surfels but not thin them (card 15's holes came from opacity).
- Predicted: `f1_5cm` 0.55 (0.45 to 0.62), coverage 0.995, PSNR 21.6 (21.0 to 22.3).
- Observed: `f1_5cm` 0.583308 and `f1_2cm` 0.396534, coverage 1.0, PSNR 21.70968023935954 (inside the guard): card 15's geometry with no holes. Splat-to-laser offset with recon's laser code: `0.523` of opaque pixels within 5 cm of the laser, against `0.087` for recon's cap-3M 3DGRUT splat and `0.290` for card 03.
- Evidence: `experiments/rnd/20261208-16-gs2d-mv-photo-opdetach/evidence/heldout_sheet.jpg`, `evidence/splat_laser_16-gs2d-mv-photo-opdetach.json` beside the card 03 and card 15 files, `evidence/eval_mesh_points.txt`.
- Keep or drop: keep, handed to recon: the photometric term with detached opacity for its splat, scored by `splat_within_5cm_laser`. Next: the same term at 30000 steps after card 10.
- Needs from others: recon, the hand-off in `result.json` (own code, written from the PGSR paper).

## 20261208-15-gs2d-mv-photo

- Tried (D3, card 14's rule): card 03's run plus PGSR's multi-view photometric term alone (arXiv 2406.06521 Eq. 11, written from the paper): 7x7 grayscale patches of the real images compared across views through each pixel's rendered plane, gated by the geometric weight.
- Predicted: `f1_5cm` 0.39 (0.33 to 0.45), PSNR 21.6 (20.6 to 22.4).
- Observed: `f1_5cm` 0.5872 and `f1_2cm` 0.435358, with accuracy 0.625821 and completeness 0.553068 both up: the largest geometry gain of any D3 card, and above the published state-of-the-art bar. But PSNR fell to 19.929032961527508, because held-out view 3 loses the parking area and training coverage drops; on covered pixels PSNR is 21.84839121500651.
- Evidence: `experiments/rnd/20261208-15-gs2d-mv-photo/evidence/heldout_sheet.jpg` beside card 03's; `evidence/eval_mesh_points.txt`; `evidence/mv_check.json`.
- Keep or drop: drop under the locked rule (its PSNR guard). The holes are the whole appearance loss, so the next card keeps this term and targets them.
- Needs from others: none yet; if the holes close, recon gets the term as a hand-off.

## 20261208-14-gs2d-mv-geo

- Tried (D3, after card 13): card 03's run plus PGSR's multi-view geometric consistency loss (arXiv 2406.06521, written from the paper; its code is non-commercial), weight 0.03 from step 2000, one neighbour view per step.
- Predicted: `f1_5cm` 0.4 (0.34 to 0.46), PSNR 21.8 (20.8 to 22.6).
- Observed: the loss did its job, rendered depths agree across views to well under a pixel, but `f1_5cm` fell to 0.354803 (accuracy 0.30602) and PSNR to 21.186562538146973, under its range, mostly from one washed-out held-out view.
- Evidence: `experiments/rnd/20261208-14-gs2d-mv-geo/evidence/mv_check.json` (agreement share and error over training), `evidence/heldout_sheet.jpg` beside card 03's.
- Keep or drop: drop. Card 13's reading holds: the surface is consistent and wrong. Next by the card's rule: PGSR's photometric term alone, which pulls the surface toward the images.
- Needs from others: none.

## 20261208-13-gs2d-fuse-filter

- Tried (D5, top failure in rnd's lane: card 03's geometry, accuracy the weak side): filter card 03's saved training-view depth maps before the same TSDF fusion, no retraining. Arms: multi-view consistency, grazing angle and depth edges, and plain fusion as the control.
- Predicted: multi-view `f1_5cm` 0.41 (0.36 to 0.47), grazing 0.38 (0.35 to 0.42); plain must reproduce card 03.
- Observed: plain reproduced card 03 exactly. Both filters lose: multi-view 0.320092, grazing 0.360808. Dropping the pixels that neighbour views disagree with leaves accuracy where it was, so the wrong surface is consistent across views.
- Evidence: `experiments/rnd/20261208-13-gs2d-fuse-filter/evidence/eval_mv.txt` and the other arms; after the card, `evidence/tolerance_sweep_plain.txt` beside `evidence/tolerance_sweep_eth3d_sfm_points.txt` shows frames are aligned and card 03's surface error is spread over centimetres to decimetres, not offset.
- Keep or drop: drop. The geometry gap is on the training side: card 10's longer run, then a multi-view geometric consistency loss, are next.
- Needs from others: none.

## 20261208-05-smolvla-libero

- Tried (manip's request): SmolVLA, `lerobot/smolvla_libero` (Apache), through lerobot-eval on LIBERO-Spatial tasks 0 and 1, 10 rollouts each, on a CHTC L40S.
- Predicted: success 0.8 (0.6 to 0.95), peak GPU memory 3.0 GB (1.5 to 6.0).
- Observed: 20 of 20 successes, above the range; peak GPU memory 2.03 GB as NVML reports it for the whole GPU; 368 s for the 20 rollouts. A first run had the policy on CPU (torch for CUDA 13 on an older driver) and also scored 20 of 20.
- Evidence: `experiments/rnd/20261208-05-smolvla-libero/evidence/judge.json`: the blind judge on rule-built sheets agrees on 19, and marks one unclear, where the bowl is still tilted in the gripper when LIBERO counts success (`evidence/libero_spatial_t1_ep07.jpg`); videos under `$RTOS_ARTIFACTS/evidence/20261208-05-smolvla-libero/`.
- Keep or drop: keep, handed to manip as the verified fallback VLA, with the CUDA 13 driver requirement and a release-and-settle check for twin success. Only 2 of the 10 Spatial tasks were run.
- Needs from others: none.

## 20261208-12-gs2d-da3-prior

- Tried (D3, second prior): card 03's 2DGS run with Depth Anything 3 Metric-Large (Apache) in place of MoGe-2 as the depth and normal prior, normals taken from its depth.
- Predicted: `f1_5cm` 0.33 (0.20 to 0.45), PSNR 21.8 (20.5 to 22.8), a little under MoGe-2.
- Observed: `f1_5cm` 0.354, inside its range and just under card 03; PSNR 18.19, under its range, because held-out views 2 and 3 render with large empty regions (coverage 0.77 and 0.31). On covered pixels PSNR is 22.83.
- Evidence: `experiments/rnd/20261208-12-gs2d-da3-prior/evidence/heldout_sheet.jpg` beside card 03's sheet: the van and the left racks are missing.
- Keep or drop: drop under the card's rule; MoGe-2 stays the prior. Against the published delivery_area bars (protocols not matched, `docs/research/eth3d_protocol_vs_published.md`): above the 2DGS reproduction bar, under the state-of-the-art bar.
- Needs from others: none.

## 20261208-09-ippo-handover-closeup

- Tried: card 08's IPPO handover (seed 42, 250 iterations) with the rollout filmed close up: one env, side camera next to both hands, on a CHTC L40.
- Predicted: final object-to-goal distance 0.0203 m, 0.1 m at timestep 2000, a full pass visible in the video.
- Observed: 0.0203 m and timestep 2000 again (third identical run); the video shows the right hand toss the object and the left hand catch and hold it over the goal marker, all in the first second.
- Evidence: `experiments/rnd/20261208-09-ippo-handover-closeup/evidence/rollout_rule_sheet.jpg` (deciding sheet), `evidence/r2_play_dist.json`, `evidence/judge.json`, `evidence/rollout_first_second.jpg`; the video is in `$RTOS_ARTIFACTS/evidence/20261208-09-ippo-handover-closeup/`.
- Keep or drop: keep, handed to fleet: IPPO in Isaac Lab as the trained-coordination scaffold. Deciding verdict: a third blind judge said yes on a sheet built by `harness/contact_sheet.py` from a rerun whose play step logged the goal distance per step, so the event frames come from the success predicate, not from viewing. Earlier verdicts kept: no on the evenly spaced sheet (the pass ends before its second frame), yes on a sheet picked after viewing.
- Needs from others: RTOS, a harness change: contact sheets should add frames dense around the moment the success predicate first turns true, or short events are invisible to the judge.

## 20261208-11-mapanything-intrinsics

- Tried (round after D4): card 04's 119 rig frames again, now with ETH3D's pinhole intrinsics passed to MapAnything.
- Predicted: median centre error 0.25 m (0.08 to 0.45), scale error 0.10 (0.02 to 0.30), rotation 3.0 degrees.
- Observed: centre error 0.194 m and rotation 1.21 degrees, both inside their ranges and better than card 04; scale error 0.387, unchanged from card 04 and far outside its range (Sim3 scale 0.613). The reference is metric: its rig cameras sit a few centimetres apart (evidence file).
- Evidence: `experiments/rnd/20261208-11-mapanything-intrinsics/evidence/trajectory.png` beside card 04's; `evidence/gt_scale_check.txt`.
- Keep or drop: drop under the rule. What carries over: with intrinsics, MapAnything gives a good relative path to seed COLMAP, but not metric scale on this footage; scale has to come from a marker or a known object.
- Needs from others: none.

## 20261208-04-mapanything-rig

- Tried (D4): MapAnything's Apache checkpoint on the ETH3D delivery_area rig video, images only, 119 frames of one rig camera, poses scored against ETH3D's after a Sim3 alignment.
- Predicted: median centre error 0.15 m (0.05 to 0.40), scale error 0.08 (0.02 to 0.20), rotation 2.0 degrees.
- Observed: median centre error 0.409 m, scale error 0.402 (its metres too long: Sim3 scale 0.598), rotation 5.78 degrees; peak 24.7 GB of GPU memory.
- Evidence: `experiments/rnd/20261208-04-mapanything-rig/evidence/trajectory.png`: the path shape is right, with jitter of tens of centimetres per frame and drift at the turn.
- Keep or drop: drop. No hand-off; COLMAP stays the pose source and MapAnything is no scale source on this input. Next round gives it the known intrinsics, which a phone capture has.
- Needs from others: none.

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

