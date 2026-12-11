# recon division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/recon.md`).

### State of the Isaac twin (2026-12-10, after cards 29 to 40)

**Measured.** delivery_area cap3m.usdz: LPIPS 0.2013 and PSNR 23.412 in 3DGRUT (card 07, seed 42; seed 7 gives 0.2043). In Isaac 6.1.0-rc.26 it scored 0.272 with default settings (card 27) and 0.2144 with the Linear tone map and sRGB encoding (card 28, manip's current setting). Card 31 adds DLAA and an even-width render product to that setting: held-out LPIPS 0.207 over seeds 42 and 7, a paired gap to 3DGRUT of 0.0042, under the 0.01 bar. Manip's Isaac 6.0.1 renders it within 0.0004 of 6.1 (0.2059 on seed 42). Manip switches after its card 20, whose sealed runs keep card 28's setting. The collider is within 5 cm of the laser on 0.8021 of points (card 02). The floor still fails check_twin: holes 0.0321 after the raster fill, but max crack 0.39 m against the 0.03 m bar (card 11). Courtyard reaches LPIPS 0.1982 in 3DGRUT (cards 20, 24), but its floor leaves holes 0.4702 and a 0.75 m crack. Neither twin ships. PPISP (0.1638 in 3DGRUT, card 23) has no working path into Isaac: no fixed post-process replaces its per-view controller (card 26), and neither the exported shaders nor the torch controller on Isaac's HDR beat cap3m (card 30).

**What closed the Isaac gap** (0.013 to 0.0042, cards 29 and 31):
1. Noise: ruled out. Seed 7 repeats seed 42's gap (0.013, every view positive), and a repeat render matches exactly.
2. Tone: ruled out. The best global gain on training views is 1.0004.
3. DLSS softening: fixed with DLAA, most of the held-out gain.
4. Odd-width offset: fixed. A 2069 px render product puts Isaac 0.52 px right with a 0.52 per 1000 px horizontal stretch; a 2070 px product cropped back removes it (the two fixes add up nearly).

**What is left** (0.0042, 8 of 12 views still above 3DGRUT), cheapest test first:
1. A vertical stretch of about 0.1 px per 1000 px in every Isaac setting, above the 0.045 noise floor and untouched by both fixes.
2. Compositing order (scout's 3DGRT card) and RTX tracing against 3DGUT's rasterizing.
3. The NuRec float16 export.

**What a new capture of the floor needs.** ETH3D can't be recaptured, so the fix is our own site, shot to `docs/capture_protocol.md` with the plan in `docs/research/floor_recapture_plan.md`. Decided since the last state:
- Free-floor reference: a hand survey in the frame of printed markers, since the collider and camera-path floors failed (cards 21, 22).
- Scale and drift: a chain of six taped lengths marker to marker along the walk; five set the scale and one interior length is held out against 0.2 percent. The phone's own scale is never used.
- Lens: calibrated on a ChArUco board before the walk and fixed in the pose solve, because self-calibration on a walk bent the paths by over 1 m (card 32). With the lens fixed, 2 of 3 walks solve to about 1 cm, and poses.sh now requires the calibration (card 33).
- Scale check: the protocol first held out one of four taped lengths. Calibrated walks change scale past the rule (card 33). A scale field from the markers after the solve was dropped (card 38), and so was a bundle adjustment with three taped distances as constraints (card 39). A chain of six lengths marker to marker along the walk, as constraints in that bundle adjustment, meets the rule on the median (card 40), so the protocol now tapes the chain; wiring it into poses.sh is next.
- Walk: with the ultra-wide lens one pass per lane meets the floor rule on an empty floor in simulation (scout's floor rule check).
Still missing before a shoot: the 3 m and 30 degree limits and the marker ratio check in `visibility_check.py`, and the lead's call on a site and a person.

## 20261210-42-industrial-cell-arm

Tried: card 41's scene rebuilt as one cell at real size. Card 21's station layout (Fischertechnik times 2.247, 0.5 m around the base) sits on a 0.75 m pedestal, so the work surfaces are at 0.83 to 0.95 m, standard bench height (0.9 m). Behind it stand a 2.25 m shelving rack, a 0.73 m long conveyor and a 1.6 m oven housing. Manip's Franka replaces the crane and gripper and runs card 21's Neon plans for seeds 0, 1 and 2 with isaac_factory.py's executor. Each step is stretched to its logged duration (48.334 s, 34.772 s), and step 2 starts at its logged 52.874 s. The cell stands at twin (-4.25, 1.0), filmed from two held-out capture cameras: DSC_0699 (close) and DSC_0715 (wide, the corridor around the cell). A spare workpiece drops onto laser-checked floor where the collider is the original TSDF. Isaac Sim 6.0.1 on a CHTC L40S.

Predicted: 3 of 3; step timing within 0.0073 s; render lag 0.05 s; spare -0.2 mm from the floor; background agreement outside the cell 0.8 (close) and 0.75 (wide).

Observed (cluster 9479460): 3 of 5 checks pass.
- Arm: seeds 0 and 1 place the workpiece on the oven tray; seed 2 fails (in_zone and resting false). Seed 2's elbow was already low and out to the side at the belt pick (66 s), unlike seeds 0 and 1. Its error to the commanded target grew from 72 s (median 91.6 mm over 72 to 76 s against 21.3 and 23.3 mm), the workpiece came within 0.072 m of the tray at 77.25 s, then moved away during the descent. The gripper opened on schedule at 81.783333 s at tray height but 0.343 m off the tray, and the workpiece fell to the floor. No contact is visible and its fall is ballistic, but contacts and joint angles were not logged, so the cause stays open. Method: `evidence/run/diagnose_c42.py`.
- Timing: each step lasts 48.333333 s and 34.766667 s, step 2 starts at 52.866667 s (largest error 0.007333 s, the 1/60 s quantisation), every update advances 0.016667 s, and the workpiece never moves outside the logged steps.
- Render timing fails as locked: the close view's unload fit reads the render up to 0.183333 s ahead of the simulation (gate 0.1 s), on every seed. The evidence points to the instrument, not the render. Both views come from the same updates, and the wide view's unload fits are 0, -0.016667 and 0 s. In the close view the fit's single offset does not hold: fits per moving segment with their own offsets disagree in sign (seed 0: -0.133333, 0.016667, -0.016667 s; seed 2: 0.016667, -0.05, -0.283333 s). Hand occlusion of the workpiece fits the direction; not proven. The before review named this risk (item 3), and the lock-time fix covered only a constant offset. Wide seed 2 transport fits -0.1 s, on the gate, during the failed transport. Seen fraction in unload: 0.506 to 0.564 close (predicted 0.8) and 0.264 to 0.288 wide (predicted 0.7, below its 0.3 low).
- Spare: falls 29.930856 mm and rests 0.069085 mm from the fitted floor, with 0.0 mm slide and 0.11514 degrees tilt.
- Composite: 0.469528 (close) and 0.309266 (wide) of the cell's box change when it is shown, 3e-06 outside at most. The cell stands on the floor and the garage is sharp away from the frame edges; the striped pillar at the close view's edge and the wide view's right edge smear, the wide foreground floor is streaked, and the authored equipment is untextured.
- Background against the photos, outside the cell box: 0.86832 (close) and 0.904974 (wide) of pixels agree within 20 levels, 0.880512 and 0.882183 of 16 px tiles have SSIM of at least 0.7; inside the cell box 0.979752 and 0.941087 agree. The exposure gain to the photo is 0.987281 close and 0.657008 wide (the Isaac render is brighter in the wide view, possibly the tone map read back as 6).

Reconstructed: the splat, the floor height and the floor under the spare. Authored: pedestal, stations, rack, conveyor, oven, arm, workpieces, lights. Motion: card 21's Neon plans through manip's executor, stretched to the log.

Evidence: `experiments/recon/20261210-42-industrial-cell-arm/evidence/run/seed_00_close.mp4`, `seed_00_wide.mp4`, `seed_02_close.mp4`, `with_cell_close.png`, `with_cell_wide.png`, `seed02_drop_close_t76_to_82.jpg`, `elbow_seeds012_t66_70_74.jpg`, `c42_isaac.json`, `c42_score.json`; amendments in `amendments.md`.

Drop as locked (checks 1 and 3 fail; no rerun under a changed rule). Kept from it: the scale, site and capture-camera views read as one scene; step timing, the spare on the reconstructed floor and the composite pass. Next: log joint angles and contacts and find why seed 2's arm configuration fails the swing (a manip question about the stretched executor), and time the render with a marker the hand cannot cover, or per segment. Attempt 1 (9464511) stopped at stage setup on invalid USD names, fixed as amendment 1; the scorer's integer cast (amendment 2) went in before the background score was read. GPU: 17.866667 minutes, 16.3 of them in the scored run. The settings read back tone map 6 and anti-aliasing 3 against the 1 and 4 the job set, as in card 41's run 1.

Licenses: ETH3D delivery_area, CC BY-NC-SA 4.0, internal only; Smart Factory event log (Malburg et al., Figshare 20130794), CC BY 4.0 (step names and timing only); Isaac Sim and the Franka assets Apache-2.0, Kit and RTX under the Isaac Sim additional software license (the lead's recorded exception, render only). Card 21's plans were written by Gemini Neon.

Needs from others: manip, a look at seed 2's transport in the stretched executor (joint state at log 66 to 82 s).

## 20261210-41-smartfactory-isaac

Tried: the Smart Factory log case WF_111_0 ("Unload from High-Bay Warehouse", then "Transport to Oven") replayed inside the delivery_area splat in Isaac Sim 6.0.1 on CHTC GPU nodes (run 1 on an L40S, run 2 on a Blackwell RTX PRO). Background: cap3m.usdz (card 31's Isaac-ready 3DGRUT scene) with the v0.3 TSDF collider, unfilled. The three stations stand on the reconstructed floor at tabletop scale, at the median collider floor height (-0.002339 m). The crane, gripper and workpiece follow minilab's replay sampled at 60 Hz. The workpiece turns into a PhysX body at release onto the oven tray, and a spare workpiece drops onto the floor collider. The render is an RTX camera video plus stills, timed from pixels against the log.

Predicted: largest timing error 0.04 s (0 to 0.1); update lag 2; workpiece 0.5 mm from the tray top; spare 1.0 mm from the floor.

Observed (run 2, cluster 9462232): all 7 checks pass.
- Timing: the largest motion-window error is 0.05 s (unload starts 0.05 s late, transport ends 0.016667 s early). In the encoded video the states last 48.333333 s against the log's 48.334 and 34.733333 against 34.772 (largest 0.038667, above the predicted high of 0.034, under the 0.1 gate). Every update advances 0.016667 s; 2720 frames at 30 fps, none black; lag 1.
- Rest: the workpiece ends 0.000268 mm from the tray top and the spare falls 30.174398 mm, ending at -0.173878 mm from the fitted floor (below it), 0.117986 mm in plan from its drop point. It settles before the replay starts at 2.7 s, so check 6's window after 0.5 s starts at 3.2 s.
- Composite: 0.305216 of the pixels in the factory box change, 0.0 outside.

Run 1 (cluster 9462098), reported as it came: 6 of 7, with a similar largest timing error (0.050001 s, lag 3) and floor rest (-0.173955 mm). The workpiece check failed at -49.558826 mm because PhysX applied the factory transform twice when the workpiece turned dynamic. The fix (rigid bodies under /World) went in as a card amendment before run 2 started. The locked rule allowed a job-fix rerun only for checks 2 or 3, so keeping on run 2 is a stated deviation: run 1 never rested the workpiece on the tray, and no check or gate changed. Two earlier attempts gave no camera frame: the rgb annotator stays empty until the timeline plays.

Reconstructed: the splat, the floor collider and the floor height. Authored: the stations, the oven tray, bucket, gripper, workpieces, lights and camera. Motion: the logged replay.

Evidence: `experiments/recon/20261210-41-smartfactory-isaac/evidence/run2/c41_replay.mp4`, `still_handover_t61.png`, `c41_isaac.json`; run 1 in `evidence/run1/`; amendments in `amendments.md`.

Keep: the splat plus collider twin carries a log-driven task at log time. Limits: the tray is authored and the release is a zero-drop hold by construction, so only the spare tests the reconstructed collider; the replay is kinematic, so no contact is decided by the log; the wide stills sit in floaters away from the capture path, so the view must stay near the capture cameras. GPU: 102.866667 minutes against 25 planned, 20.983333 of them in the two scored runs.

Licenses: Smart Factory event log (Malburg et al., Figshare 20130794), CC BY 4.0; ETH3D delivery_area, CC BY-NC-SA 4.0, internal only.

Needs from others: none.

## 20261210-40-marker-chain-ba

Tried: six taped segments chained marker to marker over the whole walk, as constraints in card 39's bundle adjustment (B, tape sigma 0.25 mm), each interior segment held out in turn, on card 33's solves. Controls on the same markers: the bundle adjustment with no distances then a uniform scale (B0), the same without marker terms (B0_plain), the scale field (C), uniform scale (U) and the oracle (O).
Predicted: median held-out error 0.0018 for B.
Observed: noise-free medians 0.001595 for B, 0.004346 for C, 0.004769 for B0, 0.006242 for U and 0.000996 for O. B beats C on 7 of 8 folds and B0 on 6, is within 0.2 percent on 5 of 8 (worst miss -0.004364), and improves the camera path on every fold (ATE at most 0.886 of the uncorrected). B0_plain is 0.004904. On 5 paired noise draws (0.5 px, 1.5 mm) B meets the rule on 0.5 of draws, with a mean of fold medians of 0.002018 against 0.003385 for C; the noise floor on ground-truth cameras has a median p95 of 0.001606. Limits: stand-in markers on two ETH3D walks with 1.1 to 3.5 m segments, shorter than the former 5 m tapes; the oracle at 0.000996 already takes about half the rule; the 0.25 mm tape sigma is 6 times tighter than the 1.5 mm tape noise.
Evidence: `experiments/recon/20261210-40-marker-chain-ba/evidence/c40_summary.json` (every fold and arm).
Keep (branch 1): the protocol tapes a chain of lengths along the whole walk. Next: a MARKERS step in poses.sh with this bundle adjustment, with the tape sigma revisited under real tape noise.

## 20261210-39-marker-constrained-ba

Tried: the three taped lengths as constraints inside a bundle adjustment (B) of card 33's calibrated solves, with card 38's folds and stand-in markers. Controls: the same bundle adjustment with no distances, then a uniform scale (B0); the same without marker terms (B0_plain); card 38's scale field (C), uniform scale (U) and oracle (O).
Predicted: median held-out error 0.0025 for B.
Observed: noise-free medians 0.003078 for B, 0.004539 for B0, 0.004132 for B0_plain, 0.003272 for C. B beats C on 5 of 8 folds and B0 on 6, and improves the camera path on every fold (ATE 0.634 to 0.985 of the uncorrected). But only 2 of 8 folds are within 0.2 percent. On the median, the gain over C is on the end folds: on interior folds, the protocol's held-out choice, B's median is 0.003073 against 0.002479 for C and 0.001987 for B0 (B beats C on both delivery_area interior folds and loses both on forest). On the same 5 noise draws B's mean of fold medians is 0.003284 against 0.003553 for C.
Evidence: `experiments/recon/20261210-39-marker-constrained-ba/evidence/c39_summary.json` (every fold and arm).
Drop from the pipeline (branch 2): ba_markers.py stays card code, poses.sh is unchanged, and the protocol states that three constraining lengths in a bundle adjustment do not meet the rule on walks like these. Next: more or longer lengths.

## 20261210-38-marker-heldout-scale-50

Tried: lead's ruling on the drift check. Three taped lengths set the scale, and a fourth is held out against the 0.2 percent rule. On card 33's calibrated solves of delivery_area and forest, with stand-in markers from ground truth, each length was held out in turn. A scale field along the walk from three lengths (C) was compared with one uniform scale (U) and an oracle with ground-truth camera centres (O).
Predicted: median held-out error 0.003 for C against 0.004 for U.
Observed: noise-free medians 0.003272 for C, 0.005213 for U and 0.000738 for O. C beats U on 7 of 8 folds but is within 0.2 percent on only 1. In noisy draws C meets the rule on 0.284375 of draws, U on 0.126875. The correction improves delivery_area's camera path on every fold but worsens forest's, up to 1.18544 times on one fold, past the 1.1 limit.
Evidence: `experiments/recon/20261210-38-marker-heldout-scale-50/evidence/c38_summary.json` (every fold and arm).
Drop the scale field. poses.sh has no MARKERS path. The protocol scales by three lengths, holds out the fourth, and reshoots on a failed check. Next: a bundle adjustment with the markers as constraints.

## 20261210-37-marker-heldout-scale

Tried: the same card with five refinement passes.
Observed: stopped at its own gate, before any held-out result, when the constraining lengths on forest had not converged to their tapes.
Evidence: `experiments/recon/20261210-37-marker-heldout-scale/evidence/c37_gate_stop.log`.
Replaced by the next card, with fifty passes.

## 20261209-33-walked-focal-prior

Tried: card 32's walked solves again from its matched databases, with ETH3D's lens intrinsics fixed (K, the stand-in for a board-calibrated phone) and with view_graph_calibrator and no prior (V), two runs each on delivery_area, electro and forest, plus card 04's DSLR check.
Predicted: K valid on all 3 scenes, and a median local scale spread of 0.003 along the walk on them, inside the 0.002 rule on most.
Observed: K valid in both runs on delivery_area and forest (ATE 0.01318 m and 0.00502 m), not on electro (0.79063 m). V valid on none. On both readable scenes the scale changes past the rule: spread 0.011146 and 0.007402 against 0.002, median 0.009274. The change looks step-like early in the walk more than slow drift. The two K runs are near-identical, so the repeat measured nothing. Card 04: with no prior the 44 DSLR photos solve to a median error of 1.99092 m; V gives 0.0239 m, close to the 11-26 figure, and K 0.00379 m.
Evidence: `experiments/recon/20261209-33-walked-focal-prior/evidence/c33_summary.json` (validity and spread per arm, the branch).
Keep CALIB. poses.sh now exits without a lens calibration, and the capture protocol makes the marker-constrained solve the default with the four-length check after it. Open for the lead: the check is not independent if the same markers constrain the solve.

## 20261209-35-isaac-linear-ppisp

Tried: 3DGRUT's PPISP, run offline on the sRGB encode of card 34's saved Isaac renders, with exposure set by its controller from the render alone, the way a sim camera would set it.
Predicted: held-out LPIPS near 0.18 against card 31's 0.2055.
Observed: 0.1707 LPIPS and 25.325 dB PSNR, lower than card 31 on every view, so it counts. On Isaac's input the controller picks the same exposure per view as on 3DGRUT's own 8-bit radiance (within 0.001 EV). Most of the gain is card 23's PPISP checkpoint carried into Isaac; PPISP's own share is small: i8 minus the ISP-off render is -0.0131 LPIPS; its per-view exposure lifts PSNR from 20.354. The gap to 3DGRUT is 0.0059, but 0.0119 against the same 8-bit path on 3DGRUT's radiance.
Evidence: `experiments/recon/20261209-35-isaac-linear-ppisp/evidence/c35_summary.json` (rule, controller exposure per view).
Keep as the look target; card 31's dlaa_pad stays shipped until a live Isaac camera reproduces it through isaaclab_ppisp. Nothing here ran live.

## 20261209-34-isaac-ppisp-spg-native

Tried: card 27's exported PPISP graph rendered through its own validation product in Isaac, with the camera left as exported, the USDZ opened as the root layer, the viewport bound to the product, and a positive control.
Predicted: the smoke passes with probability 0.35; if it does, held-out LPIPS near 0.185 against card 31's 0.2055.
Observed: stopped at the smoke gate. Doubling the CRF gammas changed view 0 by 0.176 of 255 against a 2.0 gate, below the 0.209 noise floor between the two tone candidates. Poses, intrinsics and timeline were exact. After the stop, a CPU check showed the product is 3DGRUT's raw radiance decoded as if it were sRGB: the sRGB encode of the product gives the radiance back at 35.09 to 39.06 dB on unclipped pixels, with no fitted parameter and a flat radial residual. No exposure, CRF or vignetting, as if the graph were absent or passed its input through. The plain control rendered black on all 6 views, and the gate checked it for errors only.
Evidence: `experiments/recon/20261209-34-isaac-ppisp-spg-native/evidence/diag2.json` (noise floor, pixel fits against both 3DGRUT renders).
Drop; cap3m.usdz with card 31's dlaa_pad stays. The sRGB encode of Isaac's output recovers 3DGRUT's radiance with no fitted term, so applying PPISP ourselves on it is the cheaper next card.

## 20261209-31-isaac-dlaa-even-width

Tried: card 28's Isaac setting with DLAA, with an even-width render product (2070 px, same intrinsics, cropped to 2069), and with both, against an in-session base on the held-out views over seeds 42 and 7.
Predicted: both fixes together lower held-out LPIPS by 0.006 against the base.
Observed: both together give LPIPS minus base of -0.0088 (SE 0.00028), lower on every one of the 12 views, and gain PSNR on every view. The paired gap to 3DGRUT falls from 0.013 to 0.0042, under the 0.01 bar. On training views the even width removes Isaac's 0.519 px offset and 0.522 per 1000 px stretch (dlaa_pad 0.003 and 0.007) and changes nothing else beyond 0.05. DLAA alone gives -0.0066 and the even width alone -0.0018, so the two arms add up nearly. Manip's Isaac 6.0.1 renders the same setting within 0.0004 of 6.1 on seed 42 (0.2059); no 6.0.1 base was rendered in this card.
Evidence: `experiments/recon/20261209-31-isaac-dlaa-even-width/evidence/c31_summary.json` (per-arm held-out result against base and 3DGRUT).
Keep: DLAA with the even-width render replaces card 28's setting, handed to manip for after its card 20. A vertical stretch of about 0.1 px per 1000 px remains in every setting and is the next candidate.

## 20261209-32-walked-scale-drift

Tried: whether a single-camera solve of a walked capture keeps one scale to the capture protocol's drift rule, on ETH3D's walked rig sequences (cam4 only) with poses.sh's recipe on the box CPU, scored against ground-truth poses.
Predicted: a local scale spread of 0.005 along the walk, ATE about 0.02 m.
Observed: no result. The run stopped under the lead's 13 min condition when a manip run took 799 s, probably slowed by this card's CPU load, with forest still matching. The two finished solves registered every frame but failed: ATE 1.236 m and 1.307 m on walks of 11.549 m and 11.814 m, bent paths rather than a drifting scale. With no EXIF, COLMAP started at a focal length of 1089.6 px, about twice the truth, and global_mapper warned it needs a focal prior; it ended 0.2614 and 0.0654 high (fractions).
Evidence: `experiments/recon/20261209-32-walked-scale-drift/evidence/focal_prior_grep.txt` (the starting focal and the missing-prior warning).
Inconclusive. The capture protocol now calibrates the lens on a ChArUco board before the walk and fixes it in the solve. poses.sh has the same gap for frames cut from phone video. Next: the same scenes with ETH3D's intrinsics fixed, as the stand-in for a calibrated phone, after manip's card finishes.

## 20261209-30-isaac-ppisp-fixed

Tried: PPISP's per-view exposure on the Isaac camera with card 27's two pipeline faults fixed: the exported PPISP shaders read from the training render product (A), and the torch controller on Isaac's HDR after a calibration fitted on training views (B).
Predicted: the best PPISP arm near 0.18 LPIPS, beating cap3m's 0.2144 in Isaac.
Observed: no arm counts. B scores 0.2100, short of the margin, and loses up to 4.694 dB on 3 views where cap3m does best. A dropped at its training gate: the render product kept its PPISP children, but its image matched plain LdrColor (at most 0.214 of 255 apart) with no shader warning, so no PPISP effect reached the image through this read path. A is untested, not disproven, and B does not separate the controller from the calibration fit.
Evidence: `experiments/recon/20261209-30-isaac-ppisp-fixed/evidence/gate.json` (A's difference from LdrColor, B's two calibration forms).
Drop the PPISP arms; cap3m.usdz with card 28's setting stays. PPISP in Isaac waits behind the DLAA and even-width fix, which touches every Isaac render. The exit-code check never ran ($? read after $(date)); both sessions finished their output file with no traceback.

## 20261209-29-isaac-gap-causes

Tried: what is left of the gap between cap3m.usdz in Isaac (card 28's setting) and in 3DGRUT on the held-out views, over seeds 42 and 7, with a repeat render, an AA choice on training views and a gain.
Predicted: card 28's setting leaves a paired gap of 0.013; AA off or DLAA brings it to 0.006.
Observed: card 28's setting misses the 0.01 bar at 0.013 (SE 0.0025 over 6 views, positive on every view), and seed 7 repeats it. The repeat render matched card 28 exactly, so the renderer is deterministic. The AA hypothesis went untested: the locked guard used AA off as the stand-in for all AA, AA off as set did not change the renders, so DLAA never reached the held-out views, although it lowered training LPIPS against 3DGRUT from 0.0285 to 0.0205. The exit-code check in the launcher never ran ($? read after $(date)); every session finished its output file with no traceback.
Evidence: `experiments/recon/20261209-29-isaac-gap-causes/scout_diagnose/shift_map_c28.txt` (Isaac sits about 0.5 px right with a horizontal stretch, 3DGRUT sits on the photos).
Inconclusive. Card 28's setting stays. Post-hoc on training views, Isaac's offset matches rendering the odd image width one pixel wider and cropping it (0.5 px at the principal point predicted). Next: DLAA and the even-width render on held-out views, one variable each.

## 20261209-28-isaac-tonemap

Tried: picked Isaac's render setting for cap3m.usdz on 6 training views, choosing the candidate whose Isaac render was closest to 3DGRUT's render. Six declared candidates (default ACES, Clamp and Linear tone maps with sRGB encoding off and on, raw HdrColor). Then scored only the chosen setting on the held-out views.
Predicted: a pass-through setting, held-out LPIPS 0.205, within 0.01 of 3DGRUT's 0.2013.
Observed: training views chose Linear with sRGB encoding by a wide margin (LPIPS 0.0282 against 3DGRUT's render, next best default 0.0928). On the held-out views it scores LPIPS 0.2144 and PSNR 23.297 against the photos: PSNR now matches 3DGRUT (23.412), and 0.0576 of card 27's gap is recovered. LPIPS misses the bar by 0.0031, well inside noise for one trial over 6 views. The predicted mechanism was wrong (Linear won, not a pass-through).
Evidence: `experiments/recon/20261209-28-isaac-tonemap/evidence/side_by_side_heldout_1_isaac_linear_srgb.jpg` (brightness now matches the photo).
Keep: tone map op 1 with sRGB encoding is the best known Isaac render setting for the twin; manip applied it (the lead's call). The remaining 0.0131 LPIPS has an untested cause. Measured on Isaac 6.1.0-rc.26; manip's 6.0.1 is unmeasured.

## 20261209-27-isaac-camera-exposure

Tried: rendered the 6 delivery_area held-out views in Isaac Sim 6.1 and scored them against the photos: cap3m.usdz with default settings (R), and the PPISP Gaussians with PPISP's controller as exported Isaac shaders (A), the controller in torch on Isaac's HDR (B), and RTX auto-exposure (C).
Predicted: R near 0.23; the best PPISP arm near 0.19, beating R.
Observed: no PPISP arm counts. A dropped at the smoke gate (the validation render product never got a PPISP shader, so it is untested, not disproven); B 0.8686 and C 0.4384. R, our first Isaac-side score, is LPIPS 0.272 and PSNR 16.174, against 0.2013 and 23.412 for the same Gaussians in 3DGRUT. The pixel gap is a colour mapping: Isaac's render lines up with 3DGRUT's with no shift, and after a tone curve per view and channel the two agree at 33.97 to 37.67 dB (whether one fixed curve does it, and how much LPIPS it recovers, is untested). Arm B was fed Isaac's HDR uncalibrated, so it does not test the torch controller; A's failure is our export.
Evidence: `experiments/recon/20261209-27-isaac-camera-exposure/evidence/side_by_side_heldout_1_isaac_cap3m.jpg` (same framing, brighter and flatter tone).
Inconclusive. Drop the PPISP arms; cap3m.usdz stays the twin's appearance. Next: Isaac render settings chosen before scoring (tone map off or identity), no training, with B on a matched radiance scale and A's export fixed.
Needs from others: manip, for predictivity: the splat axis renders 0.07 LPIPS worse in Isaac than our 3DGRUT numbers until the tone map is fixed.

## 20261209-26-ppisp-static-postprocess

Tried: scored card 23's PPISP checkpoints with fixed post-processes in place of its per-view controller: the learned tone curve, the tone curve plus vignetting, and an oracle global gain and gamma fitted on the held-out photos. Gate: the controller through the same wrapper reproduced card 25 exactly.
Predicted: none brings every view within 1 dB of the controller's PSNR; worst view 8 dB short for tone curve plus vignetting.
Observed: every arm fails on both checkpoints, the oracle included (worst views 12.842, 11.387 and 10.958 dB short). Three views stay 6 to 13 dB too dark and one overshoots by up to 6.571 dB, so the held-out photos sit at different exposures and one shared curve cannot follow them. LPIPS stays under 0.20 throughout, which is why card 25's LPIPS-only rule missed it.
Evidence: `experiments/recon/20261209-26-ppisp-static-postprocess/evidence/side_by_side_heldout_1_gg.jpg` (the oracle tone map still far darker than the photo).
Drop the static post-process. The photoreal Isaac twin needs per-view exposure on the robot camera (the controller or an auto-exposure model); the predictivity export check uses the plain cap-3M render until then.
Needs from others: manip, for the predictivity splat axis: use the cap-3M splat, not the PPISP one.

## 20261208-25-ppisp-isp-or-gaussians

Tried: two arms to place card 23's PPISP gain: its checkpoints scored without the ISP (no training, gated on reproducing card 23 exactly), and cap-3M trained to 35000 steps without PPISP.
Predicted: 35000-step cap-3M LPIPS 0.2 (0.19 to 0.206); PPISP Gaussians without the ISP 0.215.
Observed: the 35000-step arm scores 0.207, worse than 0.2013 at 30000, so extra steps carry none of the gain. Without the ISP the PPISP Gaussians average 0.18265, an ISP share of 0.483 of the gain, inside seed noise of one half, so the "ISP carries most" hypothesis is narrowly falsified.
LPIPS flatters the ISP-off render: PSNR falls to 20.354, with two views near 15 dB, darker and greyer than the photos. The Gaussians have the right structure in the wrong tone.
Evidence: `experiments/recon/20261208-25-ppisp-isp-or-gaussians/evidence/side_by_side_heldout_1_ppisp_off.jpg` (photo next to the Gaussians without the ISP).
Keep: PPISP stays the photoreal arm and cap-3M stays at 30000 steps. Not ship-ready without a tone correction; the NuRec export check stays with the predictivity benchmark.
Needs from others: none. Next, no training: rescore with the static tone curve alone, with vignetting, and with one fitted global gamma and gain.

## 20261208-24-courtyard-cap3m-seed2

Tried: a second courtyard cap-3M seed (seed 7), everything else as card 20, because card 20 cleared the 0.20 bar by less than delivery_area's seed spread.
Predicted: LPIPS 0.2 (0.193 to 0.207), splat within 5 cm of the laser 0.094.
Observed: LPIPS 0.1983 against card 20's 0.1981, so the run-to-run noise is 0.0002; both seeds are under the bar, and the two-seed mean 0.1982 is courtyard's cap-3M number. The same held-out view is worst in both seeds, with the same near-ground streaks.
Evidence: `experiments/recon/20261208-24-courtyard-cap3m-seed2/evidence/per_view_two_seeds.json` (per-view scores of both seeds).
Keep: cap-3M meets the photoreal bar on courtyard. The twin still does not ship: the measured floor fails.
Needs from others: none.

## 20261208-23-grut-ppisp-cap3m

Tried: cap-3M with 3DGRUT's PPISP post-processing (learned per-camera vignetting, response curve and an exposure controller that reads only the render), two seeds on delivery_area, against cards 07 and 12. The scorer was patched first to apply post-processing as render.py does, and the gate reproduced card 07's scores exactly.
Predicted: two-seed mean LPIPS 0.192 (0.183 to 0.204), PSNR 23.7, splat within 5 cm of the laser 0.087.
Observed: mean LPIPS 0.1638 (0.1648 and 0.1627), under the 0.1968 keep bar and both seeds under 0.20; PSNR 25.7415; splat within 5 cm of the laser 0.106. Every held-out view gains in both seeds (12 of 12).
Two expectations failed. The gain does not follow per-photo exposure drift, and the Gaussians changed (median depth behind the laser 0.3471 from 0.1028), so the 35000 against 30000 step difference named before the run is still open.
Evidence: `experiments/recon/20261208-23-grut-ppisp-cap3m/evidence/per_view_gain.json` (per-view LPIPS of all four runs).
Keep PPISP for the photoreal arm. Nothing ships: the delivery_area twin fails the crack bar, and the gain is not yet checked through the NuRec export into Isaac.
Needs from others: none. Next: score the PPISP checkpoints with post-processing off, then cap-3M at 35000 steps without PPISP.

## 20261208-20-courtyard-cap3m

Tried: card 07's cap-3M 3DGRUT splat on a second scene, ETH3D courtyard, packed with the measured-floor collider.
Predicted: held-out LPIPS 0.24 (0.17 to 0.33), PSNR 21.5, collider within 5 cm of the laser 0.75.
Observed: LPIPS (Alex) 0.1981 on the sealed scorer, under the 0.20 photoreal bar, PSNR 22.798, collider within 5 cm of the laser 0.9143, and the frame check passes.
It is one seed, and delivery_area's two seeds differed by 0.003, so the pass is real on this run but not settled. 3DGRUT's own print of 0.277 is VGG LPIPS on its test split, not this metric.
The render error sits on open asphalt near the camera, which breaks into streaks in the worst view (0.2325); facades and furniture are sharp, and colour matches across courtyard's 4 cameras.
Evidence: `experiments/recon/20261208-20-courtyard-cap3m/evidence/side_by_side_heldout_4.jpg` (worst held-out view next to the render).
Keep cap-3M as the default appearance recipe. The twin does not ship: the floor still fails (holes 0.4702, crack 0.75 m, card 19). Exports now skip camera prims (`--no-cameras`), since courtyard's cameras collided in the first export.
Needs from others: none.

## 20261208-22-camera-path-floor

Tried: the capture walk as the free floor without a laser. Ground within 0.5 m of the path through the training cameras, plus what the path encloses, minus cells the fused points block. The arms were the path floor alone and its union with card 21's fused-points floor, graded on card 21's 10 colliders with the same bars. ETH3D's operators shot from standpoints, not the protocol's lanes, so this tests the signal, not the protocol.
Predicted: at least 0.6 of the laser's hole rays inside the path floor and 0.8 inside the union, union recall 0.95, obstacle share 0.03.
Observed: the path floor alone fails every bar (recall 0.0195 on delivery_area, 0.2546 on courtyard). The union matches the laser's pass or fail on all 10 colliders, and on courtyard it covers 0.8787, 0.837 and 0.9604 of the laser's hole rays with recall 0.9128. It fails on hole coverage on delivery_area (0.3504, no gain over the fused floor) and on obstacle share on courtyard (0.1855, bar 0.02). On delivery_area the operator stood in the roofed area, where the laser has no ground to compare against.
Evidence: `experiments/recon/20261208-22-camera-path-floor/evidence/c22_courtyard.json` (three colliders under the four floors).
Drop both arms. The capture protocol keeps the laser for check_twin's floor; where the walk reaches the floor's edge it does carry the signal (courtyard), so a capture walked in the protocol's lanes is the test that would settle it.
Needs from others: none.

## 20261208-21-collider-free-floor

Tried: a free floor without a laser, so the capture acceptance test and check_twin can run on a customer capture: the sealed laser floor rule on fused PatchMatch points (candidate) and on each graded collider's own surface (head-to-head), enclosed holes added back, graded on seven delivery_area and three courtyard colliders against the laser floor. Revised before the run after the scout's critique that the first draft scored each collider on a floor built from itself.
Predicted: at least 0.8 of the laser floor's hole rays inside the fused floor on every collider, laser recall 0.9.
Observed: the fused floor gives the laser's pass or fail on holes and crack for all 10 colliders, but holds only 0.3504 to 0.8064 of the laser's hole rays (bar 0.90), and finds 0.865 and 0.7913 of the laser floor (bar 0.90); it almost never covers an obstacle (0.0019). The widest holes sit on the floor's outer edge, where points stop, so no floor built from points encloses them. The collider's own floor is worse: v0's floaters remove their own cells and its holes read 0.0323 against the laser's 0.1107, so it matches the laser on only 9 of 10.
Evidence: `experiments/recon/20261208-21-collider-free-floor/evidence/c21_delivery_area.json` (all seven colliders under the three floors).
Drop both arms. Next idea, as its own card: the capture walk marks walkable ground itself (the operator stood there), so camera positions give the floor an edge the points cannot.
Needs from others: none.

## 20261208-19-courtyard-v0

Tried: the frozen delivery_area recipe on ETH3D courtyard, scene only changed: PatchMatch on training photos, TSDF, card 11's floor fill, floor bars scored against the laser free floor.
Predicted: max crack 0.15 m (0.03 to 0.8), floor holes 0.03 (up to 0.12), because an open court seen from all sides should leave fewer gaps.
Observed: the frozen fill fails the card's laser rule on courtyard: the laser sees 0.3262 of the fill and confirms only 0.3448 of that, and something stands on the fill in 0.5236, so the fill rules are scene-specific and the floor falls back to measured only. Measured floor: holes 0.4702, crack 0.75 m, floor height p95 0.021 m. The holes are wide regions with no surface in the middle of the court, not cracks. Fused PatchMatch points score F1 80.59 and 89.90 at 2 and 5 cm, level with COLMAP; the collider drops to 61.09 and 67.38. Two pipeline bugs surfaced on the way and are fixed: TSDF integration assumed one camera (courtyard has four) and the levelling plane fit was unseeded, which moved the fill from nothing to 222.99 m2 between runs.
Evidence: `experiments/recon/20261208-19-courtyard-v0/evidence/fill_check.json` (the laser check of the fill).
Drop: courtyard is not a twin with this capture and this fill. The splat stage was skipped since the floor already fails physics.
Needs from others: none.

## 20261208-05-tnt-meetingroom

Tried: our geometry path on Tanks and Temples Meetingroom (GOF's poses, PatchMatch with every 8th photo held out, TSDF at 6 mm), scored by the official evaluator at 1 cm.
Predicted: collider F-score 0.22, fused points 0.3.
Observed: collider 0.1351 and fused points 0.1241, both under COLMAP's published 0.19. Precision stays low even at five times the threshold for both, which ordinary PatchMatch indoors does not do, so the alignment to the ground truth is the first suspect, not the collider.
Evidence: `experiments/recon/20261208-05-tnt-meetingroom/evidence/Meetingroom.precision.txt` (precision against distance).
Drop as run. Next: check the registration before any collider change and before the other scenes.
Needs from others: none.

## 20261208-17-r5-cap3m-mv

Tried: R&D's multi-view photometric term (from the PGSR paper, density detached) on the cap-3M 3DGRUT splat, from step 9000.
Predicted: within 5 cm of the laser 0.3, held-out LPIPS 0.205.
Observed: the splat diverged. From the term's first step, the share of pixels whose depth agrees across views fell every few hundred steps and the reprojection error grew from a few pixels to hundreds, and the run died on a CUDA error before scoring. The smoke check had warned of this: on the finished cap-3M splat only about a sixth of pixels agree across views, while the same check on the collider passes (the cameras are right).
Evidence: `experiments/recon/20261208-17-r5-cap3m-mv/evidence/mv_check_trajectory.jsonl` (the term's checks through the run).
Drop for 3DGRUT. R&D's result stands for 2DGS, whose surface depth agrees across views. The product trade the lead named holds: 3DGRUT for looks, 2DGS for geometry.
Needs from others: none.

## 20261208-18-splat-readout

Tried: the lead's question whether the splat's offset behind the laser is the readout: the same checkpoints composited by hand along each ray, read three ways (expected, median, peak depth), checked first against the renderer's own expected depth.
Predicted: the median readout puts 0.25 of cap-3M pixels within 5 cm of the laser.
Observed: the check failed its own gate. The hand compositing reproduces the renderer's opacity exactly but not its expected depth, so the renderer weights depth in a way a per-ray sort does not copy. The median readout does look much closer to the laser, but it is not claimed.
Evidence: `experiments/recon/20261208-18-splat-readout/evidence/readout_cap3m.json`.
Inconclusive. Next: read the median from the renderer itself.
Needs from others: none.

## 20261208-13-r5-cap3m-prior

Tried: the MoGe-2 depth and normal prior losses on the cap-3M splat, one variable against the cap-3M run.
Predicted: within 5 cm of the laser 0.25, held-out LPIPS 0.21.
Observed: the geometry moved a lot: within 5 cm 0.2517 and the median offset 0.0237 m. Appearance did not hold: LPIPS 0.2458, worse in 5 of 6 held-out views, and the near pillar smears in the render.
Evidence: `experiments/recon/20261208-13-r5-cap3m-prior/evidence/side_by_side_heldout_3.jpg` (photo beside render).
Keep only as the geometry arm, not for the photoreal splat. The smoke gate's prior count was read too early (one view at its first step); the full run had priors on every view. The multi-view term card stays on the plain cap-3M run.
Needs from others: none.

## 20261208-12-r5-cap3m-seed2

Tried: the cap-3M splat again with only the model seed changed, to measure run-to-run noise.
Predicted: held-out LPIPS 0.201 (0.19 to 0.215), median offset behind the laser 0.1 m.
Observed: LPIPS 0.2043 against the first seed's 0.2013, median offset 0.0863 m against 0.1028 m, and the share of splat depth close to the laser moved by under a hundredth. PSNR moved by half a dB (22.905 against 23.412), so PSNR alone should not rank arms.
Evidence: `experiments/recon/20261208-12-r5-cap3m-seed2/evidence/heldout_per_view.json` (per-view LPIPS beside card 07's).
Keep cap 3M: its gain over v0 is now claimed (LPIPS from v0's 0.245 to the two-run mean, well over twice the noise). The 0.20 photoreal bar is not claimed, since both runs sit above it. These noise figures set the bars for the prior card and the multi-view term card.
Needs from others: none.

## 20261208-15-floor-prior

Tried: the lead's declared guess for the floor gaps PatchMatch never matched: MoGe-2 depth per training photo, scaled to the measured depth around it, voting where the floor lies (as a separate prior floor mesh, never part of the collider). Before trusting it, two controls from training data: hide measured floor and see if the vote refills it; hide wall feet and kerbs and see that it does not. A global-scale arm ran beside it.
Predicted: the laser confirms 0.9 of the prior fill it sees; the positive control fills 0.7 of hidden floor; the negative control fills 0.05 of hidden non-floor.
Observed: the vote cannot say no. It refilled 0.694 of hidden floor at the right height, but also 0.378 of hidden wall feet and kerbs. The global arm fills almost nothing. Where the laser looks, the prior floor agrees with it (0.9934), but the laser sees too little of most pieces to score it.
Evidence: `experiments/recon/20261208-15-floor-prior/evidence/prior_report.json` (both controls, both arms).
Drop. No prior floor goes into any twin. delivery_area stays physics-fail: the fix is a capture that sees that floor.
Needs from others: a walk-around capture of the delivery area floor (the lead is raising it with Sunghwan).

## 20261208-11-floor-fill-raster

Tried: ran the floor fill's raster at 2 cm instead of 5 cm, so gaps inside a cell that holds a vertex become visible; candidate takes cells from the TSDF vertices, the head-to-head arm from downward rays on its triangles. Rules unchanged from card 10.
Predicted: floor holes 0.03 (0.02 to 0.04), the crack unchanged at 0.39 m, small holes (5 to 9 cm) down to about 3.
Observed: the vertex arm took the small holes from 30 to 3 and floor holes to 0.0321; the crack stays 0.39 m on the wide gaps, as predicted. The fill is one quad per row run, 87594 triangles. The laser agrees with the new fill where it sees it, and no fill reaches the raster border. The ray arm closed a little more (holes 0.0258) but put more fill under obstacles.
Evidence: `experiments/recon/20261208-11-floor-fill-raster/evidence/holes_vertex.json` (the holes left, by width and place).
Keep the 2 cm vertex raster. Not shipped: the wide gaps on the free floor's west edge and by the south-east wall fail the crack bar. The critic rejects size limits read off the test region; the next card fills a gap only where our own rendered depth lands on the floor plane, or it is an honest stop.
Needs from others: none.

## 20261208-10-floor-fill-signed

Tried: kept card 09's blind-distance reach and changed only the step guard: the fill now stays open only beside a drop (a seam cell more than 3 cm below the fill plane) instead of rejecting the whole region (`STEP_GUARD=signed`).
Predicted: floor holes 0.02 (0.0 to 0.08), crack 0.25 m, collider agreement with the laser 0.88.
Observed: floor holes 0.0413 and crack 0.39 m, both inside the predicted range; collider agreement with the laser 0.8696. The tripod area filled: every large seam step was a riser above the plane, none a drop. Where the laser sees the new fill it agrees with it almost everywhere. `check_twin.py` on `twins/delivery_area/v0.3` now fails only the crack bar.
Evidence: `experiments/recon/20261208-10-floor-fill-signed/evidence/collider_topdown_v03.png` (the fill meets the measured floor round the tripod area; the gaps left sit at the free floor's west edge and by the south wall).
Drop by the keep rule (holes had to reach 0.04 and missed by a hair), and v0.3 does not ship. It is still the closest twin to physics, so card 11 measures from v0.3 and changes only how the remaining cracks are filled. The fleet strip on v0.3 is clean.
Needs from others: none.

## 20261208-07-r5-cap3m

Tried: raised the 3DGRUT MCMC Gaussian cap from 1M to 3M on the delivery_area splat, one variable against v0.
Predicted: held-out LPIPS 0.225 (0.2 to 0.24), the depth offset unchanged at 0.4 m.
Observed: LPIPS 0.2013 (v0 0.245), PSNR 23.412, SSIM 0.8957; all held-out views but one improve, and that one is level. The depth offset prediction missed: the median splat depth behind the laser fell to 0.1028 m, but the share of splat depth close to the laser only rose to 0.087, so it reads as a cleaner depth readout more than better geometry (critic note in `docs/research/critic_depth_prior.md`).
Evidence: `experiments/recon/20261208-07-r5-cap3m/evidence/side_by_side_heldout_3.jpg`, `evidence/heldout_per_view.json`.
Keep, but no claim yet: one run per arm, and 0.2013 does not meet the photoreal bar. Card 20261208-12 runs a second seed for run-to-run noise; then cap-3M plus the MoGe prior.
Needs from others: none.

## 20261208-09-floor-fill-blind

Tried: grew the capture floor fill from the camera hull plus 1 m to each camera's ground blind distance plus 0.5 m (`REACH=blind`), everything else as card 08's plane arm.
Predicted: floor holes 0.035 (0.01 to 0.1), crack 0.3 m.
Observed: floor holes 0.1834 and crack 1.01 m, unchanged. The larger reach more than doubled the capture region (it reaches behind the cameras), its seam has a few steps over the 3 cm guard, and the guard rejects the whole region, so the capture area was not filled at all.
Evidence: `experiments/recon/20261208-09-floor-fill-blind/evidence/fill_report_plane.json` (the rejected region and its step numbers).
Drop. Next: card 20261208-10 leaves open only the seam cells with a large step instead of the whole region.
Needs from others: none.

## 20261208-08-floor-fill

Tried: replaced the collider's Poisson crack fill with planes fitted to the measured floor (`floor_fill.py`): the tripod area, clipped to the camera hull grown by 1 m, and small cracks. Plane fill and flat fill ran head to head on the same holes.
Predicted: floor holes 0.04 (0.0 to 0.11), crack 0.3 m, collider-to-laser agreement 0.82.
Observed: the two arms scored alike. The floor-height bar now passes and the collider agrees better with the laser (0.8802 of rays close to it, from 0.8021), because the Poisson triangles were what lifted the floor. But floor holes rose to 0.1812 and the crack to 1.01 m: the fill stops at the hull plus 1 m, and the ground the cameras could not see reaches further, leaving a band at the free floor edge.
Where the laser sees the fill, it agrees with it (`evidence/fill_check_plane.json`); most of the fill sits in the scanner's own blind spot under the roof.
Evidence: `experiments/recon/20261208-08-floor-fill/evidence/collider_topdown_v01.png` (the band of holes between the fill and the measured floor).
Drop; v0.1 not shipped. Next: card 20261208-09 grows each camera's fill to its ground blind distance.
Needs from others: none.

## 20261208-02-delivery-area-v0

Tried: rebuilt the October hybrid for ETH3D delivery_area (PatchMatch on ETH3D's poses, TSDF with crack fill, 3DGRUT 3DGUT MCMC, NuRec export in the dataset frame, collider packed as `/World/mesh`) on the shared AWS L40S in docker, and packed it as `twins/delivery_area/v0`.
Predicted: floor holes 0.03 (0.0 to 0.08), crack 0.03 m, collider within 5 cm of the laser 0.85, held-out LPIPS 0.36 (that was the README's VGG number).
Observed: floor holes 0.1109 and max crack 0.77 m over the laser free floor, so `check_twin.py` fails the physics floor bars. The rest passes: collider within 5 cm of the laser 0.8021, frame error well under the 0.001 m bar, splat render on the sealed AlexNet scorer LPIPS 0.245, PSNR 23.565, SSIM 0.8941. The splat still sits 0.421 m behind the laser (median) and disagrees with the collider on 0.9012 of opaque pixels (the splat and collider agreement share).
Why the floor fails: the holes sit at the edge of the empty centre in the top-down map, which is where the tripod stood for almost every photo. No photo saw the ground under the capture; the laser did.
Evidence: `experiments/recon/20261208-02-delivery-area-v0/evidence/collider_topdown.png` (collider from above, free floor outlined, holes marked), `evidence/side_by_side_heldout_3.jpg` (held-out photo next to the render: the far room is close, the near pillar is smeared).
Keep the build; the twin is not shipped at physics grade yet. Next: fill the floor under the capture area (card 20261208-08), then re-run `check_twin.py`.
Needs from others: none. Manip and fleet can load v0 for development now, away from the centre.

## 20261208-01-ws30-v0

Tried: packed the authored WS30 station (`ws30_station.usd`, CarDA plant frame) as `twins/ws30/v0`: the station file as `visual.usd`, every visible prim as a triangle collider, free floor on both walkways.
Predicted: no floor holes (range up to 0.01), no crack.
Observed: holes 0.0, max crack 0.0 m, floor height error 0.002 m median; `check_twin.py twins/ws30/v0` prints ok at grade physics.
Evidence: `experiments/recon/20261208-01-ws30-v0/evidence/collider_topdown.png` (collider from above, free floor outlined), `evidence/side_by_side_in_36.jpg` (real IN camera next to the Isaac render of the same station).
Keep. Shipped to manip.
Needs from others: RTOS to seal `twin_pack.py` (the floor metric) if it should count as an eval script. Not product-ready: the heights in `layout.json` came from a non-commercial depth model, swapped in ws30 v1.
