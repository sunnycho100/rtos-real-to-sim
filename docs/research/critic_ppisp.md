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

## Card 29 before (2026-12-09)

Verdict before fixes: do not lock. No held-out leakage: the AA choice and the gain use only card 28's training views (seed 42), reused for seed 7. Required and applied:
- The noise test was not a noise test: each seed's gap is paired against its own 3DGRUT score, so seed spread mostly cancels, and a two-seed mean loosens card 28's bar. Now reported as the 12 paired per-view gaps (mean, standard error, sign count) with the repeat render as the floor; a base reading at or under 0.01 "meets the bar", not "matches 3DGRUT".
- Rule and code disagreed on the "lower but above 0.01" branch; both now use "lower by more than 0.003".
- isaac_c28.py could leave a setting from the previous candidate if its default read None; it now stops, and reads every setting back.
- Seed naming fixed (seed 7 throughout).
- Smoke gaps closed: held-out base renders of both seeds checked for missing or black, Isaac exit codes checked, a missing score reported as C29_SCORE_FAIL instead of C29_DONE.
Suggestions taken: seed 7's Isaac PSNR against its 3DGRUT 22.905, settings read back, repeat spread as mean and max, export flags stated.

## Card 30 before (2026-12-09)

Verdict before fixes: do not lock. No held-out leakage; c30_score's rule matched the card (the 0.20 cap binds before the 0.006 margin). Required and applied:
- Arm B now declares two calibration forms (scale, scale with a power) since one scalar cannot undo a curve; the choice is by training PSNR.
- B's gate now compares PPISP output against 3DGRUT's PPISP-on training render on covered pixels, so values above 1 that drive the controller count.
- A's gate checks all 6 views: alignment with the plain LdrColor at 30 dB after a per-channel cubic fit (a stale or unretargeted frame fails), a minimum difference (a plain tone map fails), and lower LPIPS than LdrColor against 3DGRUT's PPISP-on render.
- An empty spg image drops A; any other exception, or the exported RenderProduct missing after a view, stops the card.
- The unimplemented fallback (copying shader prims) was removed from the card. The critic's claim that the package lacks ppisp_usd_spg_auto.usda was checked and is wrong: unzip -l lists it.
- P60: Isaac exit codes, held-out files for each passing arm and a missing score now stop the card.
Suggestions taken: clip at the 99.9th percentile, coverage reported with the 1 dB check, the counting arm printed, c30.sh waits until card 29 has started and exited.

## Card 31 before (independent critic, 2026-12-09)

Twelve findings, all applied before lock.
- **Must-fix:** the launcher logged `$?` after `$(date -u)` had reset it, so every Isaac rc read 0 and the exit-code gate could never fire. The same pattern is in c29.sh and c30.sh, so at close their sessions are checked from their logs instead. c31.sh now captures rc first.
- **Wording:**
  - The hypothesis now claims about 40 percent of the training residual (both fixed: 0.019 or less), not most.
  - A passing pad gate shows the odd width triggers the offset and a 2070 product removes it, not how RTX handles odd widths.
  - A failing gate refutes the two-fault claim for the offset. It does not prove the even width innocent, since a 2070 product could add an error of its own.
- **Pad gate tightened:**
  - The x offset and scale must reach 0.05. The noise floor is 3DGRUT against photos: up to 0.02 px and 0.045 per 1000 px per view.
  - The other four terms (dx per v, dy at cx, dy per u and per v) must stay within 0.05 of the no-pad setting. Base already has a dy-per-v term of -0.086 that the pad is not meant to change.
- **Base reference:** base is re-rendered in the held-out sessions and is the paired reference, because DLSS is temporal and card 31's sessions differ from card 29's. The run stops if the in-session base drifts from card 29's base by more than card 29's repeat spread.
- **Code:**
  - View pairings are matched by name and order, never by a bare zip.
  - A score failure stops the run (P60).
  - One render product is alive at a time.
  - AA and DLSS modes are read back per candidate.
  - The code tarball contents are checked.
  - The 6.0.1 render is capped at 600 s.

## Card 29 after (independent critic, 2026-12-09)

Inconclusive and keep, with nothing falsified. Neither AA arm was scored on held-out views. AA off as set left the renders unchanged, with the same high-frequency content as base, so op 0 most likely never reached the renderer: the read-back proves the value, not the pipeline. The base reading is real: 0.013, positive on every view. Its SE is 0.0025 over 6 views, since the seeds' per-view gaps correlate at 0.987; it is 0.0017 only if the 12 gaps are treated as independent. The bar sits about 1.2 SE under it, so this is a point reading.

Three deviations must be stated:
- **Guard design.** The guard used AA off as the stand-in for all AA, which is why DLAA never reached held-out views.
- **Exit-code check.** It never ran. Its place is taken by the end-of-run files, the absence of tracebacks, and the black checks.
- **Gain.** It was a no-op on 8-bit pixels, so "final" is base.

The post-hoc shift map and diagnosis are training-only, shim-scored, and compare Isaac with 3DGRUT. They motivate card 31 and must not be claimed to close the gap.

Do not claim:
- AA has no effect.
- The gain helped.
- A final setting was tested.
- Isaac matches 3DGRUT.

## Card 30 after (independent critic, 2026-12-09)

Falsified and drop, with cap3m and card 28's setting staying. B fails all three conditions:
- Its LPIPS is 0.2100, above 0.20.
- Its margin is 0.0045, under the 0.006 needed.
- Three views drop more than 1 dB: views 0, 1 and 3, by up to 4.694 dB.

The range prediction holds at its top; the point prediction missed by 0.030.

A was not tested on its merits. Its image matched stock LdrColor at render-noise level, and no positive control was run. Claim only that no PPISP effect reached the image through the HydraTexture read path, never that the exported shaders cannot run.

B tests the fitted transform plus the torch controller, not PPISP auto-exposure on the Isaac camera. Its calibration check is in-sample, and truncation, sub-pixel misalignment and the clip all flatten the log-linear fit. So controller behaviour and calibration error cannot be separated.

