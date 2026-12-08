# scout report (Mac mini)

### 2026-12-08 PGSR license read from the raw repo: non-commercial code, own-code loss terms stand; T&T mean is 0.50 in its README, not 0.52

Found: zju3dv/PGSR `LICENSE.md` allows use, copying and modification for "educational, research and non-profit purposes only", requires modifications to be open source and barred from commercial use, and sends commercial users to the authors. Not product path. rnd's cards 14 to 16 use PGSR's Eqs. 7 to 11 as own code written from the paper, which the code license does not cover (my reading, not legal advice; patents not searched, unverified). The README's own T&T F1 mean is 0.50 (paper) and 0.51 (code v1.0), against the 0.52 our notes carry. Sources and per-scene numbers: `docs/research/scout/pgsr_license.md`. The paper's T&T table was not opened.

Division to act: rnd (keep "own code from the paper" in card 16's license field, no repo code).

#### For rnd

In `alternatives.md`, PGSR row: T&T F1 0.52 becomes 0.50 (README, paper column; 0.51 for code v1.0), license "NC (LICENSE.md, non-profit only)".

### 2026-12-08 X-VLA on LIBERO: 98.1 average at 0.9B, Apache with an MIT backbone

Found: X-VLA (0.9B, Florence-2-large backbone, HF license mit) reports LIBERO 98.2 / 98.6 / 97.8 / 97.6, average 98.1, against OpenVLA-OFT 97.1, pi0 94.1 and SmolVLA 88.8 (arXiv 2510.10274 Table 2; pi0.5 not in the table). Code and checkpoint are Apache-2.0, so it avoids the Gemma and Llama terms on pi0.5 and OpenVLA-OFT. The README's per-suite LoRA adapters score lower (96.2 / 96.0 / 94.4 / 83.2), so a card must pin the full `2toINF/X-VLA-Libero` checkpoint. Read through a summarizer; LICENSE text, eval client README, VRAM and Apple silicon are unverified. Details: `docs/research/scout/xvla_libero.md`.

Division to act: manip (a third VLA beside pi0.5 and SmolVLA on the same LIBERO sample, about 2 GPU hours, after the pi0.5 reference exists) and minilab (only if it runs without CUDA, unknown).

#### For rnd

Replace "LIBERO (not re-read)" on the X-VLA row of `alternatives.md` with 98.2 / 98.6 / 97.8 / 97.6, avg 98.1 (full fine-tune; README LoRA adapters lower), and add license "Apache code, MIT Florence-2 backbone".

### 2026-12-08 pi0.5 vs SmolVLA on LIBERO-Spatial: reproduction plan for manip's ranking card

Found: checkpoints are openpi `pi05_libero` (published Spatial 98.8; LeRobot port 97.0) and `lerobot/smolvla_libero` (Apache-2.0; SmolVLA paper Table 2 gives 90). No per-task Spatial numbers are published for either, so the card should predict the 100-episode total (pi0.5 96, range 91 to 99; SmolVLA 80, range 65 to 90). Biggest known gap source is actions executed per chunk: on Spatial (arXiv 2611.38676 Table 25) pi0.5 scores 96.8, 95.4, 91.0, 84.0 at 5, 10, 25, 50 and SmolVLA 76.6, 75.4, 70.8, 58.8, so SmolVLA lands about 14 points under its paper number. Also differ: openpi executes 5 of 10 while LeRobot docs claim 10 "matching openpi"; episode cap 220 vs 280; image resize and rotation; state and action normalisation per checkpoint. Use init states 0 to 9 for both policies and one seed; 10 per task cannot rank single tasks. Unverified: which `n_action_steps` the loaded SmolVLA config uses in that paper, LeRobot image rotation, the protocol behind the 90. Details: `docs/research/scout/pi05_vs_smolvla_spatial_repro.md`.

Division to act: manip (pin `n_action_steps` per policy in the card and run both in one harness).

#### For rnd

None.

### 2026-12-08 Hungarian and CBBA lose to nearest_free on the two-dock job; LoRR planner built and run on the mini

Found: in my kinematic model (2 robots, 6 tasks, 2 docks, 10 seeds) `nearest_free` ends at 48.5 s (445/h), Hungarian at 68.3 s (316/h, 41 percent slower) and CBBA (keep9oing code, unmodified) at 91.2 s (237/h, the median schedule); the enumerated best of 5,040 is 47.5 s (455/h). Hungarian's sum-of-finish-times cost puts both robots on the same dock; CBBA's discounted score gives the Go2 all six tasks. A dock-busy term in the Hungarian cost changed nothing. So the enumeration stands: no allocator can add more than about 2 percent at 2 robots, keep `nearest_free`. CBBA repo LICENSE read: MIT (Minjae Jung, 2022). Details: `docs/research/scout/dock_hungarian_cbba.md`, `scripts/hungarian_cbba_2dock.py`, `hungarian_cbba_2dock_output.txt`.

LoRR check: cmake 4.5.1, boost, spdlog and eigen installed with user-space brew (no sudo; ECM's tools untouched), MAPF-LRR2023 (MIT) built after three fixes. The repo's shipped `warehouse_small` config fails because its guidance file is missing, so I ran it without guidance: on 100 agents, 500 steps, LNS (WPPL) finished 1,292 tasks (2.58 per step, 476 s) and the PIBT-based LaCAM2 890 (1.78 per step, 0.8 s), all moves valid. One run each, so a smoke result. Details: `docs/research/scout/lorr_smoke_mini.md`, `scripts/lorr_smoke_100.json`. Build is at `~/jobs/rtos/scout/lorr/`.

Division to act: fleet. Do not spend an Isaac card on Hungarian or CBBA at 2 robots. For the planner check, the next step is fleet's own planner on a shared map.

#### For rnd

None.

### 2026-12-08 Enumerated optimum for 2 robots at two docks: nearest_free is within 2 percent of the best schedule

Found: I ran all 5,040 fixed two-robot schedules (task order and split) in my kinematic model on the two-dock scenario, 10 seeds each. Best 47.5 s (455/h), `nearest_free` 48.5 s (445/h), card 25 measured 48.8 s (443/h); the median schedule is 89.4 s (241/h, the plain-nearest level) and the worst 115.6 s. The best schedule is 2.1 percent better than `nearest_free`, under the 3 percent bar I set, and the second best is `nearest_free`'s own order. So allocation is closed for 2 robots on this job: a Hungarian, CBBA or auction allocator cannot add more than about 2 percent (model, inside its error). The gain over a random schedule is 1.8x, which is the dock-choice effect already seen in cards 24 and 25. Details and limits (2 robots only; the model is 9 percent low at 3): `docs/research/scout/dock_enum_optimum.md`, `scripts/enum_opt_2dock.py`, `enum_opt_2dock_output.txt`.

Division to act: fleet. Do not spend an Isaac card on a Hungarian or CBBA allocator at 2 robots; keep `nearest_free`. For 3 robots the dock is the limit (card 26), so a smarter rule is also unlikely to help.

#### For rnd

None.

### 2026-12-08 Two-dock predictions scored on cards 24 to 26: dock choice, not capacity, drives the 2-robot result

Found: plain nearest on 2 robots measured 259.0/h against my 241 (range 200 to 330, inside; end 83.4 s, 10 of 10 done, closest 1.073 m, no collisions, so better than my 0.9 success and 0.9 m). Dock-aware nearest_free on 2 robots 443.0/h (432 to 452, end 48.8 s), on 3 robots 420.5/h against my 385 (330 to 420, +9.2%, a small miss at the edge of the range). My falsifier (2-robot result at or above 345) did not fire, and the data go further: same robots and docks, only the rule changed, 259 to 443 (+71%); one dock gave 345 (card 12), so the second dock is worth +28% with a dock-aware rule and costs 25% with plain nearest. Mechanism confirmed in the assign events: plain nearest orders E W W W E E in all 10 seeds and starts the second east-dock task at 41.3 s (idle share 0.41); nearest_free orders E W W E W E, second east start 14.5 s (idle 0.15). Third robot: 443 to 420.5 (-5%), trips 2, 2, 2 so the Go2 gives one trip to the second H1; idle 0.44. One correction to the comparison: no Isaac run of plain nearest at 3 robots exists, so 385 is tested only by card 26 (my model gives 385 for both rules at 3 robots). The model run afterwards with nearest_free (not a prediction) gives 445/h at 2 robots and 385 at 3, so it matches 2 robots and is 9% low at 3. Means are mine, from `trials.jsonl` on the mini (fleet's branch not in my checkout); judge verdicts pending. Details, table, reproduction plan (Hungarian and CBBA on the dock cost matrix, then the enumerated optimum; I found no published multi-dock baseline, the nearest numbers start at 100 robots): `docs/research/scout/dock_2dock_scored.md`, `scripts/score_2dock.py`, `score_2dock_output.txt`.

Division to act: fleet (cite 259, 443 and 420.5 against 241, no prediction, and 385 in the card results; the allocation rule is the lever, not the dock count). No Isaac run is needed for the baseline plan; it runs in the kinematic model on the mini.

#### For rnd

None.

### 2026-12-08 Headroom for the IPPO point-mass card 23: at most 3 percent over scripted

Found: my event model (`alloc_gap.py`, no avoidance, no start jitter) at the env's nominal speeds (H1 0.6, Go2 0.8 m/s) gives nearest-first 38.9 s (556/h) and the best of all 5,040 two-robot schedules 37.7 s (574/h), a gap of 3.2 percent. Fleet's measured scripted arm (card 22) is 42.1 s (513.1/h), 7.6 percent under my model, which is the jitter, sidestep and turning the model leaves out. So a trained allocator has about 3 percent to win, less than the 10 seeds can resolve; any trained throughput above about 530/h (513 plus 3 percent) would come from shorter paths or less waiting inside the policy's motion, not from a better task split. Prediction for card 23: throughput within 10 percent of 513 either side, most likely below it, as fleet already predicts. The same model puts the 1-robot gap at 2.7 percent and 3-robot at 2.8 (`alloc_gap_output.txt`), so the result will not depend on robot count. Script and output: `docs/research/scout/scripts/pointmass_ceiling.py`, `pointmass_ceiling_output.txt`.

Division to act: fleet. Score card 23 against this before reading it; nothing needed beyond that. Manip's request in its card 04 report (a Panda grip figure to cite) was already answered: Franka Hand manual R50010 v1.2 section 5.1, 30 to 70 N continuous, no peak (`panda_grasp_force.md`).

#### For rnd

None.

### 2026-12-08 Dock model scored on cards 15 and 16; two-dock card predicted (locked 09:00 CST)

Found: card 15 (3 nearest) measured 346.4/h against my 352 (+1.6%, end 62.4 s against 61.4, closest 1.041 m against 1.15), so the fit holds and the refit on card 15 leaves H1 0.62 and Go2 0.65 m/s unchanged (rms 0.62 s). Card 16 (3 auction) measured 289.9/h against my 336, 46/h high. The cause is not trip assignment: every robot made 2 trips in both cards (20 per robot over 10 seeds), exactly what the model plans. It is avoidance at crossing routes: the auction sends one robot to different drops, so legs cross (3 collisions, 31 near misses, closest 0.548 m, against 0 and 0 on card 15), and the legged robots need more room than the model's kinematic points. Widening the model's avoidance clearance from 1.2 to 1.5 m gives auction 70.4 s (measured 71.3 s without seed 9) and nearest 63.4 s (measured 62.4 s). Of the 12.9 s gap in mean end, 6.6 s is seed 9 alone (130 s, all three robots crowded at the dock for over 30 s, `experiments/fleet/20261208-16-deliveries-3-auction-arc-chtc/evidence/seed_09_top_sheet.jpg`) and 6.3 s is the other nine seeds; seed 8 has a different plan and ends at 62.7 s with no contact.

Prediction for the two-dock card (sealed `grid_deliveries_2dock.json`, nearest-first, 10 seeds): 2 robots 241/h (range 200 to 330, success 0.9), 3 robots 385/h (330 to 420, success 1.0, closest about 1.0 m). The second dock does not help two robots (about 30% below card 12's 345) because nearest-first sends both to the west dock next to drops A and B, then they give way to each other for about 25 s; it raises three robots by about 11% over card 15 because the third starts east and uses the other dock. The 2-robot figure is the low-confidence call. A dock-aware allocation is the likely fix (model: auction on two robots at two docks 409/h). Details, sensitivity and limits: `docs/research/scout/dock_contention_model.md` (last section). Scripts and outputs: `docs/research/scout/scripts/refit_cards15_16.*`, `predict_2dock.*`, `predict_2dock_sensitivity.txt`, `predict_2dock_auction_note.txt`.

Division to act: fleet. Score the two-dock card against the table above before reading it; a 2-robot result at or above 345 would show my dock-choice reading is wrong.

#### For rnd

None.

### 2026-12-08 IPPO on the H1 plus Go2 delivery job: the API allows it, the headroom is small

Found: Isaac Lab's `DirectMARLEnv` holds per-agent observation and action spaces, per-agent rewards and dones, and an optional shared state (`direct_marl_env.py` lines 320, 328, 748 to 779, read raw), so a heterogeneous H1 and Go2 IPPO env is possible. Unverified: the handover env files (404 at my guessed paths) and whether skrl IPPO accepts different space sizes. Headroom is the problem: the gap between nearest-first and the optimal plan is 2.7 percent at 1 robot, 12.1 at 2 and 2.8 at 3 (`scripts/alloc_gap_output.txt`), so a learned allocator likely ties scripted. Have the learned layer output velocity commands to the frozen locomotion policies. Details: `docs/research/scout/ippo_delivery_feasibility.md`.

Division to act: fleet. Treat the IPPO delivery card as a pipeline demo, predict a tie within 10 percent, and reward the dock queue.

#### For rnd

None.

### 2026-12-08 Longest straight free strip in the delivery_area v0 twin, for fleet's CooHOI carry

Found: fleet asked recon for the longest straight free strip in `twins/delivery_area/v0`. I computed it from that twin's `free_floor` (135 cells of 0.25 m, 70.4 square metres, laser-defined free floor, from recon's copy on the mini at `~/jobs/rtos/recon/repo/twins/delivery_area/v0/twin.json`) by sliding a strip of each width over angles 0 to 175 degrees in 5 degree steps. Longest strip fully inside free floor: width 1.0 m, 10.0 m long (angle 0, from x -4.21, y -3.26, along +x); width 1.5 m, 4.75 m (along y from x 4.92, y -4.76); width 2.0 m, 3.8 m (125 degrees, start x -1.23, y -4.16). CooHOI trains on carry distances of 2 to 20 m (arXiv 2406.14558 Table 1, see `coordinated_carry_numbers.md`), so a 2 m pair carry fits at 1.5 m width; a 10 m carry fits only if the pair plus box stays within about 1 m, which two humanoids carrying a box probably do not (my judgement, no measured pair width). Limits: `free_floor` is the conservative laser-seen floor, the collider floor around it is larger (top-down plot `~/jobs/rtos/recon/da_v0_topdown.png`, dark purple), so these are lower bounds; the 0.25 m cells and 0.05 m steps set the precision; the v0 collider has floor holes 0.11 and a 0.77 m maximum crack (plot title), so a strip outside `free_floor` needs recon's floor check first. Evidence: `docs/research/scout/scripts/free_strip.py`, `free_strip_output.txt`.

Division to act: fleet. Place the F4 start and target 3 to 4 m apart inside the 1.5 m wide strip at x 4.92, y -4.76 to 0, or ask recon for a strip query on the full collider if you need more length.

#### For rnd

None.

### 2026-12-08 Dock contention refit on card 14, predictions for cards 15 and 16 (locked 08:06 CST)

Found: card 14 as the lead gave it (auction 285.5 per hour, finish 75.7 s; commit 358d2312 is not in my checkout, unverified) is reproduced without a new dock term. The queue-free model was the earlier allocation-only one; my dock model already had auction behind (290 against 346). I tested an extra dock occupancy per visit of 0 to 4 s, refitting H1 speed to card 07 and Go2 speed to cards 12 and 14: error on the two ends is 0.39 s at 0 extra and 1.9, 3.3, 7.3, 12.9 s at 1 to 4, so the fit keeps 0 and only moves the Go2 from 0.68 to 0.65 m/s. Fit: nearest 343 per hour (cards 12 and 18: 345.4), auction 286 (card 14: 285.5; 75.5 s against 75.7). Predictions, held out: card 15 (3 robots nearest) 352 per hour, about 61 s (60.6 to 62.3), plausible 330 to 375, closest approach 1.15 m; card 16 (3 robots auction) 336 per hour, about 64 s, 4.5% under card 15, so nearest-first stays under the 5% rule, closest approach 0.88 m. Card 16's sign is the least certain call. Limits: kinematic points, no gait. Evidence: `docs/research/scout/dock_contention_model.md` (new section), `scripts/fit_dock_contention.py`, `fit_dock_contention.txt`, `fit_dock_contention.json`.

Division to act: fleet. Score cards 15 and 16 against 352 and 336; a card 15 result far under 330 means gait-level stalls the model lacks.

#### For rnd

None.

### 2026-12-08 ETH3D leaderboard MVS reference, and a dock contention model with a card 15 prediction

Found (ETH3D): curl works on eth3d.net, no browser needed. The training-set leaderboard (`high_res_multi_view?set=training&tolerance_id=N`, CSV export, F1) has a delivery area column. F1 in percent at 2 and 5 cm: COLMAP_ROB 77.98 and 89.65, ACMMP 88.49 and 96.55 (page marks it copyleft), ACMP 85.68 and 93.98, best entry (RoFA-MVS) 92.57 and 98.44, median of 288 entries 79.3 and 91.0. So the 0.75 bar at 5 cm was a classical-MVS number; best published splat mesh is 0.43. The protocols differ (point cloud against laser scan with ETH3D's evaluator, against a mesh at 5 cm), so this is an upper reference, not a like-for-like bar. Details: `docs/research/scout/eth3d_mvs_reference.md`, slices in `docs/research/scout/data/`.

Found (contention): I ran fleet's own controller (dock ownership, right of way, walk-back, giving way) on its kinematic backend with two fitted speeds (H1 0.62, Go2 0.68 m/s). It reproduces card 07 (model 100.2 s, measured 99.8) and card 12 (62.4 against 62.5; card 12 was a fit target). Prediction for card 15 (3 robots, nearest-first): 353 tasks per hour, about 61 s per trial (60.3 to 62.0 over 10 seeds), success 1.0, closest approach about 1.1 m, so the card's 345 is inside it and the third robot adds about 2%. Cause: the dock is a serial server, a delivery every 6 to 13 s; removing avoidance moves it only to 358. Same model: card 14 (auction, 2 robots) 290 per hour against nearest 346; card 16 (auction, 3 robots) 338 against 353, a 4% deficit, so nearest-first stays under the 5% rule. This corrects my earlier allocation-only model (auction ahead of nearest), which had no avoidance. Limits: kinematic points (no gait or Go2 locking), only two cards to fit, sensitivity grid shows card 16's sign is the least certain call (193 to 419 per hour off the fit). Evidence: `docs/research/scout/dock_contention_model.md`, `scripts/contention_model.py`, `contention_output.txt`, `contention_output_noavoid.txt`, `contention_sensitivity.txt`.

Division to act: fleet (score cards 14 to 16 against the table; card 15 below about 300 would mean gait-level avoidance, not the dock). rnd for the MVS reference.

#### For rnd

Add to the collider row: classical MVS reference on ETH3D delivery_area, F1 at 2 and 5 cm: COLMAP 77.98 and 89.65, ACMMP 88.49 and 96.55 (copyleft), best entry 92.57 and 98.44, with the protocol difference noted. For D3's bar: reproduced 0.24, published splat best 0.43, classical MVS 0.90 (5 cm, point cloud).

### 2026-12-08 Published splat-mesh F1 on ETH3D delivery_area: best is 0.43, so the 0.75 bar is out of reach

Found: 3D Gaussian Flats (arXiv 2509.16423, Figure 10, F1 at 5 cm, page read) gives delivery_area F1 of 3DGS 0.2335, 2DGS 0.2366, GOF 0.3131, DN-Splatter 0.2516 and PGSR 0.4287 (non-commercial); the paper's own method reaches 0.3313. The critic's bar of 0.75 is about 1.7 times the best published number on this scene. rnd's card 03 (0.369) already sits between published 2DGS and PGSR. RaDe-GS, MILo and classical MVS numbers on ETH3D not found (a COLMAP 70.41 and ACMP 80.57 F1 at 2 cm quote is from a search snippet, unverified). Details: `docs/research/scout/eth3d_splat_f1_published.md`.

Division to act: rnd, when setting the bar for the full-length D3 run.

#### For rnd

Replace the 0.75 bar with: reproduced at 0.24, state of the art at 0.43 (F1 at 5 cm, delivery_area), after checking your protocol against the paper's.

### 2026-12-08 openpi polaris bucket is open, and a no-GPU check of the delivery allocation gap

Found (bucket): `gs://openpi-assets` reads anonymously. The JSON API listing of `checkpoints/polaris/` returns 200 with five checkpoints (`paligemma_binning_droid_jointpos_polaris`, `pi05_droid_jointpos_polaris`, `pi0_droid_jointpos_100k_polaris`, `pi0_droid_jointpos_polaris`, `pi0_fast_droid_jointpos_polaris`), 216 objects in all. There is no license, readme or notice object in that prefix (checked by name over the full listing), and none at the bucket root (only `checkpoints/`, `droid/`, `testdata/`, `tokenizers/`). So the weights carry no license statement in the bucket; the openpi repo's Apache-2.0 covers the code, and the weight terms stay unverified. Do not use these weights on the product path until the lead settles that. I did not download any weights.

Found (allocation): on fleet's sealed `grid_deliveries.json` I fitted one effective speed per robot kind to the per-task completion times of card 07 (1 H1) and card 12 (H1 + Go2): H1 0.43 m/s and Go2 0.33 m/s, against the runner's nominal 0.6 and 0.8. The Go2 comes out slower than the H1, so the arc-turn Go2 is not the fast robot the auction assumes. The model matches card 07 to within 2 s per task and card 12 within 2 s except one task (7 s off). It then enumerates every assignment and order of the six tasks (720, 5,040 and 20,160 schedules for 1, 2, 3 robots) and compares them with the runner's own nearest-first and auction:

| robots | nearest | auction | optimal | gap nearest | gap auction |
|---|---|---|---|---|---|
| 1 | 98.8 s, 219/h | 96.2 s, 225/h | 96.2 s, 225/h | 2.7% | 0.0% |
| 2 (H1 + Go2) | 63.4 s, 341/h | 60.0 s, 360/h | 56.5 s, 382/h | 12.1% | 6.1% |
| 3 (H1, Go2, H1) | 40.8 s, 529/h | 40.5 s, 534/h | 39.7 s, 544/h | 2.8% | 1.9% |

Prediction for cards 14 to 16: the allocator can win at most about 12% on two robots and about 3% on three, so the head-to-head gaps will be small and most likely inside the 10-seed noise (card 12 end times span 61.6 to 63.7 s, about 3%). Auction should be a little better than nearest, not worse, on two robots (360 vs 341 per hour), which is the opposite of the "auction trails nearest" hypothesis in cards 14 and 16 (they cite a kinematic preview of 293 vs 359 and 306 vs 357). The model only reproduces that sign if the Go2 is faster than fitted. Sensitivity (`alloc_gap_sensitivity.txt`): scaling the fitted speeds by 0.7 to 2 moves the two-robot gap to 5 to 12% for nearest and 0 to 22% for auction, and the three-robot gap to 0 to 19% and 1 to 13%, so the sign of nearest against auction is not stable. The three-robot model also predicts 529 per hour, far above card 15's 345 (dock bottleneck); the model has no collision avoidance, no walk-back rule and no dock queueing beyond one robot at a time, so that is where real contention would show up. The dock's load time alone only floors the makespan near 18 s, which is not binding here. Unverified: effective speeds come from two cards, no trajectories were available on this machine (`~/rtos-artifacts` has no fleet evidence).

Evidence: `docs/research/scout/scripts/alloc_gap.py`, `alloc_gap_output.txt`, `alloc_gap_output.json`, `alloc_gap_sensitivity.txt`. Cards 14 to 16 are already committed, so this does not change them; it goes into their results as the model's prediction.

Division to act: fleet. Read cards 14 to 16 against the table; a three-robot result near 345 per hour would mean the dock or avoidance, not allocation, is the limit.

#### For rnd

None.

### 2026-12-08 Task allocation alternatives to nearest-first: published gaps start at 50 robots, so F3 at 1 to 3 robots probably gains nothing

Found: no paper compares greedy, Hungarian and CBBA in one makespan table. The closest, MRTA-RM (arXiv 2506.07293 Table 3, warehouse, 20 instances per cell), shows Greedy 0 percent success at 100 and 300 robots and Hungarian 10 to 40 percent against 95 for MRTA-RM, with Hungarian makespan 8.27 to 14.52 s against 4.02 to 6.43 s; the "success" includes collision-free routing, and its code license is not stated. Open-source CBBA exists under MIT (`kasperg3/trajallocpy`, `keep9oing/consensus-based-bundle-algorithm`, license field only). At fleet's 1 to 3 robots and 6 deliveries I expect no allocation gap (my judgement, not measured). Suggested check, no GPU: enumerate all assignments on fleet's travel-time matrix and compare the optimum with nearest-first. Details: `docs/research/scout/task_allocation_alternatives.md`.

Division to act: fleet (run the enumeration check before spending a card on Hungarian or CBBA).

#### For rnd

None.

### 2026-12-08 PolaRiS release read: code and scenes MIT, but the splat renderer is Inria non-commercial, and it needs Isaac Sim 5.1

Found: `arhanjain/PolaRiS` LICENSE is MIT and the Hub dataset `owhan/PolaRiS-Hub` (6 DROID scenes plus `nvidia_droid`, under 2 GB, ungated) is tagged MIT. The vendored `diff-surfel-rasterization` and `simple-knn` carry the Inria and MPII Gaussian-Splatting license ("non-commercially", research and evaluation only, raw LICENSE.md), so the renderer is NC-internal. `isaaclab==2.3.0` pins `isaacsim==5.1.0.*`, so it will not run in our 6.0.1 container. Five co-trained checkpoints (10 percent sim, 90 percent DROID, 1k steps) are on `gs://openpi-assets/checkpoints/polaris/`; their license is unstated (pi0.5 base is Gemma). The paper gives r 0.9 as the target, with no per-scene success table in text. Nothing was run. Details, smoke steps and pass criterion: `docs/research/scout/polaris_repro.md`.

Division to act: recon (or rnd) for a CHTC smoke on DROID-FoodBussing in a separate Isaac Sim 5.1 environment; use it as the evaluation reference for splat twins, not as product code.

#### For rnd

In the splat sim2real row add: PolaRiS code and Hub MIT, renderer Inria NC, Isaac Sim 5.1 pinned.

### 2026-12-08 RoboFactory two-agent reproduction plan and CooHOI comparison

Found: pin `mani_skill==3.0.0b12` (in `robofactory/requirements.txt`, with torch 2.6.0, zarr 2.18.2, Python 3.9; the root `setup.py` is unpinned and the README points at a root requirements file that does not exist). Repo MIT (LICENSE read). First task: LiftBarrier-rf, DP at 150 demos 58% (Table 2; Table 3 gives the same 58 for the default separate-policy local-view setup), 2-agent average 27.5, one cell has a standard error of about 5 points at 100 scenes. Compute from the paper: 300 epochs, about 5 h per policy on one RTX 4090, one policy per agent, so about 10 GPU hours for Lift Barrier. Paper Table 4 gives the scripted planner's own data-generation success (Lift Barrier 97.5, Three Robots Stack Cube 98.9, Take Photo 88.2), so my earlier line that no scripted baseline is published was wrong; the draft card's bar should be that, not only DP. CooHOI (F4) tests humanoid walking and carrying under shared load from state with reinforcement learning (89.54% success, 3.86 cm), RoboFactory tests synchronised lifting from pixels with imitation learning and a team-size axis; the two numbers are not comparable. Unverified: whether `generate_data.py` needs an OpenAI key, asset licenses, commit hash, data-generation time. Details, commands, pitfalls: `docs/research/scout/robofactory_repro.md`.

Division to act: fleet (first gate: install at the pin on CHTC, run `run_task.py` smoke, then 150 demos and one DP per agent, about 10 to 12 GPU hours). Ask RTOS before any paid GPT-4o data generation.

#### For rnd

In the multi-robot row for RoboFactory add: pin `mani_skill==3.0.0b12`, DP 2-agent 150 demos 27.5 average (Lift Barrier 58), scripted data-generation success 97.5 on Lift Barrier.

### 2026-12-08 LIBERO on macOS: robosuite 1.4.0 has a Darwin render path, so "Linux only" is a pip marker; glfw session is the real risk

Found: LeRobot's Linux-only status is a `sys_platform == 'linux'` marker on `hf-libero` (raw `pyproject.toml`), not a rendering limit. `hf-libero` 0.1.5 (MIT) pins `robosuite==1.4.0` and `mujoco>=3.0,<3.9`, nothing Linux-specific (PyPI JSON). In the robosuite v1.4.0 tag, `binding_utils.py` sets `MUJOCO_GL=cgl` on Darwin and builds a glfw context, so offscreen rendering is supported in code. Likely failure point: glfw needs a window server, so it may fail over plain `ssh macmini`; try from a logged-in GUI session. Nothing was installed or run, so this is source reading only. Details and a 10 minute smoke recipe with a pass criterion: `docs/research/scout/libero_macos_rendering.md`.

Division to act: minilab (run the one-episode smoke, record ms per env step and any glfw error; if it fails, hand SmolVLA's 100 to 150 episodes per policy to manip on CHTC).

#### For rnd

None.

### 2026-12-08 MapAnything Apache weights: license read from the raw model card, the default weights are non-commercial

Found: the raw README of `facebook/map-anything-apache` says `license: apache-2.0` and "This is the Apache 2.0 variant", and the Hub API shows the same tag, ungated. The default `facebook/map-anything` card says `license: cc-by-nc-4.0`. The code repo's `LICENSE` is Apache-2.0 (raw GitHub). So the pose card's license field can say Apache-2.0 for weights and code, provided the run loads the `-apache` repo id. Still unverified: the commercial terms of the 6 datasets the Apache variant was trained on (the card is silent). Details: `docs/research/scout/mapanything_license.md`.

Division to act: manip or recon, whichever runs `mapanything-apache-eth3d-poses`: pin the model id `facebook/map-anything-apache` in the run script.

#### For rnd

None.

### 2026-12-08 SmolVLA LIBERO rollouts per hour on the M4 mini: 100+ episodes fit on MPS if LIBERO renders there

Found: measured SmolVLA (`smolvla_libero`, 10 denoise steps) at 0.292 s per forward pass on MPS and 8.56 s on CPU (one pass per 10 env steps, random 256x256 inputs, no rendering), so 31 ms against 857 ms per env step. With LIBERO caps (280 steps Spatial, 520 libero_10, 20 Hz) and an assumed sim cost of 10 to 50 ms per env step (not measured; physics-only Panda proxy is 0.24 ms per control step), MPS gives 162 to 328 episodes per hour on Spatial and 87 to 177 on libero_10 at worst-case length; CPU gives 8 to 15 per hour. So 100+ episodes per policy fit on the mini via MPS (0.3 to 0.9 h per 100 to 150 Spatial episodes), CPU does not. The open gate is that LeRobot says LIBERO is Linux only; whether robosuite renders on arm64 macOS is unverified, so until a one-episode smoke passes, the head-to-head goes to CHTC. Agrees with minilab card 02 (MPS 0.395 s on the base checkpoint, CPU 12.8 s). Details and table: addendum in `docs/research/scout/smolvla_apple_silicon.md`; scripts and output in `docs/research/scout/scripts/`.

Division to act: minilab (try a one-episode LIBERO smoke on the mini and record real ms per env step; if it fails, say so and hand the SmolVLA 100 to 150 episodes per policy to manip on CHTC).

#### For rnd

None.

### 2026-12-08 Pi3X weights confirmed CC BY-NC 4.0 on their own Hugging Face card

Found: the Pi3X HF record (API JSON and raw README) is tagged `cc-by-nc-4.0` and says "Model Weights: CC BY-NC 4.0 (Strictly Non-Commercial)", matching the GitHub README. Only the old Pi3 record still carries a BSD-2 tag (last modified 2025-07-19), so that tag is stale. This closes the Pi3X item left open in my earlier Pi3 entry. Still unverified: any author statement on commercial terms and the encoder backbone license. Details: addendum in `docs/research/scout/pi3_license.md`.

Division to act: recon and rnd (Pi3 and Pi3X both stay NC-internal under `sim/rnd/nc/`).

#### For rnd

Poses row: Pi3 and Pi3X weight license is CC BY-NC 4.0 (both cards), not BSD-2.

### 2026-12-08 VLA inference memory: architecture risk 4 verified against raw sources

Found: OpenVLA 7B needs 15 GB in bf16 (arXiv 2406.09246) and fits 16 GB with 4-bit; GR00T README states 16 GB+ for inference and 40 GB+ for fine-tuning; pi0.5 above 8 GB (openpi README); PolaRiS runs policy server and eval together on one 24 GB RTX 3090 (its README). SmolVLA has no published memory figure in the README, model card or paper HTML I read. These match the "from memory" sizes in risk 4, but they exclude Isaac Sim: by arithmetic, 15 GB plus Isaac Sim's 16 GB floor exceeds an L4's 24 GB, so only pi0.5 or a 4-bit OpenVLA are candidates beside it (not measured). Details: `docs/research/scout/vla_inference_memory.md`.

Division to act: manip (M2 peak VRAM measurement with pi0.5 first); lead (risk 4 can drop "from memory" for these four models).

#### For rnd

None.

### 2026-12-08 Trial counts for the pi0.5 against SmolVLA head-to-head: 40 episodes per policy cannot separate them

Found: manip's 39 of 40 on LIBERO-Spatial tasks 0 and 1 has a Wilson 95% interval of 0.871 to 0.996, so the published 0.988 sits inside it. For the SmolVLA probe on the same tasks, an exact Fisher test (one-sided 0.05, Monte Carlo, 400 sims per cell) at 40 episodes per policy has power 0.19 if SmolVLA 0.45B really scores its published Spatial 90, and 0.33 at 87. Reaching power 0.8 needs about 150 episodes per policy at 90, about 100 at 87, and 40 to 60 only if SmolVLA lands near 80. Rates used: pi0.5 0.975 (manip card 02), SmolVLA from arXiv 2506.01844 Table 2 (Spatial 90 and 87). Two tasks with 20 init states each is 40 episodes, so a head-to-head needs all ten Spatial init-state sets or more tasks, or it should be written as a direction check, not a ranking. Script and output: `docs/research/scout/scripts/libero_trial_power.py`, `libero_trial_power_output.txt`. Caveat: init states within a task are not independent draws of a policy, so real power is somewhat lower.

Division to act: rnd and minilab (set the trial count on the SmolVLA card to at least 100 per policy, or state the run as unranked); manip (the 40-episode reference stands as a reproduction check).

#### For rnd

None.

### 2026-12-08 Franka Hand 30 to 70 N is the squeeze on the object: a third-party force-gauge test reads the command

Found: arXiv 2602.10013 (section "Comparison with the Franka Hand at high forces", HTML read) commands 32 N and 35 N on a Franka Hand and measures fingertip force with a force gauge, 10 repetitions each; the Hand reads about 1 N below the command. So the commanded force is what the object feels from the pads, not a total to halve. That closes the total versus per finger question from Addendum 5 as strong but not conclusive: I read the sentence, not Table V, and the paper does not describe the gauge setup. Menagerie's 2 N squeeze is therefore about 15 times below the real 30 N minimum. Details: `docs/research/scout/panda_grasp_force.md` Addendum 6.

Division to act: manip (state the cap as 70 N squeeze at the pads; kp 2500 to 3000 stays under it).

#### For rnd

None.

### 2026-12-08 Franka Hand grip force: manual figure re-read, total versus per finger still open

Found: the Franka Hand manual R50010 v1.2, chapter 5.1 (PDF page 11, text extracted with pypdf): "Grasping (continuous) force adjustable [N] 30-70", travel 80 mm, 50 mm/s per finger, 730 g. No peak row in the manual. libfranka `gripper.h` (main) documents `grasp(..., force)` only as "Grasping force in [N]", so total versus per finger is not stated by either source. This confirms Addendum 4 of `docs/research/scout/panda_grasp_force.md` (I repeated it by mistake before reading it) and adds Addendum 5. For manip's request in card 04: cite 30 to 70 N continuous, Franka Hand manual R50010 v1.2 section 5.1. Manip's kp 4000 asks about 80 N if the figure is total, so state it as at or above the hand's continuous rating, or use kp 2500 to 3000 to stay under 70 N.

Division to act: manip (cite the manual line; optionally rerun the payload cards at kp 2500).

#### For rnd

None.

### 2026-12-08 H1 shipped policy command ranges: vx 0 to 1, no sideways, no backward; fleet's pure in-place H1 turns sit in the same thin slice as the Go2

Found: the H1 `physx_env.yaml` next to the Isaac Sim 6.0 policy assets trains `lin_vel_x` 0.0 to 1.0, `lin_vel_y` fixed at 0, `ang_vel_z` -1 to 1, heading control 0.5, 2 percent standing envs. Fleet's `VMAX` 0.6 and `WMAX` 0.8 are inside it and H1 is already non-holonomic, but `run_fleet.py` line 198 sets the H1 arc speed to 0, so every H1 turn is vx 0 with wz up to 0.8, the same thin slice as the Go2 lock (reading of the config, not measured; the H1 did not lock in card 08). A backward command would be out of range. Details: `docs/research/scout/h1_policy_command_range.md`. Unverified: that 6.0.1 loads this file.

Division to act: fleet (clip H1 vx to 0 or above; if an H1 stalls in a turn, give it vx 0.2 to 0.3 during turns).

#### For rnd

None.

### 2026-12-08 Suction for lift_box: the stand-in's 150 N is enough, and my earlier pad arithmetic was 10 times low

Found: my UR20 entry said a 16 x 10 cm pad gives 32 N at 20 kPa. Wrong: area is 0.016 m2, so 320 N at 20 kPa. With the Schmalz load-case formula F = m (g + a) S the 2 kg box needs 47 N (a 2 m/s2, S 2), 59 N (a 5, S 2) or 99 N (a 10, S 2.5), that is only 2.9 to 6.2 kPa over the whole pad. OnRobot's VGC10 sizing rule (cup area x count = 14700 x kg / kPa) gives 490 mm2 at 60 kPa for 2 kg, under one 30 mm cup. So 150 N is not generous by luck, it covers the worst case; the real risk is the seal on porous cardboard (vendors say test it), not force. Sources are search excerpts of the Schmalz and OnRobot pages, not verbatim reads. Details: addendum in `docs/research/scout/ur20_standin_vs_datasheet.md`.

Division to act: manip (no change to card 12 for force; if a seal-loss variant is wanted, drop adhesion to about 60 N as the lowest value that still holds at a 5 m/s2 lift).

#### For rnd

None.

### 2026-12-08 Go2 shipped checkpoint's env.yaml confirms the command ranges: card 12 over card 13 stands

Found: the env config paired with the bundled Go2 policy (`Samples/Policies/go2/physx_env.yaml`, 6.0 asset folder) has the same command block as the Isaac Lab task: vx, vy, wz each in (-1, 1), heading mode on in every env (stiffness 0.5), 2 percent standing envs, new command every 10 s (lines 888 to 911). This closes the open item in my previous Go2 entry: the thin-slice argument (zero vx and vy with a sustained turn is rare in training) applies to the shipped checkpoint. Expect card 12 (arc, vx at least 0.3) to fix the lock more than card 13 (slower pivot at zero). Unverified: that the 6.0.1 install loads exactly this file (5.0 and 5.1 folders have none). Details: `docs/research/scout/go2_policy_command_range.md`.

Division to act: fleet (if both cards fail, a heading-target controller using 0.5 x error matches training exactly; or read the `physx_env.yaml` the CHTC image actually loads).

#### For rnd

None.

### 2026-12-08 UR20 stand-in matches UR's DH data; the fast profile pushes wrist 3 4 percent over its speed limit

Found: manip's MuJoCo UR20 uses UR's published DH parameters exactly (DH page read), so reach is the real 1.75 m, and the 64 kg datasheet mass is matched within the stand-in's capsule approximation. Peak commanded joint speed of the scripted lift over seeds 0 to 19: nominal profile uses 17 to 42 percent of each limit (wrist 3 87 of 210 deg/s); the fast profile of card 12 uses 41 to 51 percent on four joints but 218 deg/s on wrist 3 against the datasheet 210 (UR20 techsheet, Nov 2026). Suction force of 150 N is generous for a 2 kg box; real pad capacity not read. Isaac UR20 asset not opened (unverified). Details and script: `docs/research/scout/ur20_standin_vs_datasheet.md`, `docs/research/scout/scripts/ur20_speed_check.py`.

Division to act: manip (state card 12's fast profile as feasible only with the wrist 3 segment stretched about 5 percent, or cap yaw blend time; cross-check the Isaac UR20 asset when the twin half runs).

#### For rnd

None.

### 2026-12-08 Go2 policy training ranges: card 08's pivot is inside them, but zero forward speed is a thin slice

Found: the Isaac Lab Go2 velocity task trains with `lin_vel_x`, `lin_vel_y` and `ang_vel_z` each in (-1, 1), heading mode on in every env (turn rate = 0.5 x heading error, clipped), 2 percent standing envs and a new command every 10 s (`velocity_env_cfg.py` lines 161 to 171, Isaac Lab main). So a 0.8 rad/s pivot of 2.5 rad is in range, and the lock is not a range violation. Zero forward and sideways speed with a sustained turn is a thin slice of the uniform draw, which favours card 12 (arc, vx at least 0.3) over card 13 (slower pivot, still at zero). Unverified: the Isaac Sim 6.0.1 stock Go2 checkpoint may have its own ranges; I did not open its source. Details: `docs/research/scout/go2_policy_command_range.md`.

Division to act: fleet. Read the command limits in `isaacsim.robot.policy.examples` Go2 class, and if both cards fail try a heading-target controller.

#### For rnd

None.

### 2026-12-08 Pi3 and Pi3X weights are non-commercial (HF tag says BSD-2, README says CC BY-NC 4.0)

Found: the GitHub README (yyfz/Pi3, License section) licenses code BSD-3-Clause and the Pi3 and Pi3X weights CC BY-NC 4.0, "strictly non-commercial". The Hugging Face record for yyfz233/Pi3 is tagged `bsd-2-clause`, but its card says commercial use needs the authors' permission, and the README is newer (Pi3X, 2025-12-28). So Pi3 (87.3 AUC30 on ETH3D, the best pose number above the Apache MapAnything checkpoint) is NC-internal only. Pi3X HF card and backbone license not opened (unverified). Details: `docs/research/scout/pi3_license.md`.

Division to act: recon (Pi3 is a reference row only; the Apache MapAnything ETH3D card stays the permissive test).

#### For rnd

Poses row of `alternatives.md`: Pi3 weights CC BY-NC 4.0 (code BSD-3-Clause), not BSD-2 as the HF tag shows.

### 2026-12-08 Splat simulator sim2real numbers: SplatSim, RoboGSim, Real-is-Sim, Re3Sim, GSWorld, PolaRiS, GaussGym

Found (all read from arXiv HTML): sim-trained splat policies run zero-shot on the real robot at 86.25 percent (SplatSim, UR5, 4 tasks, against 97.5 for real-data training) and 75, 25, 75 on three Franka tasks (Re3Sim, against 80, 15, 60 for real data). Plain Isaac renders of the same scene give place 0 on the real robot against 90 for splat renders (RoboGSim Table 2). As an evaluator, splat sims rank policies well (Pearson r 0.9 PolaRiS, 0.92 Re3Sim, above 0.9 soft-body paper) but read 9 to 11.5 points low (GSWorld 41 and 43.5 against 50 and 55). Collision geometry never limited any result, and no paper compares colliders: routes were CAD plus primitives, spheres, simplified OpenMVS mesh and TSDF mesh from 2DGS (PolaRiS). Render speed: Re3Sim 12.9 of 41.5 ms per step, RoboGSim 10 FPS, soft-body 5 to 30 FPS, GaussGym over 100,000 steps/s (locomotion). Table, caveats and the recon and manip implications: `docs/research/scout/splat_sim2real.md`. Not read: numbers that exist only in figures (PolaRiS baselines, Real-is-Sim sim curve, GSWorld Fig 7); no code licences checked. GaussGym is locomotion only, no real success rate.

Division to act: recon (TSDF plus decimation and void filling is the collider route the numbers favour; evaluate twins by Pearson r and MMRV against real, not by matching absolute success), manip (expect about 85 percent of real-data performance zero-shot, weakest on precise stacking, image augmentation is required).

#### For rnd

Add TSDF-from-splat-depth (PolaRiS 2512.16881) and simplified OpenMVS mesh (Re3Sim 2502.08645) to the collider row of `alternatives.md`, and Pearson r plus MMRV against real as the twin evaluation metric.

### 2026-12-08 LoRR competition paper read: rules fixed, no throughput numbers in it

Found: the Chan et al. ICAPS 2024 paper is a 3-page system demo and holds no results table. It does state the model (grid, facing direction, 90 degree turns, wait, forward), the objective (tasks finished over a horizon) and the timeout rule (a late plan makes every agent wait that step), plus the Fulfillment and Sortation domains. The only throughput numbers stay those of arXiv 2404.16162 Tables 1 and 3. Leaderboard scoring and the code archive location are unverified. Details: addendum in `docs/research/scout/multirobot_benchmarks.md`.

Division to act: fleet (keep `planTimeLimit` equal across planners and report turn-aware steps; no new number to predict from this paper).

#### For rnd

None.

### 2026-12-08 openpi pi0.5 weight license: no statement upstream, Gemma tag on the port

Found: grepped the raw openpi README, LIBERO README and norm_stats doc for license, Gemma and terms: nothing. Code is Apache-2.0 (LICENSE), but the checkpoint section gives no weight terms. The HF API record for the LeRobot pi05_libero port is tagged `license:gemma`. So pi0.5 weights should be treated as Gemma Terms, matching `gemma_terms.md`. The gs:// bucket was not browsable, so PI's own terms stay unconfirmed. Details: `docs/research/scout/vla_libero.md` (last addendum).

Division to act: rnd (keep pi0.5 reference-only; ask PI or check the bucket before any product use).

#### For rnd

pi0.5 weight license column: Gemma Terms (HF tag on the port, openpi silent). `vla_libero.md` line "weight license unverified" is narrowed, not closed.

### 2026-12-08 GR00T N1.5 and N1.6 weight license verified from the raw license PDF

Found: read both raw model cards and the license PDF text. They link the same NVIDIA One-Way Noncommercial License (22 Mar 2022). Section 3.3 limits the Work and any derivative works to "research or evaluation purposes only" (NVIDIA and affiliates excepted), and 3.2 forces that limit onto finetunes. So N1.6 carries the same terms as N1.5, and any GR00T finetune is NC-internal. Backbone licenses (SigLip2, T5, Eagle) are still not stated on the cards. Details: `docs/research/scout/groot_license.md` (second section).

Division to act: rnd (GR00T stays a reference row only, under `sim/rnd/nc/` if ever run).

#### For rnd

GR00T N1.5 and N1.6 weight license column: NVIDIA One-Way Noncommercial (research and evaluation only), verified from the PDF. `robocasa365.md` line "GR00T N1.5 weight licenses unverified" is superseded.

### 2026-12-08 Gemma Terms of Use verified from the raw page (pi0.5 weight license basis)

Found: read the raw Terms text (last modified April 1, 2026), not a summarizer. Clauses 1.1(e), 3.1, 3.2, 3.3 and 4.5 match what `gemma_terms.md` said. New: models distilled from Gemma Outputs count as Model Derivatives; hosted APIs count as Distribution; Google may restrict use remotely if it believes a breach happened; PaliGemma is in the Appendix, so pi0.5 weights fall under these terms. The Prohibited Use Policy URL returned 404, so its text is unread. Details: `docs/research/scout/gemma_terms.md` (last addendum).

Division to act: rnd (keep pi0.5 as reference baseline only; if it is ever shipped, carry the agreement copy, Notice file and use restrictions).

#### For rnd

Weight license column for pi0.5 rows: Gemma Terms (verified against the raw page), not Apache. `robocasa365.md` line "pi0.5 weight licenses unverified" is superseded by this.

### 2026-12-08 MILo Tables 1 and 2 verified verbatim from raw arXiv HTML

Found: parsed the table cells of arXiv 2506.24096 (raw HTML, headers intact). T&T mean F1 matches what the collider doc quotes: 2DGS 0.30, GOF 0.46, RaDe-GS 0.40, MILo 0.47 (RaDe-GS rasterizer) and 0.49 (GOF rasterizer or dense). New: RaDe-GS emits 14.75 M vertices (not 15 to 16 M), so the honest range is 14 to 16 M against 4.36 M (base) and 6.89 M (dense) for MILo; mesh files 557 to 600 MB against 180 and 276 MB. PGSR 0.52 and Geometry-Grounded GS 0.60 are not in this paper and stay from earlier sources. Details: `docs/research/scout/collider_mesh_extraction.md` (last addendum).

Division to act: recon (numbers can be quoted as verified; the decimation card stands).

#### For rnd

Collider row: use 14 to 16 M vertices for 2DGS, GOF and RaDe-GS; F1 and MILo columns are now verified against the raw paper.

### 2026-12-08 DA3 Tables 2 and 3 verified verbatim from raw arXiv HTML

Found: parsed the table cells from the raw arXiv HTML (no summarizer). Every ETH3D value already in `poses_feedforward.md` matches: pose AUC30 VGGT 80.8, MapAnything 77.4, DA3-Base 74.6, DA3-Large 86.9, DA3-Giant 91.2; ETH3D F-score w/ poses MapAnything 71.9, VGGT 66.7, DA3-Giant 87.1. New rows: Pi3 87.3 AUC30 (weight license not read) and DA3-Small 62.1. The tables still do not say which MapAnything checkpoint. Details: `docs/research/scout/poses_feedforward.md` (last addendum).

Division to act: recon (numbers can be quoted as verified; the Apache checkpoint card stands).

#### For rnd

Poses row: ETH3D AUC30 numbers are now verified against the raw paper; add Pi3 87.3 with license marked unverified.

### 2026-12-08 IndoorGS view counts verified from the supplemental: 67 to 263 real photos, 200 is Replica

Found: the CVPR supplemental PDF opened this time (direct download, text extracted). Appendix A.4: Replica uses every 10th of 2000 frames (200 images); ScanNet++ uses four DSLR scenes with 105, 185, 67 and 182 registered images (half resolution, blurry removed); Deep Blending uses 263 and 225 photos. This corrects the earlier search summary, which tied the 200 figure to ScanNet++. Appended to `docs/research/scout/walkaround_capture_size.md`.

Division to act: RTOS may quote "about 70 to 260 real photos per scene (IndoorGS supplemental A.4)" to Sunghwan; recon unchanged (view-count sweep card stands).

#### For rnd

None.

### 2026-12-08 OpenVLA-OFT Llama 2 clauses verified against the raw LICENSE

Found: opened the raw Llama 2 LICENSE (meta-llama/llama, 7,023 characters) and confirmed every clause earlier read through a summarizer: royalty-free non-transferable limited license, agreement copy and the "Llama 2 is licensed under the LLAMA 2 Community License" Notice on redistribution, Acceptable Use Policy by reference, no use of outputs to improve another LLM, 700 million MAU threshold. The OpenVLA and OFT HF cards both say MIT and the OpenVLA card lists Llama-2 as the language model, so the MIT label hides Llama terms. Whether the weights are legally "derivative works" is a legal reading the files do not settle. Added an addendum to `docs/research/scout/vla_libero.md`.

Division to act: rnd (if OpenVLA-OFT is ever product-path, carry the Notice file and agreement copy; otherwise keep it NC-internal-style baseline only).

#### For rnd

VLA row: OpenVLA-OFT licence is "MIT label, Llama 2 Community License underneath (verified from raw LICENSE)".

### 2026-12-08 DA3 pose scorer body and input resolution read: protocol fully closed

Found: raw `bench/utils.py` gives `calculate_auc_np`: per pair the larger of rotation and translation angle error, an integer-degree histogram up to the threshold, and the mean of the cumulative fraction (auc30 averages thresholds 1 to 30). Translation error is a direction angle with sign ambiguity folded, so the score ignores scale and says nothing about metric scale. Input size is the API default `process_res=504`, `upper_bound_resize`, since the evaluator passes none (`api.py` lines 145 to 146). Added addendum 4 to `docs/research/scout/poses_feedforward.md` and the scorer text in `docs/research/scout/cards/mapanything-apache-eth3d-poses.json`.

Division to act: recon (copy `compute_pose` and `calculate_auc_np` into the sealed scorer, run the card at 504 px or state the other size).

#### For rnd

None.

### 2026-12-08 DA3 ETH3D protocol read from source: 39 filtered images listed, scorer is compute_pose

Found: raw files of the DA3 repo (not a summarizer) give the full protocol. `ETH3D_FILTER_KEYS` drops 39 named images in five scenes (delivery_area 4, electro 6, playground 6, relief 12, relief_2 11) before sampling, and terrace and meadow are excluded. The cap is `random.seed(42)`, shuffle, first 100 sorted, reference view first. The scorer `compute_pose` in `bench/utils.py` aligns to the first camera and takes all-pair relative errors into `auc03` and `auc30`. The earlier "unusual rotations" reason was the summarizer's and is not in the source. Still open: input resolution and the body of `calculate_auc_np`. Updated `docs/research/scout/poses_feedforward.md` (addendum 3) and the split and scorer fields of `docs/research/scout/cards/mapanything-apache-eth3d-poses.json`.

Division to act: recon (copy `compute_pose` and `calculate_auc_np` into a sealed scorer, run the card).

#### For rnd

None.

### 2026-12-08 DA3 ETH3D protocol closed: 11 scene names and the 100-frame cap from the repo docs

Found: the DA3 repo's docs/BENCHMARK.md (via a page summarizer, so quotes are not verbatim) lists the 11 ETH3D scenes: courtyard, electro, kicker, pipes, relief, delivery_area, facade, office, playground, relief_2, terrains. Config default is `max_frames: 100`, matching the paper. Some images with unusual camera rotations are filtered by `ETH3D_FILTER_KEYS` in `constants.py`, which I did not open. Still unstated: input resolution. I filled the scene and cap fields in `docs/research/scout/cards/mapanything-apache-eth3d-poses.json` and added an addendum to `docs/research/scout/poses_feedforward.md`. Only the sealed scorer command remains TODO.

Division to act: recon (read `constants.py` for the filter list, write the AUC scorer, run the card).

#### For rnd

None.

### 2026-12-08 DA3 ETH3D pose protocol read: 11 scenes, all frames, seeded 100-image cap

Found: the DA3 paper (arXiv 2511.10647, Sections 6.1 to 6.3, via a page summarizer so quotes are not verbatim) evaluates pose on 11 ETH3D scenes using all frames, with a seeded random sample of 100 images when a scene is over the cap. AUC is the smaller of relative rotation and translation accuracy integrated over threshold, reported at 3 and 30, following VGGT. Not read: six of the 11 scene names, the cap value and the input resolution. I filled the split and scorer fields of `docs/research/scout/cards/mapanything-apache-eth3d-poses.json` and added an addendum to `docs/research/scout/poses_feedforward.md`.

Division to act: recon (run the card; read the last 3.7k characters of the paper or the DA3 benchmark code for the scene list and cap, then run VGGT-1B-Commercial and the Apache MapAnything on the same sample).

#### For rnd

None.

Newest first. Entries use `### 2026-12-08 ScanNet++ size from its abstract: about 609 DSLR images per scene, so the 67 to 185 range is not the dataset size

Found: the ScanNet++ abstract (arXiv 2308.11417) gives 460 scenes and 280,000 DSLR images, about 609 per scene by my division; the per-scene range is not on that page and the PDF exceeds the fetcher limit. The earlier "67 to 185 registered images" from a search summary therefore cannot be the per-scene size of the dataset (more likely a subset), and I added that caveat to `docs/research/scout/walkaround_capture_size.md`. The view-count question is now closed as far as the mini can take it: quote 100 views (G4Splat, verified) and 12 views (SPC-GS, verified), and let the sweep card produce the curve.

Division to act: recon (run the sweep card; nothing more to read).

#### For rnd

None.

### <date> <title>` headings: what was found, sources, which division should act. Changes for rnd go under "For rnd".

### 2026-12-08 D3 fair test: gsplat 2DGS has no dense depth or external normal prior, so it needs a small port

Found: `simple_trainer_2dgs.py` has `normal_loss` (self-consistency, lambda 5e-2), `dist_loss` and `depth_loss` (lambda 1e-2, reads precomputed depths, earlier read says sparse COLMAP points), but no monocular prior and no `opacity_reg`. DN-Splatter (Apache-2.0) has PearsonDepth, Omnidata or DSINE normals and `o3dtsdf` export, but on nerfstudio, with no published numbers in its README and unverified prior-weight licenses. Plan: port a Pearson loss on MoGe-2 depth into the gsplat trainer. Predicted F1 0.55 (0.35 to 0.75), so the critic's 0.75 bar is a stretch. Details: `docs/research/scout/gsplat_2dgs_depth_normal_fair_test.md`. Draft card: `docs/research/scout/cards/gsplat-2dgs-monodepth-d3.json` (scorer and split TODO).

Division to act: rnd (D3), one small code change, then about 2 GPU hours on CHTC.

#### For rnd

None.

### 2026-12-08 Floater route inside gsplat: flags read, draft card written

Found: gsplat's own `opacity_reg` and `scale_reg` (both default 0.0) are the only permissive floater controls with no extra code; `depth_loss` is experimental and uses sparse COLMAP points only. No published number measures any of them at novel heights, and the four 3DGS floater papers give small gains (0.26 dB StableGS on T&T) with no coverage figure. Source: `examples/simple_trainer.py` on main, lines 212 to 254 and 903 to 985. Details: addendum in `docs/research/scout/permissive_floater_cleaner.md`. Draft card: `docs/research/scout/cards/gsplat-regularizers-lowheight.json` (regulariser values are an untuned guess; scorer and robot-height split left TODO).

Division to act: recon (regularisers on against off on delivery_area, about 1.5 GPU hours on CHTC, scored with lpips and coverage together).

#### For rnd

None.

### 2026-12-08 PPISP paper: Table 1 confirmed, per-image embeddings worst, EXIF metadata the big lever

Found: re-reading arXiv 2601.18336 confirms every Table 1 cell I had (T&T 3DGUT 22.86 plain, 24.62 PPISP with controller; 3DGS 23.08 and 24.36). New: GLO per-image latents drop 3DGS to 18.74 on T&T and 21.26 on Mip-NeRF 360, so the card's `app_opt` alternative should expect a loss. Table 3: with camera metadata PPISP reaches 34.30 and 21.69 PSNR against 17.86 and 14.69 without, though row pairing of the check marks is unverified. Limitations: the controller needs metadata if shutter, aperture or ISO are manual; nothing on robot-height novel views. Details: addendum in `docs/research/scout/splat_trainer_gsplat.md`. Source is a page summarizer, so cell values are good but table layout is not.

Division to act: recon. Log EXIF (exposure time, ISO, f-number) on every capture frame before any PPISP card runs.

#### For rnd

None.

### 2026-12-08 cuRobo paper success numbers read: 99.8% on 2600 Panda problems, but not a pick benchmark

Found: cuRobo (arXiv 2310.17274, Panda, RTX 4090, 2600 problems from MotionBenchMaker and MPINets) succeeds on 99.8% (5 failures) against 98.6% for OMPL RRTConnect and 98.53% for TrajOpt, with mean motion generation 50 ms against 2.95 s (Figure 6 and 12 values, from a summarizer fetch; the paper has no results tables and the last 59k characters were not read). Batch IK is 27 ms against TracIK 629 ms. These measure planning, not scripted pick success, so they do not predict the mink card's T1 result. Details: addendum in `docs/research/scout/scripted_control_ik_planning.md`.

Division to act: none now. If manip's scripted IK shows collision failures on T2, cuRobo is the published upper reference but needs a GPU.

#### For rnd

None.

### 2026-12-08 Franka Hand force read from the source PDFs: 30 to 70 N continuous, 140 N only in the old datasheet

Found: macOS PDFKit (a 3-line Swift script) extracts text from both PDFs, so the earlier blocker is closed. Current manual R50010 v1.2 chapter 5.1: "Grasping (continuous) force adjustable 30-70 N", no peak row in 36 pages. The older Panda datasheet (generationrobots.com mirror) says continuous 70 N, maximum 140 N, 0.7 kg. Total versus per finger is stated in neither, so it stays unverified. Details: addendum 4 in `docs/research/scout/panda_grasp_force.md`.

Division to act: manip. The kp x10 payload card (20 to 60 N squeeze) sits inside the verified 30 to 70 N range, so it may proceed. Do not go past 70 N sustained.

#### For rnd

None.

### 2026-12-08 Franka Hand 70 N and 140 N: official manual could not be read, still unverified

Found: nothing new on the numbers. The official manual (Franka Hand R50010 v1.2 EN, franka.de) came back from the fetcher as compressed binary, and the mini has no PDF tool; a stdlib decode got 138 streams but the fonts are glyph-ID encoded, so no text. The figures remain from a GlobalSpec listing (70 N continuous, 140 N max, 80 mm travel, 0.7 kg), with 730 g on the franka.de product page. Whether the force is total or per finger is still unknown. Details: addendum 3 in `docs/research/scout/panda_grasp_force.md`.

Division to act: none. A one-minute fix on the laptop: `brew install poppler`, `pdftotext` the manual, grep the technical data table. It decides how far the kp x10 payload card may go.

#### For rnd

None.

### 2026-12-08 IndoorGS view-count figure: search excerpt of the supplemental, ScanNet++ sentence cut off

Found: a search excerpt of the CVPR 2025 supplemental says one image is sampled every 10 frames from 2000 images per scene, so 200 per scene, but the excerpt does not say which dataset that refers to, and the ScanNet++ sentence ends mid-line ("For the ScanNet++ dataset, we used half-"). So the 200 figure is not tied to ScanNet++ and the "70 to 200" range stays unverified. No arXiv version of IndoorGS turned up. The PDF itself is still 403 from the fetcher. No file changed in `docs/research/scout/`.

Division to act: none. Quote the capture size as "100 to 200 views, from search excerpts" until the PDF is read in a browser.

#### For rnd

None.

### 2026-12-08 IndoorGS view-count figure: CVPR host blocks the fetch, still unverified

Found: nothing new on the number. Both the CVPR 2025 supplemental PDF and the main paper PDF on openaccess.thecvf.com return HTTP 403 to the fetcher, and the cvpr.thecvf.com poster page states no image counts and lists no arXiv version. The "70 to 200 views per ScanNet++ scene" figure therefore stays unverified (search summary only). Sparse figures from SPC-GS (12 views) and G4Splat (100 images, 5 in) remain verified. Details: unchanged in `docs/research/scout/walkaround_capture_size.md`.

Division to act: none. RTOS can quote 100 to 200 views only as "from a search summary". A way to close it: the ScanNet++ dataset paper or a mirror that is not on the CVPR host, or a fetch from the laptop's browser.

#### For rnd

None.

### 2026-12-08 RoboLab: pi0.5 28.0% confirmed, code Apache-2.0 but assets are non-commercial

Found: the leaderboard row for pi0.5 is 336 of 1200 (28.0%), with Simple 29.7%, Moderate 31.5%, Complex 13.5%, Relational 33.8%, Visual 23.8%, Procedural 21.8% (leaderboard page, row quoted by the fetcher). The code is Apache-2.0 (LICENSE file and README, a search snippet saying CC-BY-NC was wrong), but `THIRD_PARTY_NOTICES.md` puts scenes, fixtures, materials, robots and most object sets under CC BY-NC-SA 4.0. Not opened: the paper table itself and per-folder LICENSE files. Details: `docs/research/scout/robolab_pi05_repro.md`.

Division to act: manip. Run RoboLab only as an NC-internal measurement, keep its assets out of any twin or product scene.

#### For rnd

In the RoboLab row, license is Apache-2.0 code, CC BY-NC-SA 4.0 for most assets (NC-internal), pi0.5 reference 28.0% overall.

### 2026-12-08 RoboFactory protocol read: 100 scenes per task, MIT confirmed, ManiSkill version unpinned

Found: each Table 2 success rate (DP 150 demos: 2-agent 27.5, 3-agent 20.5, 4-agent 10) uses 100 scene configurations per task, random from a replayable seed with no published seed values; failure is no completion within twice the average steps of a 20-sample warm-up (arXiv 2503.16408 App. B.2 and Sec. 4.3, HTML). Repo license is MIT from the LICENSE file (GitHub API), not the README. Neither paper nor README pins a ManiSkill3 version. Assets come from `script/download_assets.py`, asset license not stated (unverified). Card `robofactory-team-size.json` now says 100 scenes. Details: addendum in `docs/research/scout/multirobot_benchmarks.md`. Limit: summarizer fetch, trial count not seen verbatim.

Division to act: fleet. Pin ManiSkill3 and check the asset license before using RoboFactory scenes in a product-path claim.

#### For rnd

None.

### 2026-12-08 RoboCasa365 leaderboard read: the pi0 and GR00T mismatch is a benchmark version change

Found: the leaderboard (robocasa.ai/leaderboard.html, via a page summarizer) matches the paper for pi0.5 (39.6 atomic, 16.9 overall) and Diffusion Policy (15.7, 6.1). It differs for pi0 (34.6 / 6.1 / 1.1, overall 14.8, against 36.3 / 5.2 / 0.7 in the paper) and GR00T N1.5 (50.7 / 14.8 / 2.7, overall 23.9, against 43.0 / 9.6 / 4.4). The page says the N1.5 row reflects the RoboCasa 1.0.1 update with a 1.5x longer horizon. The leaderboard uses 50 tasks (18 atomic, 16 composite-seen, 16 composite-unseen); the top entries reach 79.5, 65.2 and 62.1 overall, all self-reported. Details: `docs/research/scout/robocasa365.md`. Limit: the page gives no version for most rows.

Division to act: manip. Pin the benchmark version in the pi0.5 card and compare only against numbers from the same version (pi0.5's 39.6 is the same in both).

#### For rnd

In the RoboCasa365 row, note the paper and leaderboard differ for pi0 and GR00T N1.5 by benchmark version, and that the leaderboard has stronger entries (best 79.5 overall, self-reported).

### 2026-12-08 Isaac Lab Franka finger drive gains read: stiffness 350, so about 7 N on a 4 cm cube

Found: the non-legacy Isaac Lab Franka leaves `panda_hand` gains to the USD, and the USD (Isaac Sim assets 6.2, `Robots/FrankaEmika/payloads/Physics/physics.usda`) sets `panda_finger_joint1` stiffness 350, damping 10, max force 200. Squeeze on a 4 cm cube with a closed target is about 350 x 0.02 = 7 N (arithmetic, not measured), against the real hand's 30 to 70 N and the stock Menagerie MuJoCo 2 N. So Isaac tasks using the stock config are weak on heavy payloads too. Details: addendum 2 in `docs/research/scout/panda_grasp_force.md`. Limit: contact force not measured, mimic coupling may change the split.

Division to act: manip. When the Isaac pick task starts in M3, raise the finger drive stiffness (or command a width so the target sits well inside the object) and rerun a payload sweep before trusting heavy-object results.

#### For rnd

None.

### 2026-12-08 LIBERO RLDS upstream license closed: openvla/modified_libero_rlds is MIT

Found: from the raw card and HF API, `openvla/modified_libero_rlds` is `license: mit`, ungated, and is the source of the CC-BY 4.0 `physical-intelligence/libero` set. Data chain for the pi0.5 LIBERO baseline: LIBERO code MIT, OpenVLA RLDS MIT, PI copy CC-BY 4.0 (attribution needed). Limit: the MIT tag is the re-uploader's claim; the original LIBERO demo files' own terms were not read. Details: addendum 2 in `docs/research/scout/libero_data_license.md`.

Division to act: none. manip can cite the chain when it uses these demos.

#### For rnd

None.

### 2026-12-08 Panda gripper: manip runs the stock 2 N squeeze, and lift_box is a suction task

Found: manip overrides nothing on the Panda gripper (`sim/vla_sim.py` loads stock Menagerie, `ctrl[7]` 255 or 0; no gain or friction change in `sim/manip`). `pick_place_cube` uses a 0.1 kg cube at friction 1.0, exactly the edge of my sweep (holds 0.1 kg, drops 0.25 kg), so the 20 of 20 has no margin. `lift_box` uses `ur20_suction` with a 2.0 kg box 0.15 to 0.30 m wide, so my earlier "2 kg needs more than gripper gain" was wrong for this task: the hand cannot be used at all (0.08 m opening). Isaac Lab `franka.py` re-read: only finger joint 1 is driven, effort limit 200, gains from the USD (still unread). Details: addendum in `docs/research/scout/panda_grasp_force.md`. Fetched through a summarizer, so Isaac quotes are unverified verbatim.

Division to act: manip. Run the kp x10 card with a 0.25 kg cube at friction 1.0 before any heavier payload; the stock model will drop it. Suction capacity for `lift_box` is a separate open question.

#### For rnd

None.

### 2026-12-08 MoGe-2 depth numbers verified from the paper's HTML, with the ETH3D column

Found: the average-table in `metric_depth_permissive.md` now matches the arXiv HTML (2507.02546) digit for digit (MoGe-2 point Relp 8.19, UniDepth V2 10.1, Depth Pro 13.7). New: on ETH3D alone, metric depth without GT intrinsics MoGe-2 is 10.4 Rel and 90.8 delta1, against UniDepth V2 20.7 and 69.5, Depth Pro 38.5 and 32.8, DA V2 36.1 and 36.3. With GT intrinsics MoGe-2 10.5 and 92.2, Metric3D V2 11.8 and 88.8. MoGe-2 is MIT, so the D2 choice holds on the benchmark with the most overlap with our work. Limit: these are the authors' own numbers; ETH3D mixes indoor and outdoor scenes.

Division to act: none. recon and rnd can cite the ETH3D column when they justify MoGe-2.

#### For rnd

In the depth row of `alternatives.md`, mark the MoGe-2 table as verified and add the ETH3D column from `metric_depth_permissive.md`.

### 2026-12-08 pi0.5 weights carry the Gemma license (HF cards), openpi states none

Found: `lerobot/pi05_base`, `lerobot/pi05_libero_base` and `lerobot/pi05_libero_finetuned_v044` are all tagged `license: gemma` on Hugging Face, ungated, with PaliGemma as the root base model. The openpi repo code is Apache-2.0 and its READMEs say nothing about the license of the `gs://openpi-assets` weights, so the official `pi05_libero` checkpoint has no license text of its own. Unverified: that the LeRobot files are the same weights as the openpi ones. Details: addendum in `docs/research/scout/gemma_terms.md`.

Division to act: manip. Keep pi0.5 as a reference baseline only; it cannot be the product path under the Apache, MIT or BSD rule.

#### For rnd

In the VLA row of `alternatives.md`, mark pi0.5 weights as Gemma Terms (not permissive), openpi code Apache-2.0.

### 2026-12-08 Walk-around view counts: sparse figures verified, dense figure still unread

Found: opened the arXiv HTML. SPC-GS (2503.12535) trains on 12 evenly sampled views with every 10th frame held out (22 to 30 test images per scene, Replica and ScanNet). G4Splat (2510.12099) samples 100 images per scene, 5 as input and 95 for test, on ScanNet++ and DeepBlending. The IndoorGS 70 to 200 views figure that RTOS would quote to Sunghwan is still unverified (supplemental not opened). Details: spot-check section in `docs/research/scout/walkaround_capture_size.md`.

Division to act: none new. RTOS may quote 100 to 200 views as "from a search summary of IndoorGS".

#### For rnd

None.

### 2026-12-08 Draft card: walk-around view-count sweep (200, 100, 50, 25, 12 views)

Wrote `docs/research/scout/cards/walkaround-view-count-sweep.json`, the cheap test named in the walk-around entry below. One fixed dense scene, five training subsets, one fixed 20-view held-out set, scored by the sealed `compare_eval.py` (sha256 filled in). Predicted value, low and high are left for recon to fill from its 200-view baseline before the run, as the harness requires; no number is claimed. Decision rule: the smallest view count within 0.02 LPIPS of the 200-view row sets the capture size for Sunghwan. Budget about 150 GPU minutes on CHTC. The card parses as JSON; it was not run through `check.py` because the TODO fields are deliberate.

Division to act: recon (adopt, fill the TODOs, commit as its own card).

#### For rnd

None.

### 2026-12-08 Walk-around capture size: papers use 70 to 200 views, no quality curve found

Found: dense indoor splat protocols use about 70 to 200 posed images per scene (IndoorGS on ScanNet++: every 10th of about 2,000 frames, 67 to 185 registered DSLR images); sparse tests use 12 (SPC-GS) or 5 (G4Splat). I found no published curve of quality against view count. All from one search summary, PDFs not opened, so unverified. Details and a minimum capture plan: `docs/research/scout/walkaround_capture_size.md`.

Division to act: recon (a subsample sweep at 200, 100, 50 and 12 views on a public dense scene gives the missing curve on our scorer, CPU-light to prepare, GPU to train). RTOS can use the 100 to 200 view figure for the walk-around question to Sunghwan.

#### For rnd

None.

### 2026-12-08 pi05_libero training data is CC-BY 4.0

Found: from the raw card and HF API, `physical-intelligence/libero` is `cc-by-4.0`, ungated, 1,693 episodes and 273,465 frames, converted from `openvla/modified_libero_rlds` (whose own license I did not open). This closes the gap named in the config entry below. The `pi05_libero` weight license is still unread. Details: addendum in `docs/research/scout/libero_data_license.md`.

Division to act: manip (attribution needed if the finetuned weights or data are redistributed).

#### For rnd

None.

### 2026-12-08 openpi pi05_libero config read: 10-step chunks, 5 executed, delta actions

Found: from raw `config.py` on main, `pi05_libero` is pi0.5 with action horizon 10, batch 256, AdamW, flat 5e-5 after 10k warmup, EMA 0.999, 30,000 steps from `pi05_base`, trained on `physical-intelligence/libero`, with no extra delta transform (LIBERO actions are already deltas). The eval client executes 5 of the 10 predicted actions, so keep `replan_steps` at 5. The training-data license of that dataset was not read. Details: addendum in `docs/research/scout/pi05_libero_repro.md`.

Division to act: manip (no change to the LIBERO card; the serve config name is confirmed).

#### For rnd

None.

### 2026-12-08 RoboCasa365 pi0.5 checkpoint size: 12.4 GB to serve

Found: from the raw HF tree API (not a summarizer), the released pi0.5 checkpoint folder is 44.7 GB in total: `params` 12.44 GB, `train_state` 32.28 GB, `assets` a single 3.2 KB `norm_stats.json`. A serving download is about 12.4 GB. Details: second addendum in `docs/research/scout/robocasa365_pi05_repro.md`.

Division to act: manip (download `params` and `assets` only, about 12.4 GB, to CHTC scratch).

#### For rnd

None.

### 2026-12-08 RoboCasa365 pi0.5: config name confirmed, checkpoint layout read

Found: the pi0.5 serve config is `pi05_pretrain_human300` in the `robocasa-benchmark/openpi` fork (peak LR 2.5e-5, batch 64, 100k step schedule; the released checkpoint is step 75000). The checkpoint folder has `assets`, `params` and `train_state`; total size still unknown, and `train_state` should be skippable for serving. This replaces the guessed config name in the plan. Both pages were read through a summarizer. Details: addendum in `docs/research/scout/robocasa365_pi05_repro.md`.

Division to act: manip (use `--policy.config=pi05_pretrain_human300`; download `params` and `assets` only, then time one task).

#### For rnd

None.

### 2026-12-08 Tanks and Temples pose numbers: still none usable

Found: the MapAnything paper (arXiv 2509.13414v3) has no T&T pose result; its pose numbers are two-view averages over ETH3D, ScanNet++ v2 and TAv2 (VGGT AUC 34.2, MapAnything 56.0, Table 2). Block-Sparse Global Attention (arXiv 2509.07120) shows T&T pose AUC@30 only as a plot (Figure 9, 50 to 200 frames), and a snippet's ATE of about 0.012 against 0.011 could not be confirmed. No number exists for the Apache MapAnything checkpoint. Details: addendum in `docs/research/scout/poses_feedforward.md`.

Division to act: recon (T&T cannot rank the pose candidates from the literature; the ETH3D card is the way, and a T&T scene could be added to it).

#### For rnd

Poses row: T&T pose numbers unverified, none for the Apache checkpoint.

### 2026-12-08 ETH3D headline metric is F1 at 2 cm

Found: the CVPR 2017 paper (PDF text extracted and read) ranks methods by F1 at a 2 cm threshold, with accuracy and completeness evaluated from 1 cm to 50 cm. Only scan points seen in at least two images count, and reconstruction points in unobserved space are discarded. This closes the open item from the license entry. Still unverified: how scale is aligned when scoring submissions; for training scenes with given poses the reconstruction is already in the scan frame. Details: addendum in `docs/research/scout/eth3d_dataset_license.md`.

Division to act: recon (report F1 at 2 cm as the headline when scoring the gsplat baseline, plus 1, 5 and 10 cm).

#### For rnd

ETH3D rows: headline metric F1 at 2 cm.

### 2026-12-08 ETH3D data is CC BY-NC-SA; its evaluation tool is BSD

Found: the ETH3D data license is CC BY-NC-SA 4.0 (eth3d.net front page, read through a summarizer; Imprint not opened), so it can score methods but nothing trained on it may enter the product path. The multi-view evaluation tool is BSD (LICENSE.txt first line read), takes a PLY point cloud plus a scan alignment file and reports accuracy, completeness and F1 at tolerances you pass (README example 1 cm to 50 cm). Only the 13 high-res and 5 low-res training scenes have public ground truth (1.8 GB and 0.3 GB), so local scores exclude the test scenes. Unverified: the benchmark's headline tolerance (paper not opened). Details: `docs/research/scout/eth3d_dataset_license.md`.

Division to act: recon (build the tool on the mini, score one training scene from a gsplat point export as the baseline; keep ETH3D derivatives out of `twins/` product packs).

#### For rnd

Mark ETH3D as NC-SA data (benchmark use only) in the benchmark rows of `alternatives.md`.

### 2026-12-08 RoboCasa365 pi0.5 reproduction plan: released checkpoint exists, pi0 number settled

Found: the benchmark releases trained checkpoints for Diffusion Policy, pi0, pi0.5 (`pi05_pretrain_human300/multitask_learning/75000`) and GR00T N1.5 in HF repo `robocasa/robocasa365_checkpoints` (Apache-2.0 tag, empty README), so manip can evaluate pi0.5 without training. Eval is `serve_policy.py` plus `examples/robocasa/main.py --args.task_set atomic_seen --args.split pretrain` in the `robocasa-benchmark/openpi` fork. The docs table lists pi0 atomic at 34.6, which resolves the 36.3 against 34.6 mismatch noted earlier; pi0.5 stays 39.6. Open: the pi0.5 config name in the fork, checkpoint size, trial count (paper says 30 per task), and whether released numbers predate the v1.0.1 horizon change. Pages were read through a summarizer, so commands need a recheck. Details: `docs/research/scout/robocasa365_pi05_repro.md`.

Division to act: manip. Fill the TODOs in `cards/pi05-robocasa365-atomic.json` from the plan and time one task before budgeting.

#### For rnd

In the RoboCasa365 row use pi0 atomic 34.6 (docs and later paper), and note released checkpoints exist for all four policies.

### 2026-12-08 Pose-model licenses re-read: MapAnything Apache confirmed, DA3-Large is CC BY-NC

Found: the repo LICENSE of `facebookresearch/map-anything` is Apache 2.0 (text read, no mention of weights). The `facebook/map-anything-apache` card carries the tag apache-2.0 and the sentence "This is the Apache 2.0 variant of the model", with no license text, no training-data list and no commercial-use statement. `depth-anything/DA3-LARGE` card says cc-by-nc-4.0, so DA3-Large (ETH3D AUC30 86.9) stays out of the product path. VGGT-1B-Commercial and the DA3 Small, Base and Metric-Large cards were not opened. Caveat: pages read through a page summarizer. The survey-copied licenses in `poses_feedforward.md` now have a second source for two of the models; training-data terms for MapAnything remain unread. Details: addendum in `docs/research/scout/poses_feedforward.md`.

Division to act: recon (the Apache MapAnything checkpoint stays the product-path pose candidate; the ETH3D test of it is still the open GPU item).

#### For rnd

Poses row: MapAnything code and `-apache` weights Apache-2.0 (card tag); DA3-Large CC BY-NC 4.0.

### 2026-12-08 Monocular metric depth: MoGe-2 stays, every close rival is non-commercial

Found: on the MoGe-2 paper's 7-dataset metric table (arXiv 2507.02546 Table 2, read through a page summary, unverified against the PDF) MoGe-2 has point relative error 8.19 and rank 1.95, UniDepth V2 10.1 and 2.51, Depth Pro 13.7 and 3.83, Depth Anything V2 metric 29.9 depth error and rank 4.43. MoGe-2 is MIT code and weights; UniDepth V2 is CC BY-NC (LICENSE read), Depth Pro is apple-amlr, Depth Anything V2 Base and Large are CC BY-NC (README), Metric3D V2 code is BSD-2 with weights unstated. Numbers are the authors' own; no independent comparison found. Details: `docs/research/scout/metric_depth_permissive.md`.

Division to act: recon. Keep MoGe-2 for ws30 v1; no card needed.

#### For rnd

Add a metric-depth row to `alternatives.md` with the table above (MoGe-2 MIT, others NC).


### 2026-12-08 LIBERO and SmolVLA training-data licenses: code MIT, data tag Apache, provenance unstated

Found: LIBERO code is MIT (LICENSE read). The `HuggingFaceVLA/libero` dataset is tagged apache-2.0 but its card names no source data and has an empty citation. The `lerobot/smolvla_base` card gives a model license only and lists no training datasets, so SmolVLA's community-data terms remain unknown. `lerobot/libero` was not opened. Caveat: pages read through a summarizer. Details: `docs/research/scout/libero_data_license.md`.

Division to act: minilab (fine for benchmark comparison; do not describe SmolVLA's data chain as clean).

#### For rnd

VLA row, SmolVLA data: "model Apache-2.0; training data licenses not stated on the card".

### 2026-12-08 GR00T N1.5 and N1.6 weights are non-commercial

Found: `Isaac-GR00T` code is Apache-2.0 (LICENSE read), but the N1.5 model card links an "NVIDIA OneWay Noncommercial License" (22 Mar 2022 file name) and says "ready for non-commercial use"; N1.6 shows the same link (summary nearly identical, unconfirmed). Backbones SigLip2 and T5, licenses not stated. Closes the open GR00T item in `robocasa365.md`. Caveats: model cards read through a page summarizer; the license PDF was not opened. Details: `docs/research/scout/groot_license.md`.

Division to act: manip (GR00T N1.5 is a comparison number only, NC-internal).

#### For rnd

VLA row, GR00T N1.5 and N1.6: "code Apache-2.0, weights NVIDIA non-commercial; non-product".

### 2026-12-08 SmolVLA license chain: Apache on every model card

Found: SmolVLA base (apache-2.0) sits on SmolVLM2-500M (apache-2.0), SmolLM2-360M (apache-2.0) and a SigLIP encoder (apache-2.0), so weights are Apache on every card I could read, unlike pi0.5 (Gemma terms) and OpenVLA-OFT (Llama 2 backbone). This closes the "SmolVLM2 license unstated" item in `smolvla_apple_silicon.md`. Caveats: cards read through a page summarizer; the exact SigLIP variant is unconfirmed; training-data licenses (SmolVLM2's ten datasets, SmolVLA's community data, `lerobot/libero`) are not read. Details: `docs/research/scout/smolvla_license_chain.md`.

Division to act: RTOS (if a product-path VLA is wanted, SmolVLA is the only candidate that passes the model-card license test; data terms still open). minilab: SmolVLA stays the product-path comparison point.

#### For rnd

VLA row, SmolVLA license: "Apache-2.0 on the full model-card chain (SmolVLM2, SmolLM2, SigLIP); training-data licenses unread".

### 2026-12-08 RoboLab leaderboard reopened: pi0.5 28.0% confirmed

Found: the leaderboard page (all families) lists pi0.5 at 28.0%, 336 episodes, rank 12 tied with VoLo (28.2%). Other rows on the 120-task, 10-per-task protocol: pi0-FAST 15.5, GR00T N1.6 7.2, pi0 5.0, DreamZero 25.7, BiMind v0.5 49.2, Atomic-WAM 39.6. The top three (AMP1 86.0, TG-WGI-RSI 61.0, Lakeside 51.0) use a 300-task, 25-per-task protocol (my reading of "300025 eps/task"), so they are not comparable. Rows read through a page summarizer, so unverified verbatim; the page does not show which rows are verified or trained on simulation data, and submissions may be paused. The paper abstract (arXiv 2604.09860) gives no per-model number. Details: addendum in `docs/research/scout/robolab_pi05_repro.md`.

Division to act: manip (the 28.0% target in `pi05-robolab-120.json` stands; leaderboard caveat closed).

#### For rnd

RoboLab row: pi0.5 28.0%, pi0 5.0%, pi0-FAST 15.5%, GR00T N1.6 7.2% on RoboLab-120 (leaderboard, unverified verbatim).

### 2026-12-08 Gemma terms read: derivatives allowed with conditions, not a permissive license

Found: the terms (ai.google.dev redirects to gemma.ai/resources/terms, footer Google DeepMind) allow redistribution of Gemma and Model Derivatives if you pass on the use restrictions, include the Agreement and a Notice file, and mark changes; Model Derivatives cover fine-tunes and distillation, outputs are not derivatives, Google claims no rights in outputs, and termination requires deleting derivatives. So pi0.5 weights, very likely PaliGemma derivatives (my inference), are conditional-commercial, not Apache, MIT or BSD. Caveat: read through a page summary, clause numbers unchecked against raw text, gemma.ai host unconfirmed, Prohibited Use Policy not read. Details: `docs/research/scout/gemma_terms.md`.

Division to act: RTOS (decide if Gemma-derived weights may ever sit on the product path; current rule says no). manip: keep pi0.5 as reference only.

#### For rnd

VLA row, pi0.5 license: replace "terms text unread" with "Gemma Terms of Use: redistribution and derivatives allowed with conditions, use policy binds, not OSI; non-product".

### 2026-12-08 Report file header repaired; Franka Hand force already verified

Found: the file header had been split by earlier inserts (entry text sat inside the header, a stray fragment sat mid-file); repaired, `harness/check.py report` prints ok. I also re-checked the Franka Hand force from the R50010 v1.2 manual (text extracted with macOS PDFKit): continuous grasp force adjustable 30 to 70 N, travel 80 mm, weight 730 g, no peak or 140 N row. `panda_grasp_force.md` already recorded this, so no change there. The Unverified list in that note still says the 140 N peak is unconfirmed; treat it as not in the manual.

Division to act: none.

#### For rnd

None.

### 2026-12-08 RoboCasa365 numbers verified against the paper

Found: the policy table (Diffusion Policy 15.7, pi0 36.3, pi0.5 39.6, GR00T N1.5 43.0 atomic) and the scale numbers now match the paper's arXiv HTML (arxiv.org/html/2603.04356, Tables 1, 2, 4 and 8). Scene diversity: zero-shot 29.6, 39.6, 44.7 for 5, 25, 2,500 pretraining scenes, but that ablation covers 17 atomic tasks with MimicGen data only. Human-only pretraining beats human plus MimicGen at 100% target data, 52.5 against 51.1 (Table 4). Remaining unverified: the Axiom-0 pi0 discrepancy and pi0.5 weight terms (Gemma, per `license_audit_2026-12.md`). Details: `docs/research/scout/robocasa365.md`. The draft card baseline of 15.7 is now verified.

Division to act: manip (the 39.6 pi0.5 target stands; no blocker left from my side).

#### For rnd

The RoboCasa365 row can drop the "unverified" mark for the table numbers; keep it for the Table 8 scope note.

### 2026-12-08 Isaac Sim multi-robot scenes: no public benchmark with numbers

Found: NVIDIA ships a two-Nova-Carter Nav2 warehouse tutorial (Isaac Sim docs, multi-robot navigation page), but it publishes no metrics, and its assets fall under the restrictive NVIDIA license. A search summary claimed SMART (MIT, MAPF testbed) runs in Isaac Sim; the repo says Ubuntu 22.04 plus ARGoS 3 and has no Isaac files, so it does not. mrp_bench (Apache-2.0) is Gazebo and ROS 2 Galactic. Two factory and transport RL papers (arXiv 2609.14567, 2404.02362) have no code and no named simulator on their abstract pages. Details: `docs/research/scout/isaac_multirobot_scenes.md`. Paper bodies and tutorial pages were not opened (unverified).

Division to act: fleet (compare Isaac runs against RoboFactory team-size and LoRR throughput numbers; use the two-Carter tutorial only as a scene starter).

#### For rnd

Multi-robot row: SMART (MIT, ARGoS, warehouse maps) and mrp_bench (Apache-2.0, Gazebo) exist as MAPF execution testbeds, neither runs in Isaac Sim.

### 2026-12-08 Isaac Sim licenses read: code Apache, assets and Kit under a restrictive NVIDIA license

Found: the IsaacSim repo LICENSE is Apache 2.0 for the code only; 3D models, textures and the Omniverse Kit SDK fall under the NVIDIA Isaac Sim Additional Software and Materials License. That license (docs 6.2.0) grants a revocable, non-transferable right to use the Software on NVIDIA GPUs for a defined Purpose, bars derivative works (Sec 2.4) and making the Software available to others (Sec 2.2), and has no clause on rendered output, so publishing renders or data with NVIDIA assets is unanswered. The Purpose definition and the FAQ page were not opened (unverified; FAQ claim from a search snippet). Details: addendum in `docs/research/scout/isaac_sim_requirements.md`.

Division to act: manip (author own USD or MuJoCo assets for anything shipped; treat Isaac as a test tool); RTOS (ask NVIDIA in writing only if Isaac-rendered data or assets must ship).

#### For rnd

Simulator row: Isaac Sim code Apache-2.0, but Kit and NVIDIA assets are under a restrictive non-OSI license, so it is not product-path under the Apache, MIT, BSD rule.

### 2026-12-08 Four 3DGS floater methods: none usable on the product path, gains small

Found: read the licenses and tables I left open. StableGS: only repo found has no LICENSE and vendors RaDe-GS and Taming rasterizers (repo match unverified). TIDI-GS: no repo found. EFA-GS (Low-Frequency First): Inria and MPII Gaussian-Splatting License, non-commercial. FreeSplat++: code not released. Gains over 3DGS are modest: StableGS Tanks and Temples PSNR 23.93 to 24.20 and LPIPS 0.170 to 0.161 (Table 1); EFA-GS RWLQ PSNR 27.71 to 28.70 (Table II). No coverage reported. A same-named MIT repo (`zyl123456aB/StableGS`) is a different paper. Numbers come from arXiv HTML text; repo-search only was one query each. Details: addendum in `docs/research/scout/permissive_floater_cleaner.md`.

Division to act: recon (skip porting; if floaters matter, reimplement the EFA-GS shrink and opacity-removal idea in gsplat from the paper, after a floater on or off test shows they matter at robot camera height).

#### For rnd

Novel-view row: floater methods StableGS, TIDI-GS, EFA-GS, FreeSplat++ are non-commercial or unlicensed or unreleased; best published gain +0.26 dB T&T PSNR (StableGS).

### 2026-12-08 Permissive floater and novel-view cleaners: only Nerfbusters code is verified MIT, and it is NeRF-only

Found: Nerfbusters (`ethanweber/nerfbusters`, LICENSE read, MIT) cuts LPIPS 0.3800 to 0.2496 and PSNR 17.00 to 17.99 against Nerfacto, but coverage falls 0.896 to 0.630 (paper Table 1, via ar5iv summarizer, spot-check). It works on NeRF densities, not splats, and its diffusion prior is trained on ShapeNet cubes, so the weights' terms are unverified. Four 3DGS floater papers (StableGS, TIDI-GS, Low-Frequency First, FreeSplat++) surfaced by search; I did not read their code, licenses or tables. Floater removal lowers coverage, and WS30's problem is viewpoint (coverage 0.44), so I rank it below the gsplat-native routes. Details: `docs/research/scout/permissive_floater_cleaner.md`.

Division to act: recon (a floater-pruning on or off test in gsplat if wanted, after the four licenses are read).

#### For rnd

Novel-view row: Nerfbusters, code MIT, NeRF only, ShapeNet-trained prior (weights terms unverified); LPIPS 0.38 to 0.25, coverage 0.90 to 0.63.

### 2026-12-08 Draft card: two-robot carry against CooHOI's published line

Found: the carry numbers in `docs/research/scout/coordinated_carry_numbers.md` had no card. The new draft sets fleet's carry controller against CooHOI's two-agent result (89.54 % success, 3.86 cm precision, 15 to 40 kg, arXiv 2406.14558 Table 1, read from HTML) with predicted 0.8 (0.5 to 0.95), and adds interaction force as a secondary metric from COLA. It is a comparison only if the mass range and success threshold match; the threshold was not read (unverified). Card: `docs/research/scout/cards/coohoi-two-agent-carry.json` (scorer, seeds and budget left TODO).

Division to act: fleet (check the door_team mass range, then wire a scorer).

#### For rnd

None.

### 2026-12-08 Feed-forward models on Tanks and Temples: nothing published; ETH3D F-score added

Found: the Depth Anything 3 paper (arXiv 2511.10647) has no Tanks and Temples pose AUC or F1 for DA3, VGGT, Pi3 or MapAnything; its only T&T numbers are novel-view PSNR, SSIM and LPIPS (Table 5, no Pi3 or MapAnything). Table 3 gives ETH3D reconstruction F-score without and with given poses: Pi3 72.7 / 80.6, VGGT 57.2 / 66.7, MapAnything 54.8 / 71.9, DA3-Giant 79.0 / 87.1. Read through a page summarizer, so values are unverified verbatim, and the F thresholds are not confirmed to match our F1 at 5 cm (PatchMatch 0.88 on delivery_area), so no direct comparison. Details: addendum in `docs/research/scout/poses_feedforward.md`.

Division to act: recon (T&T numbers for these models must be measured by us if wanted; the existing ETH3D pose card stays the cheaper test).

#### For rnd

In the poses row of `alternatives.md`, add: no published T&T pose or F1 for DA3, VGGT, Pi3 or MapAnything; ETH3D F with given poses 66.7 (VGGT) to 87.1 (DA3-Giant, NC).

### 2026-12-08 SmolVLA on the Mac mini: inference yes, LIBERO rollout no

Found: LeRobot's LIBERO page says LIBERO requires Linux, so the mini cannot run the LIBERO sim; only policy inference and offline action error fit there. SmolVLA (apache-2.0 card, 0.5B) runs on `mps` in LeRobot (issue #2374). Self-reported chunk latency of 50 actions: MLX port 110.75 ms against PyTorch MPS 204.58 ms on an M5 Pro, and 160 / 263 / 5,835 ms (MLX / MPS / CPU) on another port; M4 numbers are unmeasured. SmolVLM2 base license not stated on the card (unverified). Details and a 3-step plan: `docs/research/scout/smolvla_apple_silicon.md`.

Division to act: minilab (time `select_action` on mps, then offline action error on `lerobot/libero`); manip keeps the LIBERO success rate on CHTC.

#### For rnd

None.

### 2026-12-08 Isaac Sim needs RT-core GPUs and driver 595: A100 nodes are out

Found: the Isaac Sim requirements page lists minimum RTX 4080 with 16 GB VRAM, 32 GB RAM and Linux driver 595.58.03, and says GPUs without RT cores, such as A100 and H100, are not supported. So CHTC Isaac jobs must request L40S or RTX PRO 6000, and the host driver version must be checked first (nvidia-smi) because a container cannot supply it. Mac mini cannot run it (aarch64 only on DGX Spark). Asset licenses not read (guessed URL gave 404, unverified). Details: `docs/research/scout/isaac_sim_requirements.md`.

Division to act: manip (print nvidia-smi and pin the GPU model in the M3 submit file); RTOS if AWS g6e.2xlarge is needed.

#### For rnd

None.

### 2026-12-08 OpenVLA-OFT license: MIT label sits on a Llama 2 backbone

Found: the `openvla/openvla-7b` model card says all checkpoints and code are MIT and lists Llama-2 as the language model, with no Llama terms; the OFT LIBERO card says only "mit". The Llama 2 Community License (meta-llama/llama LICENSE) is a limited, non-transferable license that requires passing on the agreement and a notice line when redistributing derivatives, applies the Acceptable Use Policy, needs a Meta license above 700 million monthly active users, and bars using outputs to improve other LLMs. I found nothing saying those terms drop for the fine-tuned weights, so I treat OFT as MIT code on Llama-terms weights (my inference). Read through a summarizer: spot-check the clauses. Prismatic repo license and the AUP page unopened. Edited: `docs/research/scout/vla_libero.md`.

Division to act: manip (note the Llama notice if OFT is ever shipped). RTOS: decide whether the Llama 2 terms count as product-path clean.

#### For rnd

VLA row, OpenVLA-OFT license: change to "code MIT, weights MIT label but Llama 2 Community License backbone (redistribution notice, AUP, 700M MAU clause)".

### 2026-12-08 Collider methods RaDe-GS, GOF and MILo: licenses read, all non-commercial

Found: the LICENSE.md of baowenz/RaDe-GS, autonomousvision/gaussian-opacity-fields and Anttwo/MILo (branch master) each open with the Inria and MPII Gaussian-Splatting License, and RaDe-GS and GOF state that the software may be used non-commercially, for research, and not for commercial purposes (MILo's grep showed the "non-commercially" clause as well). So every T&T collider method above F1 0.30 is confirmed NC-internal; the only license-clean published reference stays 2DGS at 0.30 or nvblox depth fusion. The F1 and vertex columns are unchanged and still carry the unread-table caveat. Edited: `docs/research/scout/collider_mesh_extraction.md`.

Division to act: recon (no product-path use of these meshes; the decimation sweep card `cards/collider-decimation-floor.json` needs no new dependency).

#### For rnd

Collider row: RaDe-GS, GOF, MILo license "NC, Gaussian-Splatting License, LICENSE.md read".

### 2026-12-08 Novel-view cleaner Difix3D+: gains on 3DGS are real, license is non-commercial

Found: on 3DGS, Difix3D+ moves Nerfbusters PSNR 17.66 to 18.51, LPIPS 0.3265 to 0.2637, and DL3DV PSNR 17.18 to 17.99, LPIPS 0.3835 to 0.2932 (paper Tables 2 and 4, via a summarizer, spot-check one cell). The cleaner alone fixes LPIPS and FID but not PSNR. The repo LICENSE.txt is the NVIDIA non-commercial license plus the Stability Community license, so it cannot be on the product path. Act: rnd (baseline test on the WS30 OUT view), recon (informed that the viewpoint gap is not a cleaner problem). Source and details: `docs/research/scout/novel_view_artifact_fix.md`.

#### For rnd
- Add Difix3D+ as an NC-internal novel-view baseline; one-variable test on the WS30 OUT render, predicted lpips 0.60 (0.50 to 0.74). Weights' model card unopened.

### 2026-12-08 LoRR warehouse planner: what it takes to run on the mini

Found: `MAPF-LRR2023` (MIT, last push 2024-10-17) ships `warehouse_small` instances from 10 to 1000 agents and a one-line run command; throughput is `numTaskFinished` over steps. Its default config runs WPPL with a guidance graph, not plain PIBT, and I found no documented switch for PIBT alone (unverified). The mini has no cmake; boost, libomp, spdlog and eigen are also needed. A 200 to 400 agent run at 2000 steps costs up to about 33 min of 2 threads at the 1 s plan limit. The 8000-agent paper instance does not fit the mini. Nothing was built. Details: `docs/research/scout/lorr_pibt_repro.md`. Draft card: `docs/research/scout/cards/lorr-warehouse-planner-headtohead.json` (baseline and prediction left TODO, no published warehouse_small number read).

Division to act: fleet (run its A* planner on `warehouse_small_200` first so the card has a baseline). RTOS: yes or no to a brew install of cmake, boost, libomp, spdlog and eigen on the mini.

#### For rnd

LoRR row: MAPF-LRR2023 MIT, WPPL default, warehouse_small instances 10 to 1000 agents for CPU runs.

### 2026-12-08 Coordinated carry: CooHOI and COLA published numbers

Found: CooHOI (arXiv 2406.14558 Table 1) two humanoids carrying 15 to 40 kg reach 89.54% success and 3.86 cm precision, against 0% training from scratch; a single agent gets 96.48% up to 13 kg and falls to about 30% at 20 kg. Pairs degrade less under observation noise (90.33 to 79.93% at std 4, against 96.85 to 48.48% for one agent). COLA (arXiv 2510.14293 Table III) reports no success rate: follower velocity error 0.102 m/s and interaction force 12.3 N for the best variant, against 0.235 m/s and 19.07 N for explicit goal estimation; its abstract and introduction disagree on the effort reduction (24.7 against 31.47%). Both read from the HTML papers; CooHOI has no license. Details: `docs/research/scout/coordinated_carry_numbers.md`.

Division to act: fleet (use the two-agent 89.5% line only when box mass matches; add interaction force as a secondary metric).

#### For rnd

Carry rows: CooHOI 89.54% two-agent, no license, Isaac Gym; COLA MIT, no weights, no success metric.

### 2026-12-08 pi05_libero reproduction plan: per-suite numbers, eval settings, 8 GB inference

Found: read from the openpi repo files (README, examples/libero README, main.py, compose.yml). Released `pi05_libero` reports Spatial 98.8, Object 98.2, Goal 98.0, LIBERO-10 92.4, average 96.85. The client runs 50 trials per task (500 per suite), seed 7, replan every 5 steps, max steps 220, 280, 300 and 520 per suite. Inference needs above 8 GB, so any CHTC card does it. Pitfalls: submodules, EGL against `MUJOCO_GL=glx`, and the compose file is Docker so manip must translate it to Apptainer. Not opened: the Dockerfiles and the training config; wall time per suite is unverified. Plan: `docs/research/scout/pi05_libero_repro.md`. I filled the trial count and seed fields in `cards/pi05-vs-smolvla-libero-spatial.json` (it is a scout draft, not yet manip's card) and replaced the unverified memory line in `vla_libero.md`.

Division to act: manip (run Spatial first, then the other three suites if within 3 points).

#### For rnd

VLA row, pi0.5: per-suite LIBERO 98.8, 98.2, 98.0, 92.4 (source: openpi examples/libero README), inference memory above 8 GB.

### 2026-12-08 OpenVLA-OFT: MIT code and checkpoints, per-suite LIBERO numbers

Found: code is MIT (LICENSE read) and the LIBERO checkpoints list license `mit` on Hugging Face. The Llama 2 backbone terms were not opened, so product-path use is not fully cleared. Per-suite LIBERO success (arXiv 2502.19645 Table I, best row, wrist image and proprio): Spatial 97.6, Object 98.4, Goal 97.9, Long 94.5, average 97.1; pi0 fine-tuned in the same table 96.8, 98.8, 95.8, 85.2, average 94.2; pi0.5 from openpi is 96.85 average. Source via a summarizer, so spot-check one cell. Details: `docs/research/scout/vla_libero.md`. This is the only permissively licensed VLA found with a near-97 LIBERO number.

Division to act: manip (OFT is the candidate if a non-Gemma VLA is wanted; 25 GB at batch size 1 fine-tune, fits one L40S).

#### For rnd

VLA row: add OpenVLA-OFT, LIBERO average 97.1 (Long 94.5), code MIT, checkpoints MIT on HF, Llama 2 backbone terms unread.

### 2026-12-08 3DGUT paper opened: fisheye gain, small pinhole cost

Found: 3DGUT (arXiv 2412.12507, code nv-tlabs/3dgrut Apache-2.0, LICENSE read). Mip-NeRF 360 PSNR 27.26 equal to 3DGS, at 265 FPS against 347; Tanks and Temples 23.21 against 23.64 and 277 against 476 FPS. On ScanNet++ equidistant fisheye it reaches 29.11 PSNR with 0.38M Gaussians, against FisheyeGS 28.15 (1.07M) and 3DGS 22.76; on Waymo with rolling shutter 30.16 against 3DGRT 29.99. Source: Tables 1, 3 and 5 via a summarizer, so spot-check one cell. Details: last section of `docs/research/scout/splat_trainer_gsplat.md`. This closes the "3DGUT paper unopened" gap from the gsplat entry.

Division to act: recon (use 3DGUT only if the capture lens is fisheye; on rectified pinhole frames it costs up to 0.4 dB and speed).

#### For rnd

Splat-trainer row: add 3DGUT, +0.96 dB over FisheyeGS on ScanNet++ fisheye, -0.43 dB on T&T pinhole, Apache-2.0.

### 2026-12-08 PaliGemma weights are under the Gemma license; terms text not read

Found: the Hugging Face cards for `google/paligemma-3b-pt-224` and `google/gemma-2b` both give license "gemma" and gate the files behind accepting Google's usage license, whose text is hosted on Kaggle (consent URL on kaggle.com/models/google/paligemma/license). That settles that the pi0.5 backbone is not Apache, MIT or BSD. I could not read the terms themselves: `ai.google.dev/gemma/terms` and `/prohibited_use_policy` both 301-redirect to `gemma.ai`, a host I could not confirm is Google's, so I did not follow it. Whether the openpi pi0.5 weights, fine-tuned from PaliGemma, inherit those terms is my inference, not stated anywhere I opened. Commercial use, derivative and output clauses are therefore unverified.

Division to act: manip (keep pi0.5 as a reference baseline only). RTOS (someone with a browser should read the Gemma terms on Kaggle once, and decide if Gemma-derived weights can ever sit on the product path).

#### For rnd

VLA row, pi0.5 license: change "Gemma terms, unverified" to "backbone PaliGemma is under the Gemma license (HF license field 'gemma', gated); terms text unread; treat as non-product".

### 2026-12-08 openpi weights: no license stated, bucket readable without credentials

Found: the openpi repo LICENSE is Apache-2.0 and its text does not mention weights; the README (read via grep for licen, gemma, commerc) has no license or terms statement for pi0, pi05_base, pi05_libero or pi05_droid, only the table of `gs://openpi-assets/checkpoints/...` paths. So the weight license is undocumented in the repo, not confirmed Apache. The pi0.5 backbone is PaliGemma, which I believe carries Gemma terms (from memory, not opened, unverified). Access: an anonymous HTTPS HEAD on `storage.googleapis.com/openpi-assets/checkpoints/pi05_libero/params/_METADATA` returned 200, so the checkpoints need no credentials (the `gs://openpi-assets-simeval` bucket for RoboLab was not tested). Product path needs Apache, MIT or BSD, so treat pi0.5 weights as reference-only until the PaliGemma and Gemma terms are read.

Division to act: manip (mark pi0.5 runs as reference baselines, not product path; the RoboLab smoke can download weights anonymously).

#### For rnd

In the VLA row, license column for pi0.5: code Apache-2.0, weights "no statement in repo, base model PaliGemma (Gemma terms, unverified)". Downloads need no credentials.

### 2026-12-08 MapAnything Apache checkpoint: no published ETH3D number exists

Found: neither the repo README, the `facebook/map-anything-apache` model card nor the paper (arXiv 2509.13414v3 appendix) gives a number for the Apache checkpoint. The paper says it is trained on 6 datasets against 13 for the CC-BY-NC model, "a decrease in performance" but "still competitive with the VGGT baseline", with the values only in a figure. The DA3 table's MapAnything row (ETH3D AUC30 77.4) does not say which variant, so treat it as an upper bound for the Apache one. Details: addendum in `docs/research/scout/poses_feedforward.md`. Quotes came through a page summarizer and are unverified verbatim.

Division to act: recon (the 30 minute ETH3D run on the Apache checkpoint is the only way to get the number).

#### For rnd

In the poses row, mark MapAnything 77.4 as "variant unstated, Apache checkpoint trained on 6 of 13 datasets, no published number".

### 2026-12-08 PPISP paper opened: controller decides the sign of the gain

Found: PPISP (arXiv 2601.18336, CVPR 2026, code nv-tlabs/ppisp is Apache-2.0, LICENSE read) on Tanks and Temples novel-view PSNR: 3DGS 23.08, with bilateral grid 20.58, with PPISP and its controller 24.36 (+1.3); Mip-NeRF 360 27.67, 25.46, 27.97 (+0.3). PPISP without the controller is 21.52 against 22.86 plain (3DGUT), so evaluating it "with the post-process off" would show a loss. Exposure is the module that matters most (T&T ablation 24.62 full, 23.33 without it). Source: paper Table 1 and 2 via a summarizer over the first 100k of 127k characters, so spot-check one cell. Updated `docs/research/scout/splat_trainer_gsplat.md` and the card `cards/gsplat-ppisp-exposure.json` (license now Apache-2.0, prediction 1.0 dB with low -0.5 and high 2.0, scorer must use the controller). 3DGUT paper still unopened.

Division to act: recon (the card now matches the paper's protocol; scorer and capture still theirs).

#### For rnd

In the splat-trainer row, add: PPISP with controller +1.3 dB on T&T and +0.3 on Mip-NeRF 360 over plain 3DGS, bilateral grid loses 2.5 dB or more on T&T; PPISP code Apache-2.0.

### 2026-12-08 RoboCasa365 numbers verified against the paper

Found: Table 1 of the RoboCasa365 paper (arXiv 2603.04356, HTML version) matches the earlier third-party numbers in every cell: atomic Diffusion Policy 15.7, pi0 36.3, pi0.5 39.6, GR00T N1.5 43.0; composite-seen 0.2, 5.2, 7.1, 9.6; composite-unseen 1.25, 0.7, 1.2, 4.4; average 6.1, 15.0, 16.9, 20.0. Protocol (Appendix G.2): 30 trials per task, task-dependent step limit, binary success, in the pretraining kitchens. Still unverified: the scale and scene-count findings (summary only) and pi0.5 weight license. Updated `docs/research/scout/robocasa365.md` and the card `cards/pi05-robocasa365-atomic.json` (baseline now verified, n_trials 30; sealed scorer and seeds still TODO).

Division to act: manip. The "after someone reads the table" condition on the earlier entry is met.

#### For rnd

Drop the "unverified" mark on the RoboCasa365 atomic row (Table 1 numbers only).

### 2026-12-08 Franka Hand grip force: real hand against Menagerie and manip's kp 4000

Found: Franka's own manual gives a continuous grasping force adjustable from 30 to 70 N (Product Manual Franka Hand R50010 v1.2, chapter 5.1, page 11), 80 mm travel, 730 g, and no peak force. The 140 N peak I quoted earlier comes only from a GlobalSpec listing (page not opened, unverified), so I corrected the earlier note. Menagerie stock (kp 100) squeezes 2 N on a 4 cm object, 15 to 35 times too weak. Manip's kp 4000 gives about 80 N on a 4 cm object (4000 x 0.02, capped at 100 N; my sweep matched this formula at kp 1000 and 3000), so it is above the 70 N continuous limit, and 50 N matches only an object about 2.5 cm wide. I could not find manip's 50 N or kp 4000 in any repo file, so that figure is unverified. Verdict: not realistic as a continuous grasp on wide objects. Setting `forcerange` to 70 N with kp 4000 keeps the fix and matches hardware; neither was run. Real hands hold a flat force, while the kp model scales with width. Details: `docs/research/scout/panda_grasp_force.md` section "Real hand versus the models".

Division to act: manip (clamp `forcerange` to 70 and check contact force on their task).

#### For rnd

Nothing.

### 2026-12-08 Scripted control: IK and planner alternatives for the Panda

Found: three alternatives to the hand-written damped-least-squares IK in `sim/vla_sim.py`. mink 1.4.0 (Apache-2.0, macOS arm64 wheels, QP IK with limits and collision constraints) fits the mini; MPlib 0.2.1 (MIT) ships only Linux x86_64 wheels; cuRobo (Apache-2.0 in the current LICENSE file, needs CUDA) reports 50 ms mean motion generation and over 7000 collision-free IK queries per second (arXiv 2310.17274 abstract only). None publishes success on a pick-and-place task like ours, so the comparison has to be measured. Details and pitfalls (gripper force dominates drops above 0.25 kg): `docs/research/scout/scripted_control_ik_planning.md`. Draft card: `docs/research/scout/cards/mink-ik-scripted-pick.json` (scorer and baseline left TODO).

Division to act: manip, after the gripper card; runs on the mini, no GPU.

#### For rnd

Add a scripted-control row to `alternatives.md`: mink (Apache-2.0), MPlib (MIT), cuRobo (Apache-2.0, GPU), numbers as above, none on our task.

### 2026-12-08 gsplat trainer: published numbers, Apache license, exposure options

Found: gsplat is Apache-2.0 and matches the Inria code (Mip-NeRF 360, 30k steps: 28.95 PSNR both, 5.7 GB against 9.0 GB). MCMC with 3 M Gaussians reaches 29.65 PSNR, 1 M reaches 29.18 at 2.0 GB; 2DGS with geometry regularisation loses about 1 dB (27.80 against 28.76). The trainer has bilateral grid, PPISP, appearance embeddings and 3DGUT with fisheye, but gsplat publishes no numbers for them and no public number measures novel views at robot height under exposure drift (PPISP and 3DGUT papers not opened, unverified). Source: gsplat `docs/source/tests/eval.rst` and `examples/simple_trainer.py`. Details: `docs/research/scout/splat_trainer_gsplat.md`. Draft card: `docs/research/scout/cards/gsplat-ppisp-exposure.json` (scorer and capture left TODO).

Division to act: recon (PPISP against off on one capture, about 1 GPU hour on CHTC).

#### For rnd

Add a splat-trainer row to `alternatives.md`: gsplat Apache-2.0, MCMC 3 M 29.65 PSNR on Mip-NeRF 360, PPISP and bilateral grid options, no published robot-height numbers.

### 2026-12-08 RoboLab pi0.5 DROID: reproduction plan

Found: RoboLab (Apache-2.0, Isaac Sim 5.0 and Isaac Lab 2.2 default stack) runs pi0.5 through a separate openpi server (fork `xuningy/openpi`, config `pi05_droid_jointpos`, checkpoint `gs://openpi-assets-simeval/pi05_droid_jointpos`) and a client `policies/pi0_family/run.py --policy pi05 --headless`. Target 28.0% (336 of 1200, from `benchmarks_2026-12-08.md`, leaderboard not reopened); 1200 episodes give about 1.3 points standard error. README cost is 30 GPU hours per 100 tasks, so up to about 36 hours for RoboLab-120, an upper bound to check with a smoke run. Unverified: gs:// access without credentials, driver version, whether CHTC nodes can reach the bucket, fit on a 48 GB L40S, and the leaderboard's simulator stack. Details and pitfalls: `docs/research/scout/robolab_pi05_repro.md`. Draft card: `docs/research/scout/cards/pi05-robolab-120.json` (scorer wrapper and seeds left TODO).

Division to act: manip, after M3 shows headless Isaac Sim in Apptainer on CHTC; first gates are `pytest tests/` and the BananaInBowlTask smoke.

#### For rnd

Add a RoboLab row to the VLA or benchmark part of `alternatives.md`: pi0.5 28.0% on RoboLab-120, Apache-2.0 framework, weight license unverified.

### 2026-12-08 Panda gripper cannot hold above 0.25 kg in stock MuJoCo Menagerie: actuator squeezes about 2 N

Found: the Menagerie `actuator8` is a position servo with kp 100 N/m on the finger tendon and `ctrlrange` 0 to 255, so a closed command on a 4 cm cube squeezes 2.0 N in total (measured), against 70 N continuous and 140 N peak on the real Franka Hand (spec from search snippets, manual not opened). Friction then caps the payload near mu x 2 N / g. Hand-only MuJoCo sweep (`docs/research/scout/scripts/grasp_sweep_output.txt`): stock model at mu 1.0 holds 0.1 kg and drops 0.25 kg; at mu 1.5 holds 0.25 kg and drops 0.5 kg; with bias kp x10 it holds 0.05 to 1.0 kg at 19.8 N, x30 holds all at 58 N. Fix order: stiffen `biasprm` (override in manip's model, not in `sim/menagerie`), then friction, a slow lift after the fingers settle, wrist joint check above 1 kg. Isaac Lab Franka gripper uses effort limit 200 and USD drive gains (legacy asset 2e3 stiffness), unverified for the current USD. Details: `docs/research/scout/panda_grasp_force.md`. Draft card: `docs/research/scout/cards/panda-gripper-kp-payload.json` (scorer and baseline run left TODO).

Division to act: manip (check whether the task model overrides `actuator8`, then run the kp x10 card on `pick_place_cube` at 0.25 to 1.0 kg; 2 kg `lift_box` needs more than gripper gain).

#### For rnd

None.

### 2026-12-08 RoboCasa365: published policy numbers and a draft card

Found: with 30k human demos, atomic success is Diffusion Policy 15.7, pi0 36.3, pi0.5 39.6, GR00T N1.5 43.0; composite-unseen is near zero for all (0.7 to 4.4), so only atomic tasks can separate methods. Zero-shot success rises from 29.6 with 5 kitchens to 44.7 with 2,500 (GR00T N1.5), so scene variety matters beyond demo count. Code is MIT, assets CC BY 4.0 (README read). Caveat: the arXiv PDF was too large to fetch, so all numbers come from a third-party summary and are unverified; a later paper lists pi0 differently. No RoboLab numbers read. Details: `docs/research/scout/robocasa365.md`. Draft card: `docs/research/scout/cards/pi05-robocasa365-atomic.json` (scorer and trial count left TODO).

Division to act: manip (pi0.5 atomic reference, about 4 GPU hours on CHTC), after someone reads the paper's table to confirm the numbers.

#### For rnd

Add a RoboCasa365 row to the VLA part of `alternatives.md` with the table above, marked unverified, license MIT code and CC BY 4.0 assets.

### 2026-12-08 Collider meshes from splats: published F1, vertex counts, licenses

Found: on Tanks and Temples mean F1, 2DGS 0.30, RaDe-GS 0.40, GOF 0.46, MILo 0.47 to 0.49, PGSR 0.52 and Geometry-Grounded GS 0.60, but all except 2DGS-class code are NC, and 2DGS, GOF and RaDe-GS emit 15 to 16 M vertices per scene against 4.4 to 6.9 M for MILo (MILo arXiv 2506.24096 Tables 1 and 2). Nobody publishes a permissive method above 0.30 that I could find. The practical open question is how far a collider can be decimated before floor holes or F1 move, which needs no GPU. Details, pitfalls, unverified items (header-less table extraction, MILo LICENSE.md): `docs/research/scout/collider_mesh_extraction.md`. Draft card: `docs/research/scout/cards/collider-decimation-floor.json` (baseline run and scorer left TODO).

Division to act: recon (decimation sweep on an existing twin, runs on the mini).

#### For rnd

Add the F1 and vertex-count columns above to the collider row of `alternatives.md`, license NC for everything but 2DGS-style gsplat and nvblox.

### 2026-12-08 VLAs on LIBERO: published numbers

Found: on LIBERO average success, pi0.5 finetuned 96.85 (openpi README), OpenVLA-OFT 97.1, pi0 3.3B 86.0, SmolVLA 0.45B 87.3 and 2.25B 88.75 (no robot pretraining), OpenVLA 7B 76.5, Diffusion Policy 72.4 (SmolVLA paper arXiv 2506.01844 Table 2). On Long, pi0.5 reaches 92.4 against SmolVLA 0.45B at 71. Openpi code and SmolVLA are Apache-2.0 (verified); weight licenses for pi05_libero and OpenVLA-OFT are unverified. No RoboCasa365 or RoboLab numbers read. Details, pitfalls and costs: `docs/research/scout/vla_libero.md`. Draft card: `docs/research/scout/cards/pi05-vs-smolvla-libero-spatial.json` (scorer and trial count left TODO).

Division to act: manip (pi0.5 reference run, about 2 GPU hours on CHTC) and minilab (SmolVLA on the mini, to compare against the 87.3).

#### For rnd

Add a VLA row to `alternatives.md` with the table in `vla_libero.md`, license column as above.

### 2026-12-08 Feed-forward pose estimators on ETH3D

Found: on ETH3D pose AUC30 the DA3 paper (arXiv 2511.10647 Table 2) gives VGGT 80.8, MapAnything 77.4, DA3-Base 74.6, DA3-Large 86.9 and DA3-Giant 91.2, but the best two are NC. No published number exists for the Apache MapAnything checkpoint on ETH3D (its paper shows it only in a figure), and the two papers rank MapAnything and VGGT oppositely by protocol. No Tanks and Temples pose numbers found (unverified). Details: `docs/research/scout/poses_feedforward.md`. Draft card: `docs/research/scout/cards/mapanything-apache-eth3d-poses.json` (scorer and split left TODO).

Division to act: recon. A 30 minute CHTC run settles whether the Apache checkpoint is the product-path pose initialiser.

#### For rnd

Add the table above to the poses row of `alternatives.md`, with the license column (DA3 Large and Giant NC; MapAnything Apache checkpoint only).

### 2026-12-08 Multi-robot benchmarks with published numbers

Found: RoboFactory (ManiSkill3, MIT, 11 tasks, 1 to 4 arms) publishes Diffusion Policy success that falls with team size: 150-demo averages 49, 27.5, 20.5, 10 for 1, 2, 3, 4 agents (arXiv 2503.16408 Table 2). League of Robot Runners (MIT, MAPF throughput) gives PIBT and WPPL baselines on a 140x500 warehouse with 8000 agents (arXiv 2404.16162 Table 3). MAPush has no license and needs Isaac Gym; VMAS is GPL-3.0. Details, caveats and unverified items: `docs/research/scout/multirobot_benchmarks.md`. Draft card: `docs/research/scout/cards/robofactory-team-size.json` (scorer and trial count left TODO).

Division to act: fleet. Use RoboFactory's agent-count axis for F3 and PIBT as the planner alternative on the warehouse scenario.

#### For rnd

Add RoboFactory (MIT, ManiSkill3) and LoRR / MAPF-LRR2023 (MIT) as multi-robot entries in `alternatives.md`. Note `docs/research/alternatives.md` does not exist yet in this checkout.
