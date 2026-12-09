# Critic: PPISP on cap-3M (card 20261208-23)

## Before (recon, from the scout's exposure reading on div/scout, docs/research/scout/exposure_drift_ppisp.md)

- **The signal exists:** delivery_area drifts sd 0.223 stops in exposure with locked white balance, and the held-out views sit -0.367 to +0.235 stops off the training mean. The PPISP paper gains on drifting captures (Tanks and Temples) and not on locked ones (Mip-NeRF 360).
- **Scorer trap, fixed before the run:** grut_heldout.py called the model alone, so a PPISP checkpoint would have been scored uncorrected. It now runs render.py's chain (feature decoder, background, post-processing in novel-view mode). The gate scores card 07's checkpoint again and must reproduce every per-view number within 1e-6.
- **Fair to held-out views:** in novel-view mode the controller predicts the correction from the render, never from the photo, so the score does not peek.
- **Confound named, not removed:** PPISP's distillation takes the last 5000 steps. Running 35000 steps keeps the Gaussians' 30000 steps and the MCMC schedule (absolute steps), but stretches any schedule tied to n_iterations.
- **Small expected effect:** the splat already absorbs much of the drift as view-dependent colour (it beats the exposure ceiling on three held-out views), so the gain may be near the seed spread. The card uses two seeds and a bar of twice that spread.
- **Out of scope:** whether the gain reaches the robot cameras through the USD export.

## After (independent critic on the result, then recon)

- **Keep holds under the locked rule.** Two-seed mean LPIPS 0.1638 (0.1648, 0.1627) against the 0.1968 bar, both seeds under 0.20, laser share 0.106. The gate matched card 07 exactly, LPIPS is full-image so the mask cannot move it, and the controller sees only the render.
- **The 35000 against 30000 confound is the open question.** Distillation detaches only the controller's input; the photometric loss still steps the Gaussians, MCMC noise likely continues, and schedules tied to n_iterations sit higher at step 30000 than in the baselines. The median depth behind the laser moved from about 0.09 m to 0.345 m, so the Gaussians changed, and the data cannot say whether PPISP or the extra steps did it.
- **The mechanism reading is weak.** Five of six views sit within 0.07 stops of the plain render, so the brightness test rests on one view; Spearman -0.257 on six views is noise. What holds: 12 of 12 paired per-view gains, with DSC_0707 the largest.
- **Wording fixed in result.json:** partly borne out rather than plainly supported, "the PPISP arm's Gaussians differ" rather than "PPISP changes the Gaussians", and the shared-across-views reading listed as one untested candidate.
- **Follow-up, cheapest first:** score both PPISP checkpoints with post-processing off (no training; if the plain render already beats cap-3M, the gain lives in the Gaussians), then a cap-3M arm at 35000 steps without PPISP.

## Card 20261208-25, after (independent critic on the result, then recon)

- **Steps closed.** cap-3M at 35000 steps scores 0.207 against 0.2013 at 30000 (one seed, the gap mostly one view), so extra steps carry none of card 23's gain.
- **ISP share is not identifiable as a clean number.** The response curve, vignetting and exposure were trained jointly with the Gaussians, so post-processing off reads them in the tone space the ISP expects. The split (0.483 overall, 0.521 and 0.452 by seed) sits at one half within seed noise; "falsified" holds only narrowly on the word "most".
- **The LPIPS-only bar was too weak for this question.** LPIPS barely penalises global tone, and ISP-off PSNR is 20.4 with two views near 15 dB. The result no longer calls the Gaussians ship-ready on their own.
- **Baking is not the fix as first written.** Vignetting is an image-space falloff and cannot live in 3D Gaussians; a nonlinear tone curve bakes only approximately; the dark views may be per-frame exposure. The robot needs scene colour in a consistent space with its own camera model applied in Isaac, and geometry (PPISP's median depth behind the laser 0.35 m against 0.10 m) matters more than LPIPS.
- **Next, no training:** rescore both PPISP checkpoints with the static tone curve on and exposure and colour correction neutral, then with vignetting added, and ISP-off with one global gamma and gain fitted to the photos.

## Card 27 after (independent critic, 2026-12-09)

Verdict changed from falsified to inconclusive: arm A was not run, B is confounded, C has no PPISP. Arm A's drop followed the declared gate, and its cause is our export (validation RenderProduct without a PPISP shader, the SPG auto usda not found). Arm B fed the controller Isaac's uncalibrated HdrColor with the background unmasked, so it does not test the torch controller. The tone evidence (no shift, 34 to 38 dB after a per-view per-channel cubic) shows a pointwise colour mapping, but a per-view fit can absorb per-view exposure; only one shared curve would show a fixed tone map, op 6 as the cause is a guess, and the LPIPS share is not shown. Next card: tone settings chosen before scoring, never fitted on held-out views; rerun B on a matched scale; fix A's export. Keep cap3m.usdz.

## Card 28 after (independent critic, 2026-12-09)

No leakage: the 6 choice views are training views (0676 to 0711), disjoint from the held-out set, and the choice compares Isaac against 3DGRUT renders without photos; only the chosen setting was rendered on held-out views. Falsified and keep follow the rule's middle branch. The 0.0031 miss is inside noise (per-view LPIPS spread about 0.05, one trial). Overclaims removed: the data shows sRGB-decoded values stored before the tone map but not whether the export or the renderer decodes, and the remaining gap's cause is untested (training residual 0.028 LPIPS). The mechanism half of the hypothesis (clamp or hdr_raw) was wrong. Handing the setting to manip is the lead's call.