Fixes applied:
- Wording: per-view claims use PSNR ranks, not brightness.
- metrics.json: ref_coverage added.
- Evidence: the Kit log greps added.
- The broken exit-code check is stated as a deviation.

Next: park PPISP-in-Isaac behind card 31. Run a positive control for A, and a per-view check of calibrated Isaac HDR against 3DGRUT radiance, only if manip needs exposure in Isaac.

## Card 32 before (independent critic, 2026-12-09)

Verdict: lock after fixes 1, 2, 5 and 6. The selftest, Umeyama fit, centre maths, name matching and arc-length thirds were correct.

1. BLOCKING, wrong recipe: the draft ran the incremental mapper with ground-truth intrinsics, while poses.sh uses global_mapper with self-calibrated PINHOLE. Known focal length removes the forward-walking depth ambiguity and biases toward no drift.
2. BLOCKING, no noise floor: on an 8.8 m walk with zero drift the scorer's spread is 0.04 percent median (0.08 at p95) at 2 mm centre noise, 0.10 (0.21) at 5 mm, 0.21 (0.44) at 1 cm. The predicted 2 cm ATE puts noise at the rule.
3. NON-BLOCKING: the per-third scale is valid; thirds under-read a linear ramp slightly against quarters (2D/3 against 3D/4), favouring no drift.
4. NON-BLOCKING: one 2 m pair per third spreads 0.23 percent from 2 mm noise alone, so it is not the taped check in miniature.
5. BLOCKING: a crash in scoring or the summary could still log C32_DONE.
6. BLOCKING: the watcher killed the parent before the containers and missed a manip run still going past 13 min.
7. NON-BLOCKING: guards for PINHOLE, equal-length names, poses.sh's images.txt parsing, the copied scorer.
8. NON-BLOCKING: no repeat; exhaustive matching may run past 60 min, so log stage times.

Fixes applied before lock:
- 1: primary and only arm is poses.sh's recipe (exhaustive, global_mapper, no camera_params). The ground-truth-intrinsics arm is dropped and listed in limits.
- 2: sigma per axis from the per-third fit residuals, a 1000-draw null on ground truth plus that noise; a scene is over only above both 0.2 percent and its null_p95. Added to the decision rule.
- 4: replaced by the first-10 to last-10 mean-centre ratio per third, reported only.
- 5: drift.json and the summary's exit code are checked; C32_SCORE_FAIL otherwise. model_converter failures stop the run.
- 6: containers (labelled rtos=c32) are killed before the parent; running manip runs count from their last start line. Tested on the box with synthetic logs.
- 7: name-length assert, poses.sh parsing for the model count, scorer presence check. PINHOLE read from cameras.txt is gone with fix 1.
- 8: stage times logged; no repeat, listed in limits.
- Also found while fixing: this COLMAP names the options FeatureExtraction and FeatureMatching, not SiftExtraction and SiftMatching; the draft would have failed at extraction.
- Lead's note: the card declares scope up to 12 m and a linear per-metre extrapolation to 20 m, reported as a model, not evidence.

## Card 32 after (independent critic, 2026-12-09)

Verdict: stopped, no result; the two finished scenes are failed solves, not drift, so the marker-constrained branch does not fire.

1. The smoke_gate makes a manip stop a stop without result. A finished run would not have earned the branch either: the count measures the wrong quantity, and the card had no solve-validity gate (its ATE prediction was the unwritten one).
2. Failed solve: ATE 1.24 and 1.31 m is 12 to 13 times the predicted high; within-third residual RMS 23 and 29 cm, so the path is bent, not rescaled. Electro's end ratios (0.95, 4.2, 5.1) disagree with its local scales, pointing to a collapsed second half. The noise null is fitted on this distortion.
3. Cause: with no EXIF COLMAP starts at 1.2 times the width (about 1090 px, twice the truth) and global_mapper warns it needs a focal prior; rotation averaging then rejects 27 and 22 percent of edges. The final focal errors are symptoms. The fixed principal point (a constant 4.8 degree offset) is secondary.
4. Follow-up is valid as a calibration diagnostic if: the database camera is set to ground truth with prior_focal_length 1; stored two-view geometry is confirmed F-based or re-verified; focal, principal point and extra refinement are off; ATE under 0.1 m and within-third RMS under 5 cm are locked as gates; a self-calibrated rerun from the same database first reproduces 0.17 and 0.85; the mapper runs twice. Add a view_graph_calibrator arm without ground truth (the phone case). A pass shows the drift came from calibration, not that self-calibrated solves hold. Forest matching is not a few minutes.
5. Manip slowdown: 799 s against a mean of 688 s, one run of a different config; memory-bandwidth contention is plausible but not shown. Run mapper steps between manip runs and forest matching only in a manip-free window.
6. metrics.json: drop the drift branch and over list, spread_20m means nothing here; frames are 908 by 515, not 752 by 480; c32.log's "models 2" counts folders, the mapper kept 1; add the solved pose lines.

Applied at close: all of 6 (metrics corrected, pose lines and the focal-prior log grep in evidence, the frame size and model count noted in result.json). The protocol change is the lead's takeaway: calibrate the lens on a ChArUco board and fix it in the solve. 4 and 5 go into the follow-up card.

## Card 33 before (independent critic, 2026-12-09)

Verdict: lock after fix 1. Every "Card 32 after" condition is met; configs 3 and 6 sum to the 15884 pairs card 32's rotation averaging saw, and their inliers come from F and H RANSAC with no intrinsics, so reusing the 1089.6 px database does not bias K or V.

1. BLOCKING, no power at the predicted operating point: on a synthetic 11.5 m walk the null_p95 is 0.0016 at 0.9 cm within-third RMS, 0.0032 at 1.7 cm, 0.0060 at 3.3 cm and 0.0094 at 5.1 cm. The gate admits up to 5 cm, so "none over" could not reject the rule.
2. NON-BLOCKING: a control of "ATE over 0.5 m" sends a still-failing S between 0.1 and 0.5 m to inconclusive; use the validity gate.
3. NON-BLOCKING, poses.sh: under set -e, `matcher && touch matched` does not exit on a matcher failure.
4. NON-BLOCKING: confirm offline what the mapper did: the focal-prior warning gone in K, rejected pairs against 4272 of 15884, the database camera after view_graph_calibrator and whether it rewrote two-view geometry.
5. NON-BLOCKING: guard the arm setup chain; rm -rf the scene dir first so cp -al cannot nest on a rerun.
6. NON-BLOCKING: the watcher should kill the launcher before the containers.
7. Checked fine: the DKE prefix, empty expansions, dirname, cp -al with poses.sh's mv, poses.sh exit 1 still scored, camera field 9, the summary, the 2-CPU limit. Check disk.
8. NON-BLOCKING: declare the branch for K failing on 2 or more scenes; report identical K runs; confirm manip writes "all done".

Applied before lock:
- 1: drift is read only on readable scenes (both K runs valid and null_p95 under 0.002); fewer than 2 readable gives "too noisy to test". In the decision rule and the summary.
- 2: the control passes when S is invalid by the same gate, ATE reported.
- 3: matcher and marker are separate statements.
- 4: each poses.sh arm logs the count of the focal-prior warning, the first rejected-pair line and the database camera and two-view configs after the run (dbcam, tested on electro's database).
- 5: arm setup is guarded and each scene and arm directory is removed first.
- 6: the watcher kills the launcher first.
- 7: free disk is logged at start (166 GB free); undistorted copies are deleted after scoring.
- 8: the K-fails branch is declared; identical K runs are reported; manip's script writes "all done" (predictivity_run.sh line 41).
- Lead's request: card 04's DSLR check (no prior, V, K on the 44 photos at 1920 px) is added, reported only.
- The summary was run on synthetic results for all five branches.

## Card 31 after (independent critic, 2026-12-09)

The conclusion stands: supported, keep dlaa_pad. Every number, hash, gate and the decision rule were recomputed from the evidence and match. Seven findings, all applied in metrics.json and result.json.
- **Should-fix:**
  - The 6.0.1 sentence overclaimed. It now says 6.0.1 renders dlaa_pad within 0.0004 of 6.1, with no 6.0.1 base in this card, the 6.0.1 renders unchecked for size, and one setting reading back None.
  - The hypothesis's "about 40 percent" is now checked: the fixes remove 0.487 of the training residual.
- **Minor:**
  - DLAA's training LPIPS drifted from card 29 (0.0209 against 0.0205) while base repeats exactly. Reported as open.
  - Attribution says the two arms add up nearly (held out and training sums given). Under the base AA mode the pad arm is not the offset alone.
  - The SE treats 12 views as independent; per-seed values are added.
  - 3DGRUT's and card 29's per-view held-out scores are copied into evidence/inputs. The 0.0042 gap and the zero drift recompute from them.
  - Per-view shift fits were not saved. The gate is written on the 6-view mean, so this is recorded, not rerun.

## Card 34 before

Opus critic on card.json, isaac_c34.py, c34.sh and r5.sh's c34_score arm, 2026-12-09. 5 blockers, 6 should-fix, 6 notes.

1. Blocker: card 30 not cited; its arm A already read an exported PPISP product through a HydraTexture and matched plain LdrColor within 0.214 of 255. Applied: cited, with the four deltas named (validation product, camera unedited, root-layer open, viewport HydraTexture).
2. Blocker: no control against plain LdrColor; the smoke could not tell "graph absent" from "graph off scale". Applied: a plain control per view (same Gaussians, own camera, card31 settings), card 30's 0.5 of 255 difference test, a positive control (CRF gammas doubled on view 0 must move the image by 2 of 255), and separate failure reasons.
3. Blocker: cards 28 and 30 say Isaac's HDR is off 3DGRUT's scale (power 0.393), so a running graph may still miss. Applied: stated in the hypothesis; prediction made conditional, with the smoke more likely to fail at the scale check.
4. Blocker: the PPISP Gaussians alone score 0.1838 in 3DGRUT, so the 0.006 bar over card 31 can be met without the graph. Applied: the plain control is scored; the graph is credited only at 0.006 below plain plus the on-against-off check.
5. Blocker: pose read at a USD time code, not the time rendered. Applied: timeline time logged before and after each read, gated at i/24.
6. Should-fix: checks on view 0 only. Applied: all 6 views.
7. Should-fix: authored tone op not checked. Applied: read back and reported, not assumed.
8. Should-fix: 0.006 is not twice card 23's seed spread (0.0021). Applied: cited as card 27's bar.
9. Should-fix: in-place copy of r5.sh. Applied: copy then mv.
10. Should-fix: cutoff checked once before lock waits. Applied: checked again after the lock.
11. Should-fix: Isaac exit code not acted on. Applied: no json stops with the code; Tracebacks logged.
12 to 15. Notes applied: stale outputs removed first; trap matches "20261209-34 isaac" only; camera and viewport re-read at the end; the validation camera checked on CPU before the slot (6 samples, poses exact; arccos misread float32 rounding as 0.115 degree, so the gate uses the chord form).
16. Note not applied: tone selection on the training product needs 3DGRUT PPISP training renders that do not exist; declared in limits.
17. Note applied: budget 25 GPU min; the 0.0042 gap labelled as two-seed paired.

## Card 34 after

Opus critic on the evidence after the smoke stop (positive control 0.176 of 255 against the 2.0 gate). Verdict inconclusive, not falsified; decision drop.

1. That the tone op had no effect on the product fits both readings: LdrColor carries the graph's output, or it carries HdrColor passed through with no graph. With plain black, card 28's tone comparison does not carry over, and the product's USD settings may override carb. Not evidence that the graph runs.
2. The darker image and a power below 1 fit card 30's HDR scale and a pass-through with no graph alike. Several power fits hit the 0.5 floor of the search. Write "off scale, consistent with card 30"; it does not separate the two.
3. From diag.json the product's brightness ranks the 6 views exactly as 3DGRUT's ISP-off render does, not as PPISP or the photos. A power from the means, product against off, is about 2.0 on the 4 unclipped views (1.97, 2.03, 1.99, 2.00) and scatters from 1.1 to 2.97 against PPISP. One fixed curve on ISP-off radiance with no per-view exposure, while 3DGRUT's controller varies by view. Consistent with the graph absent or its controller inert; do not write "graph absent".
4. The positive control edited unconnected crfGamma floats (raw about 0.357). Whether SPG reads them per frame, and how the .cu maps them, is unknown: a hypothesis, not a finding. Report a noise floor from the two tone candidates' view-0 images.
5. Gate bug: plain failed only on an exception; the black check covered the candidates only, so card 30's 0.5 of 255 test ran against a black image. Likely cause: opening the USDZ as the root layer applied its customLayerData render settings while our own camera lacks the exported camera's exposure neutralisation. A harness confound, stated as likely.
6. The Kit log names only the omni.rtx.spg 0.4.0 startup, with no nvrtc, ppisp or compile line. Weak, the log level may hide them.
7. result.json says: smoke failed on the positive control; plain black on all 6 views and missed by the gate; pose, intrinsics and timeline passed; the product sharp, tone-insensitive and following ISP-off per view; not scored, cap3m with card 31's dlaa_pad stays. Not "the graph runs off scale", not falsified, no LPIPS.
8. Drop, and fold the follow-ups into one card.
9. Next card: one boot, view 0, three fresh opens: the original USDZ twice (noise floor), a repacked USDZ whose ppisp_usd_spg_auto.cu writes a constant or 0.25 times its input, and one with the LdrColor RenderVar's connection removed; read LdrColor and HdrColor in each. About 10 GPU min, no plain and no scoring. Before it, the free CPU check: a pixel power fit against ISP-off from 0.3 and its radial residual (the trained vignetting should show if the graph runs).

Applied: all nine. The noise floor and the CPU check ran after the stop (evidence/diag2.json).

## Card 35 before

Opus critic on the draft (2 blockers, 4 should-fix, 4 notes).

1. Blocker: the ISP-off PNGs are raw radiance with no encode, so Isaac's product is radiance decoded as sRGB, not radiance; fed to PPISP as it is the arm fails because of us. Applied: i8 is the exact sRGB encode of the product (card 34's diag3 picks it over a 1/2.22 power on every view); card 34's notes corrected (card 30's 0.393 agrees, it is not contradicted).
2. Blocker: g8 quantised in radiance space while Isaac quantised in decoded space. Applied: g8 is decode, quantise, encode. Smoke now checks the clipped shares (dry run: within 0.0016 on every view).
3. Should-fix: "closer to PPISP than ISP-off" comes almost free through any ISP. Applied: attribution is PSNR to G's own render, i8 against raw, with g8 as the floor.
4. Should-fix: card 31's Gaussians differ from cap3m_ppisp's. Applied: raw (card 34's product, no PPISP) on the same Gaussians; PPISP credited only if i8 is 0.006 below raw. The different alpha masks of the 1 dB rule are in limits.
5. Should-fix: the range check was always true and nothing checked Isaac's view order. Applied: i8 against g8 before PPISP at 33 dB or more on unclipped pixels. Not applied: a separate g8 noise floor (g8 against G is the cost being measured). The 0.006 bar inside the 0.05 per-view spread is in limits.
6. Should-fix: the controller's choices were not logged. Applied: LOG_CTRL in grut_heldout.py keeps exposure and colour per view, and the input's mean on alpha 0.5 or less.
7. Note: isaaclab_ppisp wording overclaimed. Applied: None against 0.0 and weight parity are the port card's first gate; the port must re-encode Isaac's HDR.
8. Note: hypothesis said every view, rule 5 of 6; the gate uses card 25's rerun. Applied.
9. Note: power against sRGB curve. Applied: sRGB, from diag3.
10. Note: arm exit status and r5.sh restore. Applied: each scoring run must leave its mean line; r5.sh and code.tgz restored at the end. Card 35 is folded into one step under one lock that gives up at 23:00 UTC (the lead's box timing).

## Card 35 after

Opus critic on the run (smoke passed; counts and credited).

1. The rule's outcome recomputes: i8 0.1707 under 0.1995, worst PSNR drop 0.52 dB, 6 of 6 views toward G, 0.006 below raw. i8 beats card 31 on every view; view 4 gives 0.44 of the gain. State the concentration.
2. The -0.0348 is card 23's checkpoint carried into Isaac (3DGRUT goes 0.2013 to 0.1648 across the same asset swap; card 31 also had the pad). Credit holds only by the raw control, and most of i8 minus raw is the sRGB encode. PPISP's own LPIPS share is about 0.013 against ISP-off and 0.009 against card 26's seed-42 crf_vig (0.1795; 0.1769 is seed 7), on float radiance; its decisive share is the per-view exposure in PSNR.
3. g8 below G is LPIPS only (PSNR 0.22 dB lower); clipping alone does not explain view 1. Unexplained, with a hypothesis. Report the gap to G (0.0059) beside the gap to g8 (0.0119).
4. Narrow the deploy claim: offline torch PPISP on saved 8-bit renders of the exported camera. The port gates: our own camera reproduces card 34's product; isaaclab_ppisp's controller matches the logged exposure within 0.01 EV and prior 0.0 acts as None; a positive control above a noise floor; the float re-encode matches i8; judged against card 31's bar.
5. Prediction table: the i8 point miss is the g8 miss.
6. Must not say: PPISP lowers LPIPS by 0.161; Isaac within the bar without the g8 figure; 8-bit or clipping improves the render; live, deployed or robot camera; the twin's look is now 0.1707; isaaclab parity; ready for manip.

Applied: all six; the notes open with the critic's framing.

## Card 33 after (independent critic, 2026-12-10)

The conclusion stands: CALIB kept, no valid self-calibrated solve, the scale over the rule on both readable scenes, verdict falsified with decision keep. No blocking finding. Every number, hash and branch was recomputed and matches; summary.py is byte-identical to the block in c33.sh, and rerunning it with -i on the saved JSONs is legitimate.
- **Should-fix (all applied in result.json):**
  - The null treats per-frame residuals as independent; SfM residuals are smooth, so null_p95 is optimistic. A rough bound (2 x within-third RMS over third length) gives about 0.35 and 0.19 percent; both spreads still exceed it.
  - "Drift" overstates the shape: the per-third scales step up early in the walk. The 20 m line assumes linear drift and is now called a model only.
  - Forest's walk is not nearly straight (last third 0.83 m end to end). Recorded as a correction to the card's limits.
  - Card 04 note reworded: card 32's no-prior command does not reproduce the 11-26 figure; V does.
  - The repeat measured nothing (1e-13 m on delivery_area), and K_runs_identical uses exact equality. Stated.
- **Open:** if the markers that constrain the solve are the ones measured, the four ratios agree by construction. Raised with the lead; poses.sh has no marker-constraint path yet.
- **Minor:** the poses.sh exit also stops recon.sh, r3.sh and still-photo captures where V worked; the decision's scope is spelled out; the CPU overrun is disclosed.

## Card 37 before (independent critic, two rounds, 2026-12-10)

Round 1, verdict rework:
1. BLOCKING: the noise-floor gate fails by arithmetic. 1.5 mm of tape noise on a 1.7 m length alone is about 0.17 percent at p95.
2. BLOCKING: moving markers with their nearest camera is unsound. Markers sit 0.5 to 4 m from the cameras that see them, and even the true scale field left 0.08 to 0.30 percent.
3. BLOCKING: the gates were recorded but never asserted.
4. NON-BLOCKING: the anchors did not reproduce their own constraining lengths.
5. NON-BLOCKING: "C below U" needed a margin.
6. NON-BLOCKING: the prediction was optimistic.
7. NON-BLOCKING: the visibility settings were optimistic.
8. NON-BLOCKING: the ATE wording did not match the rule.
9. NON-BLOCKING: the poses.sh hook had rerun, file-copy and exit-code problems.
10. NON-BLOCKING: the non-keep branches did not name constrained BA.

Round 2, verdict lock after fixes. All ten fixes were confirmed in the code, and the oracle frame change was confirmed correct.
- BLOCKING: the selftest and the constraint check had to be real gates.
- BLOCKING: branch (3) named three tests, but only two applied.
- NON-BLOCKING: anchor each length at the frames that observe its markers.
- NON-BLOCKING: poses.sh should pass non-3 failures through.
- NON-BLOCKING: make read_model assert unique file names.
- NON-BLOCKING: describe O as "centres at ground truth".

Applied before lock:
- Round 1:
  - Floor computed in the smoke and reported, not gated. The decision is on a noise-free pass.
  - Markers and points re-triangulated from the moved cameras.
  - Oracle arm O added with its own branch.
  - Asserts added.
  - 5 refinement passes added.
  - At least 5 of 8 folds now required.
  - Prediction revised.
  - SEEN_M 2.5, markers 2 m ahead and 0.6 m below.
  - Limits extended.
  - poses.sh fixed.
  - Constrained BA named in every non-keep branch.
- Round 2:
  - selftest() and the constraint assert run in c37.py.
  - Branch wording fixed.
  - Anchor moved to the mean arc of the observing frames.
  - poses.sh passes non-3 failures through.
  - read_model asserts unique names.
  - O reworded.
  - The new anchor made the selftest's linear-drift L3 margin 0.35 of U's error, so the selftest bar went from 0.3 to 0.5.

## Card 38 after (independent critic, 2026-12-10)

The conclusion stands. Branch 4, falsified and drop all follow from the locked rule. Every number, both hashes and the poses.sh revert check out, and the run is valid: the arms use paired draws, the shared solves are declared, and the oracle frame is correct.

**Should-fix (applied):**
- The protocol said walked captures should be expected to fail, which branch 4 does not license. It is now a factual note, and it says what to do after a second failed reshoot (hold the capture and report it).
- The noise sentence borrowed card 38's floor, which is a different measurement. That clause is removed; the 0.075 percent and 1 in 130 figures stay.
- The oracle's forest L4 error is now called unexplained.
- The ATE wording now names all four forest folds getting worse and delivery_area getting better.

**Minor (in the notes):**
- The drop turns on one fold, which is also C's only loss.
- Two folds miss the rule by about 1e-4.
- The ATE test can only penalize C; the next card should compare path quality symmetrically.
- The protocol does not say which length to hold out.

## Card 39 before (Gemini Neon, 2026-12-10)

Verdict: lock after fixes. Confirmed correct: the residuals, the weighting and every entry of the sparse Jacobian pattern; the B0 ratio algebra (held ratio over uniform, minus 1); U's start scale uses only the three constraining lengths; the 5 noisy draws match card 38's first 5.

1. BLOCKING: the held-out markers' exact image tracks enter the BA, and B0 is not a plain BA, so branch (3) could name the wrong cause.
2. BLOCKING: branch (3) contradicted itself, B against B0 had no fold-count bar, and a working B0 could fall into branch (4) when B fails the ATE test.
3. BLOCKING: no gate on the constraining-length residuals; delivery_area's smoke already left 1.8 mm at a 1.5 mm sigma.
4. SHOULD FIX: the noisy BAs and the smoke skipped the solver-status gate.
5. SHOULD FIX: B0's start scale reads three tapes.
6. SHOULD FIX: the B0 ATE gate came after a probe that chose the point count; the ATE test was asymmetric between B and B0.
7. SHOULD FIX: the predicted ranges were too wide to inform.
8. NOTE: the selftest started from exact rotations; merge dropped params and did not check for missing scenes.
9. NOTE: compare the noisy B with C and U on the same 5 draws; forest's walk is not nearly straight; poses.sh would need the rest of the points re-triangulated.

Applied before lock:
- (1) In part. All 8 markers' image observations stay in the BA, because only the tape is held out and a real capture detects every marker; card 38's C and U also triangulate the held-out markers from their views. The limits now say so and that the noise-free tracks are exact. Added B0_plain (no marker terms, markers triangulated afterwards) and reworded branch (3) as a BA with the marker observations, naming a plain BA only if B0_plain also passes.
- (2) Branches rewritten in order (1) to (4), with B below B0 on at least 5 of 8 folds in (1) and (2), and (3) as "otherwise, if B0 beats C by median and 5 of 8 folds". Added B0_below_C_folds to the summary.
- (3) Gate: B holds every constraining length within 0.1 percent on the noise-free pass. Forest's first smoke left 4.6 mm on a constraining length at a 1.5 mm sigma, so SIGMA_TAPE_M went to 0.5 mm and both scenes were smoked again.
- (4) Status asserts on every noisy BA and in the smoke.
- (5) Not applied. The scale cancels in B0's ratio and ATE, and the same start as B keeps B against B0 controlled.
- (6) The limits call the B0 ATE gate a regression guard and flag the fixed 12000-point cap; ate_B over ate_B0 is reported.
- (7) Ranges narrowed (B 0.001 to 0.006, B0 0.002 to 0.0075, folds 3 to 7, 4 to 8, 1 to 5).
- (8) The selftest perturbs rotations by 0.01 rad and also runs with no markers. It now starts at the walk's mean scale, as c39 starts B at U's scale; at the 0.5 mm sigma a half-scale start stalled at 1000 evaluations. merge asserts both scenes and equal params.
- (9) C and U are scored on the same 5 draws; the limits fix the walk wording and note the re-triangulation.

## Card 39 after (Gemini Neon, 2026-12-10)

The conclusion stands with fixes: branch 2, falsified, pipeline unchanged. All gates, the code at the lock, every metrics value and the evidence hashes check out; the relaunched run reproduces the 0.5 mm smoke on L2 exactly.

**Should-fix (applied):**
- Three per-fold numbers in the notes were misquoted (forest L2 and L3); corrected.
- "B0 has the best interior median of any arm" was false (O and B0_plain are lower); now names B0 and B0_plain against B and C.
- "The marker tracks add little" held on forest only. On delivery_area they carry B0's ATE gain (0.993 to 0.901) and slightly worsen its held-out error on L2 and L4; now stated per scene.
- The interior reading is a 2 against 2 scene split; the protocol, report and notes now say so instead of stating it for interior lengths in general.
- The noisy figure is a mean of fold medians, not a median; reworded in the report.

**Minor (applied):** the protocol's ATE sentence is now past tense and scoped to the two noise-free walks; ate_B over ate_B0 (up to 1.070) is in the notes.

## Card 40 before (Gemini Neon, 2026-12-10)

Verdict: lock after fixes. Confirmed: no held-out tape reaches B, B0, C or U (B's start scale included); ba() reads the tape sigma at call time; the 0.5 to 0.25 mm change is not a confound inside card 40.

1. BLOCKING: branch (2) called a B0 win "not the bundle adjustment" and B0 "lighter", though B0 is the same bundle adjustment; B0_plain was dropped.
2. BLOCKING: branches (1) to (3) sent valid outcomes (B at or under the rule but failing a fold count, ATE or a tie; U under the rule) into branch (3)'s false claim; branch (1) lost card 39's B-below-B0 fold bar.
3. BLOCKING: C had no constraint check, no ATE and no smoke on the coupled chain, though branch (2) could pick it.
4. BLOCKING: on short segments the held-out ratio mixes walk drift with triangulation error, and O was neither in the rule nor enough alone.
5. SHOULD FIX: the selftest ran at 0.5 mm; 0.25 mm overweights 1.5 mm tape noise.
6. SHOULD FIX: predicted ranges too wide; no predictions for C, B0, O or ATE.
7. NOTE: within-rule shares for C and U, more summary fields, merge guards, the marker-placement wording.

Applied before lock:
- (1, 2) Branches rewritten in order: (1) keep B, now also below U and below B0 on 5 of 8 folds; (2a) U or a qualifying C under the rule; (2b) B0 under the rule, naming the plain one if B0_plain is too; (2c) B under the rule but failing a condition of (1); (3) every arm over the rule, split by m_O. B0_plain is back.
- (3) C's constraint error and ATE are reported per fold, and C qualifies in (2a) only with its constraint error under 1e-4 and its ATE within 1.1. Not a gate: a C problem should not stop the B result. The smoke shows C holds its five lengths exactly on both scenes.
- (4) Branch (3) reads m_O: over 0.001 it blames the short segments, not the chain. The ground-truth triangulation gate (1e-6 m) and a per-fold noise floor (p95 of 200 draws on ground-truth cameras) are added. The limits say O bounds C and U, not B and B0.
- (5) The selftest now runs at 0.25 mm and passes; the hypothesis names the sigma; the limits say the sigma must be revisited under real tape noise.
- (6) Ranges narrowed (fold counts 3 to 7) and predictions added for C, B0, O and ATE; note2 now matches the value.
- (7) All applied.

## Card 40 after (Gemini Neon, 2026-12-10)

The conclusion stands with fixes: branch 1, supported, keep. Code at the lock, every gate, the evidence hashes and both checks hold; the laptop run reproduces the locked smoke exactly and card 39's box inputs to 8 or more digits.

**Should-fix (applied):**
- The protocol and the report still spoke of four lengths and three ratios in the acceptance step, the noise note and the state bullets; all now describe the six-length chain, and the noise note is scoped to 5 m lengths with card 40's floor for short ones.
- The taping step lacked guidance for a real site; it now asks for a clear tape path, lengths as long as the site allows, and the marker IDs with each reading. The drift check no longer blames uniform scale once the MARKERS step exists.
- The protocol's card 40 summary now names its scope (stand-in markers, 1.1 to 3.5 m lengths, two ETH3D walks), the noisy pass and the tape weight still to set, and names the failed controls correctly (C used the distances).
- The report entry now gives B0_plain, the worst miss, the paired noisy numbers and the limits; the result notes add the scope and the sigma against the tape noise.

**Minor (applied):** C's constraint error in metrics.json kept as 1.5e-09 instead of rounding to 0.

## Card 41 before (Gemini Neon, 2026-12-10)

Verdict: three blockers, then lock. Card 41 is an integration benchmark (Smart Factory log replay in the delivery_area splat in Isaac Sim), reviewed as a method card.

1. BLOCKING: the timeline was never configured; a new stage loops at end time code 100 and 24 codes per second, so a 90 s replay would wrap, and the first update after play can advance 0 s.
2. BLOCKING: marker colours (0.1, 1.0, 0.1) and similar lose their dominance after the sRGB curve (green share 0.59 under a 0.6 rule), so tracking would see nothing; the selftest painted ideal sRGB colours and could not catch it.
3. BLOCKING: c41.sh exited 7 before writing c41_out.tar.gz, so HTCondor would hold the job instead of retrying; c41.sh lacked +x; c41.sub lacked +is_resumable.
4. HIGH: check 3 (activity durations in the video) passed by construction, since frame times were copied from the input rows; ffmpeg's exit code was not read.
5. HIGH: rigid bodies used a rotateZ op, so a USD read-back could not show a tilt.
6. HIGH: the workpiece was placed and switched to dynamic in the same update.
7. HIGH: an unseen workpiece at the start dropped it from the unload window (ending it at the carriage's 46.4 s, not 47.25 s, against a log window that never loses it); one jittered frame could move a window end.
8. HIGH: a lag probe that was never seen returned a lag of 29 silently.
9. MEDIUM: card says a 60 by 50 by 30 mm tray, code builds 60 by 30 by 50.
10. MEDIUM: the card's smoke rule (black frame, spare never moves) was not in the code.
11. MEDIUM: card said 30 fps tracking, code tracks 60 Hz; tar contents misnamed.
12. MEDIUM: slide and tilt gates read only the last frame; spare slide ungated; the spare's surface taken at its start, not where it stops; the composite's inside box padded by 40 px.
13. MEDIUM: "reconstructed floor collider" without saying v0.3 fills parts of the floor with a plane.

Applied before lock:
- (1) Stage and timeline at 60 codes per second, start 0, end far past the run, looping off; one update after play before row 0; check 2 still gates every update at 1/60 s within 1e-6 s.
- (2) Pure primaries; tracking by channel dominance (colour channel more than 40 above the others and above 60); the selftest now paints lit primaries (210 against 120) and checks a warm grey is not red.
- (3) The tarball is written before exit 7; +x; +is_resumable.
- (4) ffprobe reads the encoded file's frame count and rate; check 3 needs them to match the frames written at 30 fps and computes durations in that timebase. The card now says check 3 tests the file's timebase and check 4 tests that each frame shows its row.
- (5) Cylinders carry translate and orient ops; every pose records its source (PhysX or USD).
- (6) The workpiece keeps its last kinematic pose at the release row (75.583 s) and turns dynamic on the next update (75.600 s).
- (7) Each window end is found on its own (an unseen rest position drops only that end); 3 consecutive samples are needed; log samples where the render missed the marker are left out on both sides. The selftest covers an unseen start and a jittered frame.
- (8) A probe never seen exits 4 (smoke); the lag spread is recorded.
- (10) Exit 4 on smoke failures: probe never seen, black frame, spare never moves, encoded frame count off.
- (11) Card text: 60 Hz frames before the overlay; tar holds twins/delivery_area/v0.3/twin.json.
- (12) Largest plan displacement and largest tilt after release (workpiece) or after 0.5 s (spare); spare slide gated at 5 mm; surface fitted where the spare stops; inside fraction over the unpadded box, outside over the box grown by 40 px.
- (13) Checked: v0 and v0.3 colliders have the same 2259 vertices in the factory's 0.9 m square and the same 25 near the spare (std 1.6 and 0.4 mm), so neither fill touched this floor; the card says so.

Answered, not changed:
- (9) The code matches the page (three.js BoxGeometry(0.06, 0.05, 0.03) is 60 wide, 50 tall, 30 deep, top at 45 mm); the card text now spells out width, depth and height.

## Card 41 after (Gemini Neon, 2026-12-10)

Stands with fixes. Neon re-verified the evidence hashes, the video frame count and rate, the composite from the two PNGs, the motion windows from tracks.npz and the lag alignment; it confirmed run 1's workpiece jump as T applied to its twin pose, and that the amendment commit landed before run 2 started. Eight issues, all applied in result.json and the report:
1. Keeping on run 2 departs from the locked rule (a rerun was allowed only for checks 2 or 3): now stated as a deviation, with why (run 1 never rested the workpiece on the tray; no check or gate changed).
2. Playing the timeline before the warm-up moved check 6's "after 0.5 s" window to 3.2 s, so the spare's 0.0 slide reads a resting body: reported, with its landing offset from the drop point (0.117986 mm) as the measure of the fall.
3. Run 2 ran on a Blackwell RTX PRO, not an L40S: corrected.
4. The CC BY 4.0 attribution for the Smart Factory log and the ETH3D notice were missing from the report: added.
5. "Looks clean" for the 1.2 m view overstated it: now "readable with wispy floaters".
6. Workpiece slide was measured from the first dynamic update: the slide from the release pose (0.004961 mm) is added.
7. Run 1's timing called "the same": now "similar", with its lag 3 and its odd settings read-back (tone map 6, anti-aliasing 3) noted.
8. The activity duration above its predicted high and the tray's zero-drop hold now appear in the report. Not done: CHTC job logs for the GPU minutes stay on the submit node.

## Card 42 before (Gemini Neon, 2026-12-10)

Verdict: three blockers, then lock. Neon confirmed the copied executor matches isaac_factory.py, that the stretch is exact on all three plans (each grip fires once, never faster than the source), and that the even-width products and the 1280 px intrinsics agree with the OpenCV projection to 1e-13 px.
1. BLOCKING: surface_z kept vertices with |z| below 0.3 m, written for the twin frame, but the job passes cell-frame vertices whose floor is at -0.75 m, so the spare would spawn 0.8 m up and check 4 would fail on the fit, not the physics.
2. BLOCKING: the orange rack decks and card 21's orange tray pass the red test after the sRGB curve, inside the 120 px box at every station.
3. BLOCKING: check 3 compared window ends at 1.5 px on a 30 Hz track; stretched lifts move only 3 to 6 px/s, so a 1 px centroid shift from the fingers moves an end by 0.2 to 0.3 s, and the RTX lag (1 to 3 updates on card 41) was not handled.
4. The workpiece spawned inside the belt-end box during warm-up and the composite stills.
5. No settle after the reset before timing starts and the spare drops (isaac_factory.py settles 30 updates).
6. Rack and oven colliders 15 to 17 cm from the hand's axis; the Neon plans do not know them.
7. Two full-resolution products alive at once; grab did not check the frame size; a video-camera failure would retry as a Vulkan failure.
8. Check 2 read only the schedule's index arithmetic and passed with no steps; ffmpeg's exit code ignored; an empty ffprobe reply would raise.
9. The background metric masked out the cell's box, where floaters matter most; luma within 25 is loose; mean-ratio gain is biased by clipped lights.
10. "Industrial-size cell" overclaims a 0.5 m cobot workspace; reconstructed and authored parts not listed; the site lies outside twin.json's laser-checked free_floor and the collider's provenance there was not checked.
11. Fps and ffmpeg failures belonged in the smoke gate; check 6 duplicated it; identical close and wide predictions.
12. Spare tilt took |cos|, hiding a flip.
13. The belt predicate latches through the idle gap, not only step 1.
14 to 17 (minor): --score usage, budget update count, number mismatches, conveyor overlap with the belt end, spare hidden behind the tray in the close view.

Applied before lock:
- (1) surface_z works in the cell frame around the floor at -0.75 m and asserts at least 3 vertices; the selftest fits a cell-frame floor.
- (2) No authored colour is red-dominant (stations steel, grey and dark; decks ochre); the red test is pure red (R above 80, G and B below 25); the selftest checks every authored colour at 0.3 to 1.5 times the light, a photographed red and orange.
- (3) Every update is tracked (60 Hz; the video stays 30 fps). Check 3 now fits the time shift between the rendered and the simulated pixel tracks over the moving samples the render sees, with one constant offset, and gates the shift at 0.1 s and the median error at 3 px, needing 30 moving samples in at least one view per seed and state. The RTX lag is inside the shift, so it needs no probe. The selftest finds a 3-update lag on a 6 px/s track with 0.7 px noise that is unseen a third of the time, keeps it under an offset, and finds a 0.3 s lag.
- (4) The workpiece starts on the warehouse slot; boxes are set to their yaw at creation.
- (5) 30 settle updates after the reset; the spare drops after them.
- (6) Rack and oven fronts moved to 0.85 m from the base (colliders kept; the site check repeated: no collider point inside them).
- (7) One full-resolution product at a time; grab checks the frame size; the video cameras exit 4.
- (8) Check 2 needs both steps and that the simulated workpiece moves (above 1 cm/s) only inside the logged steps grown by 0.1 s; ffmpeg's code, frame count and 30 fps are smoke; the ffprobe read is guarded.
- (9) Scored over three masks (full, cell box, outside the grown box) with a median gain over unclipped pixels: per-channel agreement within 20, the share of 16 px tiles with SSIM of at least 0.7, and PSNR. Card 31's 3DGRUT renders score 0.87 and 0.92 outside the box on it, which sets the predictions.
- (10) The card says bench-height cell with industrial-size equipment, lists reconstructed and authored parts, and states: v0 and v0.3 colliders are identical within 0.45 m of the site and the spare (original TSDF), the spare lands inside free_floor, the base 4 cm outside it in the roofed area that has no laser ground.
- (11) Smoke and checks aligned with the code; per-view predictions; a seen-fraction prediction.
- (12) Signed tilt.
- (13) Card wording: rested on the belt end before step 2 picked it up (manip's predicate unchanged).
- (14 to 17) Usage fixed; budget at about 5600 updates; numbers aligned; conveyor starts at 0.585 m; the spare moved to cell (0.3, 0.3), in sight of both views on every seed and on the laser-checked floor.

## Card 42 after (Opus fallback, 2026-12-11)

Neon failed to start (rc 55), so the review ran on the Opus critic as neon_review.sh says. Verdict: the locked rule is applied correctly (falsified, drop, checks 1 and 3), and both amendments are legitimate. Amendment 1 is a rename before the scored run. Amendment 2 changes nothing, since every box value was already a whole number. Ten issues, all applied in result.json, metrics.json and the report:
1. "Let go at 82.2 s" was wrong: the gripper opened on schedule at 81.78 s at tray height, 0.34 m off the tray. The workpiece had come within 0.072 m of the tray at 77.25 s, then moved away during the descent.
2. The check 3 diagnosis rested on the seen fraction, which counts frames with no red at all. The stronger evidence is in the tracks: at 7 to 8 px/s, 1 px reads as about 0.14 s; the residual shifts 2 to 3 px between resting and carried; and fits per moving segment disagree in sign. So the estimator's single offset is the problem. Before item 3 named it.
3. The wide-view claim cited a post hoc vertical-only fit: now the gated wide fits, plus seed 2's wide transport at -0.1 s (on the gate). The vertical-only fits are dropped.
4. The seeds 0 and 1 tracking comparison was not traceable: poses for all seeds and diagnose_c42.py (schedule rebuilt from an approximate start) are now evidence.
5. Seen-fraction predictions were unreported. Wide unload 0.264 to 0.288 is below its 0.3 low.
6. "Touched none" overstated it: now "no contact visible, fall ballistic, contacts not logged".
7. The elbow configuration differs already at the belt pick (66 s), before the swing.
8. Composite wording: sharp away from the frame edges; the wide foreground floor is streaked.
9. Background gains reported (0.987 close, 0.657 wide).
10. Licenses: Kit and RTX exception and Neon-written plans added.
