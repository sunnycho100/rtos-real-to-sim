# manip division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/manip.md`).

## 20261210-21-isaac-smartfactory-neon-planner

Reason: Sunghwan asked, through the lead, for a real arm in Isaac Sim doing the Smart Factory pick and place from minilab's log replay, with Gemini Neon as the high-level planner.

Tried: the two logged steps of case WF_111_0 (unload from the high-bay warehouse, then the vacuum gripper's transport to the oven) on a Franka in Isaac Sim. The warehouse slot, belt end and oven tray are boxes in the log's layout, scaled 2.247x so each sits 0.5 m from the base. Gemini Neon read the two log steps and the object poses on the laptop and wrote a skill plan (move_to, grasp, place); a fixed scripted template filled from the same poses was the baseline. One scripted executor ran both on CHTC, 20 seeds per arm with box and workpiece pose noise.

Predicted: the two arms tie (scripted 0.9, Neon 0.85), Neon plan validity 0.95, commanded cycle time 0.39 and 0.5 of the logged step durations.

Observed: tie, as predicted. Both arms succeeded on every seed (Wilson 0.8389 to 1.0), with no seed where only one succeeded. Every Neon plan parsed and passed the plan check, about 101.5 s per plan. Commanded cycle time per step: scripted 0.401 and 0.4987 of the log, Neon 0.3822 and 0.4532, because Neon chose lower hover heights; the scale and chosen speeds make these indicative only. The blind judge agreed on all 40 sheets. At this difficulty the task does not separate the planners: a tie at 20 per arm rules out only large gaps.

Evidence: `experiments/manip/20261210-21-isaac-smartfactory-neon-planner/` (metrics from `sim/manip/factory_merge.py`, judge.json, the Neon plans, example sheets), all videos and sheets under `$RTOS_ARTIFACTS/evidence/20261210-21-isaac-smartfactory-neon-planner-<arm>/`; the RTX video of a success is the Neon arm's seed 0.

Decision: keep. The Neon planner and this executor become the factory demo's planner and skill layer; ranking planners needs harder cases (the log's failures, tighter boxes, more noise). Recon's log-task splat scene had not landed, so the arm's fit in it is not checked.

Needs from others: none.

## 20261209-20-predictivity-collider-axis

Tried: the same 8 policy-task pairs (stock and yaw grasp, on table near, table far, measured floor and floor holes) in four Isaac twins that differ only in the collider file: R and its noise ceiling R2 (card 11 collider), C1 (v0 collider, floor sunk under the holes region) and C2 (v0.3 collider). 40 trials per pair, 1280 in all, on the AWS L40S. Ranked each twin's pairs against R2 with Spearman and MMRV (sim-to-sim).

Predicted: C1 changes the ranking (rho 0.43, MMRV 0.18) and C2 stays within the ceiling (rho 0.86, MMRV 0.05): "collider bar supported".

Observed: collider bar supported. Ceiling R rho 0.905, MMRV 0.016. C1 rho 0.619, MMRV 0.119, so it changes the ranking, and the flag survives with its table pairs set to R's. C2 matches the ceiling exactly (paired against R: rho 1.0, MMRV 0.0). Every C1, C2 and ceiling statistic falls inside its predicted range. On C1's floor holes the arm still grasps (stock 0.75, yaw 0.975) and carries the cube, then the cube sinks into the floor after the open, so both pairs score 0.0 success; on the measured floor C1 behaves like R. R's yaw grasp on the far table came in at 1.0, above its predicted range; the other R pairs landed in range. The blind judge agreed on 1188 of 1280 sheets, with misses spread across all four twins.

Evidence: `experiments/manip/20261209-20-predictivity-collider-axis/` (metrics from `sim/manip/predictivity_stats.py` and `sim/manip/predictivity_merge.py`, judge.json, example sheets for seed 3 on R, C1 and C2), all videos and sheets under `$RTOS_ARTIFACTS/evidence/20261209-20-predictivity-collider-axis-<twin>-<policy>-<variant>/`.

Decision: keep. The collider floor-holes bar matters for state-policy rankings at this accuracy (sim-to-sim), and R and C2 are interchangeable for state policies in later twin cards.

Needs from others: none; the C3 (2DGS mesh) follow-up waits on rnd's file.

## 20261208-16-libero-spatial-vla-ranking

Tried: three VLAs on the same 100 LIBERO-Spatial episodes (10 tasks by init states 0 to 9), each through its authors' own loop on a CHTC L40S: pi0.5 (openpi pi05_libero), SmolVLA (lerobot/smolvla_libero through lerobot-eval 0.7.0) and X-VLA (2toINF/X-VLA-Libero through its repo's libero_client). Ranked on success within a common 220-step cap, with Wilson 95% intervals.

Predicted: pi0.5 and X-VLA tied at the top (0.97 and 0.94 within the cap), both beating SmolVLA (0.88); every loop within 10 points of its published number.

Observed: pi0.5 100 of 100 (Wilson 0.963 to 1.0), X-VLA 96 of 100 (0.9016 to 0.9843), SmolVLA 83 of 100 in its own horizon and 0.82 within the cap (0.7333 to 0.883). pi0.5 and X-VLA are tied and both beat SmolVLA, as predicted. All three loops are within 10 points of their published numbers (pi0.5 0.988, SmolVLA 0.9, X-VLA 0.981 four-suite average). X-VLA's 4 failures all ran to its 800-step horizon and none of its successes came after step 220. SmolVLA loses most on the bowl-on-the-ramekin task (0.1): it pushes the bowl off and closes on the ramekin. Per forward pass: pi0.5 75.4 ms mean, X-VLA 135.0 ms mean, SmolVLA 152.0 ms median, above its predicted range. Peak GPU memory 9302, 4806 and 2076 MiB. The blind judge agreed on 90, 96 and 97 of 100; pi0.5 sits exactly at the bar, its misses being successes the judge called unclear.

Evidence: `experiments/manip/20261208-16-libero-spatial-vla-ranking/` (metrics with intervals from `sim/manip/libero_merge.py`, judge.json, example sheets), all videos and sheets under `$RTOS_ARTIFACTS/evidence/20261208-16-libero-spatial-vla-ranking-<policy>/`.

Decision: keep. X-VLA (Apache-2.0 code and weights) is the default permissive VLA for M6 and the twin; pi0.5 stays the reference only.

Needs from others: none.

## 20261208-17-isaac-open-on-arrival-cube-motion

Tried: card 10's yaw grasp in Isaac Sim on seeds 0 to 19 with one change: the stock carry phase ends when the hand is within 3 mm of its target (`--open-on-arrival-mm 3`, at most 3 s extra) instead of after a fixed 80 updates. Each seed logged the cube's offset in the fingers at the open, its move after the open and its move while the hand rises.

Predicted: mean placement error 0.0095 m (0.006 to 0.013) against card 10's 0.0142, success 1.0, mean aim error 0.003 m, the cube moving at most 0.025 m while the hand rises.

Observed: 19 of 20 succeeded, mean placement error 0.0137 m. Aim error fell to 0.003 m as predicted, and the two seeds card 10 dropped from height recovered (seed 0 from 0.0552 to 0.0115 m, seed 16 from 0.0373 to 0.0034 m), but the paired change on the same seeds is -0.0005 m with a per-seed sd of 0.0198 m. Final error now follows the cube's move after the open (Pearson 0.99 with slide) and during the retract (0.909), not aim (0.045). On seed 11 the rising fingers carried the cube 0.0604 m off the disc, the one failure. Seeds 1 and 8 hit the 3 s arrival cap. The blind judge agreed on 17 of 20, under the 90% bar: seeds 1 and 13 end with the cube on the disc's edge, and on seed 4 the lifted cube leaves the exterior camera's frame.

Evidence: contact sheets in `experiments/manip/20261208-17-isaac-open-on-arrival-cube-motion/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-17-isaac-open-on-arrival-cube-motion/`, per-seed release records in `trials.jsonl`, paired analysis by `sim/manip/release_stats.py` in metrics.json.

Decision: drop open-on-arrival (error above the 0.011 m bar, 2 capped seeds). The cube's move while the hand rises is above 0.005 m, so scout's open-before-retract card runs next on card 10's controller.

Needs from others: lead, a call on the judge: 17 of 20 fails `check.py run`; the decision rests on the metric.

## 20261208-14-isaac-yawgrasp-120hz

Tried: minilab's timestep lead (`20261208-43-t1-timestep-error` and `20261208-44-timestep-per-seed-isaac`: MuJoCo's mean placement error reaches Isaac's at a coarse step). Card 10's yaw grasp in Isaac Sim on seeds 0 to 19 with one change, a PhysX step of 0.008333 s instead of the scene's 0.01667 s, checked by counting PhysX step events (2.0 per update). Each seed also logged the fingertip at the controller's open command and the cube from there to rest.

Predicted: mean placement error 0.013 m (0.008 to 0.017) against card 10's 0.0142, success 0.95; most of the error from where the hand is when the fingers open (aim error 0.01 m), little from the cube moving after release.

Observed: 20 of 20 succeeded, mean placement error 0.011 m. On the same seeds the paired change is -0.0032 m with a per-seed sd of 0.0096 m, so the finer step moves the mean by less than seed noise, and the seeds still rank alike (Spearman 0.564). The mechanism was wrong: the cube moves more after the open command (mean slide 0.009 m) than the hand misses the disc (mean aim error 0.0057 m), and the final error follows slide (Pearson 0.81) more than aim (0.582). Aim error follows release height (Pearson 0.892): the stock controller opens on a timer, and on seeds 0 and 16, the worst seeds in both runs, the fingertip was still 0.0709 and 0.0448 m above the resting cube, so the cube fell and bounced. The blind judge agreed on 20 of 20.

Evidence: contact sheets in `experiments/manip/20261208-14-isaac-yawgrasp-120hz/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-14-isaac-yawgrasp-120hz/`, per-seed release records in `trials.jsonl`, analysis by `sim/manip/release_stats.py` in metrics.json.

Decision: drop the finer step. Isaac manip cards stay at 0.01667 s; the step is not what separates Isaac's placement from MuJoCo's. The error sits in the release, so the next levers are the stock controller's timed open (open on arrival) and the contact settings under a dropped cube.

Needs from others: none.

## 20261208-13-isaac-pi05-beside

Tried: architecture risk 3. pi0.5 (the LIBERO fine-tune reproduced in card 02) served actions over a localhost websocket to the Isaac Sim T1 Franka scene with both RTX cameras, policy server and Isaac Sim on one CHTC L40S, seeds 0 to 4. The policy's delta end-effector actions drive the arm every third update.

Predicted: success rate 0.0 (high 0.2), since LIBERO's cameras, action scale and prompts differ from this scene; peak GPU memory of both processes 12500 MiB (10000 to 18000); 110 ms per policy call (80 to 200); 25 updates per second (10 to 45).

Observed: all 5 seeds ran end to end, 0 of 5 succeeded. Peak GPU memory 12459 MiB for both processes together (policy 8650, Isaac 3157), so pi0.5 beside Isaac Sim fits a 24 GB L4 with room to spare and an L40S is not required. Per policy call after the first, 76.3 ms mean and 77.2 ms p95; the first call (JIT compile) took 9531.8 ms. Isaac ran 36.0 updates per second with the policy in the loop, against 44.69 alone in card 10. Against scout's floors (`pi0.5 above 8 GB`, `Isaac Sim 16 GB minimum`), the policy matches and Isaac's own use in this scene is far below its stated minimum. The blind judge agreed on 5 of 5. Latency came in under the predicted range; the rest held.

Evidence: contact sheets in `experiments/manip/20261208-13-isaac-pi05-beside/evidence/` (the arm moves near the cube but never grasps it), videos under `$RTOS_ARTIFACTS/evidence/20261208-13-isaac-pi05-beside/`.

Decision: keep. For docs/architecture-v2.md risk 3: one 24 GB L4 runs pi0.5 beside Isaac Sim with two RTX cameras (12459 MiB measured). M6 runs the twin VLA eval this way, one GPU per job.

Needs from others: none.

## 20261208-10-isaac-t1-yawgrasp-r2

Tried: the rerun of card 07 (yaw-matched grasp in Isaac Sim, seeds 0 to 19) with only the evidence changed: tile 12 of each sheet looks straight down on the disc from 0.2 m with the robot hidden.

Predicted: success rate 0.95 (low 0.85); the judge agreeing on at least 18 of 20.

Observed: 19 of 20, the same as card 07 seed for seed, at 44.69 updates per second and 3800 MiB peak on an L40S. The blind judge agreed on 18 of 20, including the one predicate miss. The two disagreements are cubes near the rim that the predicate passes and the judge saw as outside; from 0.2 m up, the cube's top face sits closer to the camera than the disc and looks farther from the centre than it is. The prediction held.

Evidence: contact sheets in `experiments/manip/20261208-10-isaac-t1-yawgrasp-r2/evidence/` (tile 12 on every sheet is the top-down end view), videos under `$RTOS_ARTIFACTS/evidence/20261208-10-isaac-t1-yawgrasp-r2/`.

Decision: keep. The yaw-matched grasp is the Isaac T1 controller for M4. Against the stock controller on the same seeds: 19 of 20 against 15 of 20.

Needs from others: none.

## 20261208-12-ur20-lift-fast-r2

Tried: the rerun of card 09 (T2, every travel move at 0.4 of its nominal duration, seeds 0 to 19) with the renderer closed after each trial. MuJoCo, same UR20 kinematic stand-in; no Isaac run.

Predicted: an exact repeat, success rate 1.0 and mean time to finish 8.6 s.

Observed: 20 of 20, 8.6 s, median placement error 0.0039 m, identical to card 09. Every sheet renders cleanly and the blind judge agreed on 20 of 20. Against card 11 on the same seeds, the fast profile cuts the cycle from 14.0 s to 8.6 s with no loss in success. The prediction held.

Evidence: contact sheets in `experiments/manip/20261208-12-ur20-lift-fast-r2/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-12-ur20-lift-fast-r2/`.

Decision: keep, as the faster T2 profile.

Needs from others: none.

## 20261208-11-ur20-lift-nominal-r2

Tried: the rerun of card 08 (scripted UR20 suction lift, nominal speed, seeds 0 to 19) with the renderer closed after each trial, in MuJoCo (no Isaac run). The UR20 is a kinematic stand-in built from Universal Robots' published DH parameters, with a 16 by 10 cm vacuum pad as the suction cup, not UR's meshes or the Isaac asset.

Predicted: an exact repeat, success rate 1.0 and mean time to finish 14.0 s.

Observed: 20 of 20, 14.0 s, median placement error 0.0016 m, identical to card 08, so the MuJoCo run is deterministic. Every sheet renders cleanly and the blind judge agreed on 20 of 20. The prediction held.

Evidence: contact sheets in `experiments/manip/20261208-11-ur20-lift-nominal-r2/evidence/` (tiles 5 to 7 show the box held level at lift height), videos under `$RTOS_ARTIFACTS/evidence/20261208-11-ur20-lift-nominal-r2/`.

Decision: keep. M5's bare-table half passes: 20 of 20 with videos and an agreeing judge. This is a MuJoCo result only: the second-engine check is T2 in Isaac Sim with its UR asset (next card after the pi0.5 beside Isaac probe).

Needs from others: none.

## 20261208-09-ur20-lift-fast

Tried: the head-to-head for T2, every travel move at 0.4 of its nominal duration, same seeds 0 to 19 as card 08, in MuJoCo. The robot is a UR20 kinematic stand-in (Universal Robots' published DH parameters, capsule links, a vacuum pad as an adhesion actuator), not UR's meshes or the Isaac asset.

Predicted: success rate 0.9 (low 0.6), mean time to finish 8.5 s.

Observed: 20 of 20 on the predicates, mean time to finish 8.6 s against 14.0 s at nominal speed, median placement error 0.0039 m, median peak tilt 0.44 degrees. But the blind judge agreed on only 14 of 20, so the keep is blocked: every disagreeing sheet has corrupted rendering, not a failed lift.

Evidence: contact sheets in `experiments/manip/20261208-09-ur20-lift-fast/evidence/` (seed 7's sheet shows a mirrored, frozen frame from tile 7 on), videos under `$RTOS_ARTIFACTS/evidence/20261208-09-ur20-lift-fast/`.

Decision: drop, blocked by the judge rule; rerun as a new card once the rendering is fixed. On the predicates, the fast profile cuts the cycle time by more than a third at no cost in success.

Needs from others: none.

## 20261208-08-ur20-lift-nominal

Tried: M5's bare-table half, the scripted UR20 suction lift for T2 at nominal speed, seeds 0 to 19, in MuJoCo on a CHTC CPU node with software rendering. Same UR20 kinematic stand-in as card 09.

Predicted: success rate 0.95 (low 0.8), mean time to finish 13.6 s.

Observed: 20 of 20 on the predicates, mean time to finish 14.0 s, median placement error 0.0016 m, median peak tilt 0.31 degrees, no arm penetration. The blind judge agreed on only 14 of 20, and all six disagreements are sheets whose frames turn to noise after a few tiles.

Evidence: contact sheets in `experiments/manip/20261208-08-ur20-lift-nominal/evidence/` (seed 6's sheet is noise from tile 3), videos under `$RTOS_ARTIFACTS/evidence/20261208-08-ur20-lift-nominal/`.

Decision: drop, blocked by the judge rule. The fault is in my recorder: `run_lift.py` makes a new MuJoCo renderer per trial and never closes the old one, and under OSMesa a garbage-collected renderer frees the GL context mid-trial. Rerun as a new card with each renderer closed after its trial; the physics is deterministic, so the predicate numbers should repeat.

Needs from others: none.

## 20261208-07-isaac-t1-yawgrasp

Tried: the head-to-head against card 06. Same Isaac Sim stack, seeds and predicates, with the stock controller's hand turned by the cube's yaw (wrapped to 45 degrees) before it grasps.

Predicted: success rate 0.9 (low 0.8).

Observed: the predicates give 19 of 20 (0.95) against 15 of 20 for the stock hand angle; all three cubes the stock controller never grasped are now picked. 44.27 updates per second, 3892 MiB peak. But the blind judge agreed on only 16 of 20, under the 18 needed, so `check.py run` fails and the keep is blocked. All four disagreements are cubes near the disc's edge: three the predicate passes and the judge called unclear, one the predicate fails narrowly and the judge passed.

Evidence: contact sheets in `experiments/manip/20261208-07-isaac-t1-yawgrasp/evidence/` (seed 3's tile 12 shows the problem: the disc is a thin sliver from that low, distant end view), videos under `$RTOS_ARTIFACTS/evidence/20261208-07-isaac-t1-yawgrasp/`.

Decision: drop, blocked by the judge rule, though the prediction held on the predicates. The fault is the evidence, not the controller: the end view cannot show whether a cube's centre is on the disc. Next card re-runs the same controller and seeds with a close top-down end view and the robot hidden for that frame; scorer, seeds and judge questions unchanged.

Needs from others: none.

## 20261208-06-isaac-t1-bare

Tried: M3, T1 in headless Isaac Sim 6.0.1 with NVIDIA's stock Franka pick-and-place controller and two RTX cameras (a 1280x720 exterior and a 640x480 wrist camera), on a free CHTC L40S instead of Colab or AWS. Same table layout, seeds 0 to 19 and sealed predicates as M1.

Predicted: success rate 0.7 (low 0.4, high 0.95), about 40 sim updates per second, about 3800 MiB of GPU memory.

Observed: 15 of 20 (0.75) at 47.78 updates per second with both cameras recording, 3800 MiB peak GPU memory. Two kinds of miss: three strongly turned cubes (seeds 0, 1 and 16) were never grasped, because the stock controller always closes the hand at the same angle; two cubes (seeds 7 and 19) were carried and set down beside the disc. The blind judge agreed on 19 of 20; it called seed 4 a miss where the predicate passed, a cube right at the disc's edge, inside the predicate's tolerance (the distance is in `trials.jsonl`). The prediction held.

Evidence: one contact sheet per seed in `experiments/manip/20261208-06-isaac-t1-bare/evidence/` (seed 0 shows the missed grasp, seed 7 the short placement), exterior videos under `$RTOS_ARTIFACTS/evidence/20261208-06-isaac-t1-bare/`.

Decision: keep the Isaac pipeline for M4 (fast enough, and room for a VLA on a 24 GB GPU); drop the stock controller as it stands, since 15 of 20 is under the 16 bar. Next card turns its hand by the cube's yaw, as the MuJoCo skills do. Headless Isaac with RTX cameras now runs free on CHTC: the fix was deleting the old glvnd libraries that the NVIDIA driver installer ships into the container (`sim/manip/chtc/isaac_job.sh`).

Needs from others: none. The Isaac drop counter is unreliable and is not cited.

## 20261208-02-pi05-libero-spatial

Tried: M2, openpi's pi05_libero checkpoint on LIBERO-Spatial tasks 0 and 1, initial states 0 to 19 each, with openpi's own episode loop (seed 7, replan every 5 steps). Ran on CHTC in our own image, not Colab.

Predicted: success rate 0.97 (low 0.89); peak policy VRAM 9000 MiB.

Observed: 39 of 40 (success rate 0.975), within 10 points of the published 0.988. Task 0 placed 20 of 20, task 1 placed 19 of 20; the one miss ran out of steps with the bowl still held over the plate. Peak VRAM of the policy server was 8650 MiB (9270 MiB on the whole GPU), mean inference 88.6 ms, on an L40S. The blind judge agreed on 40 of 40, including the miss. The prediction held.

Evidence: one contact sheet per rollout in `experiments/manip/20261208-02-pi05-libero-spatial/evidence/` (the miss is `t1_ep07_sheet.jpg`), videos under `$RTOS_ARTIFACTS/evidence/20261208-02-pi05-libero-spatial/`.

Decision: keep. The LIBERO eval loop reproduces the published number, and pi0.5 fits on a 24 GB GPU next to a simulator, so M6 can plan on it. Caveat: two tasks against the published ten-task average, and VRAM was measured on an L40S, not an L4. The pi0.5 weights are under the Gemma terms, so this is benchmark-only.

Needs from others: rnd, the SmolVLA probe on the same two tasks is the head-to-head alternative; RTOS, the full LIBERO suite as a CHTC array (M6) can reuse `sim/manip/chtc/libero.sub` as is.

## 20261208-05-t1-grip4000-0p1kg

Tried: the stronger grip (finger servo kp 4000 N/m) on the task's own 0.1 kg cube, seeds 0 to 19, to check it breaks nothing.

Predicted: success rate 1.0 (low 0.95).

Observed: 20 of 20, median final error 0.0039 m, the same as M1. The blind judge agreed on 20 of 20. The prediction held.

Evidence: one contact sheet per seed in `experiments/manip/20261208-05-t1-grip4000-0p1kg/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-05-t1-grip4000-0p1kg/`.

Decision: keep (no regression).

Needs from others: none.

## 20261208-04-t1-grip4000-0p6kg

Tried: the one variable minilab's robustness card pointed at, the grasp. Menagerie's Panda finger servo has kp 100 N/m on the finger tendon, so closed on a 5 cm cube it pushes with only a few newtons (card 03 has the figure). Raised kp to 4000 N/m, which makes the grip hit Menagerie's own 100 N force cap (about 50 N of clamping, under a real Panda's 70 N continuous grip). Cube 0.6 kg, seeds 0 to 19, against card 20261208-03 on the same seeds.

Predicted: success rate 1.0 (low 0.85).

Observed: 20 of 20 where the current grip placed none, median final error 0.003 m, same timing as M1 (9.3 s). The blind judge agreed on 20 of 20. The prediction held.

Evidence: contact sheets in `experiments/manip/20261208-04-t1-grip4000-0p6kg/evidence/` (compare any seed with the same seed in card 03), videos under `$RTOS_ARTIFACTS/evidence/20261208-04-t1-grip4000-0p6kg/`.

Decision: keep. kp 4000 is the grip for every later T1 card, passed with `--grip-kp 4000`; `run_trials.py` keeps Menagerie's value as its default so M1's command still reproduces M1.

Needs from others: minilab, the cliff search can rerun with `--grip-kp 4000` to find where the new grip stops; scout, a real Panda's grip force figure to cite.

## 20261208-03-t1-grip100-0p6kg

Tried: the comparison arm for card 04, the M1 controller unchanged with a 0.6 kg cube, seeds 0 to 19.

Predicted: success rate 0.0 (high 0.1).

Observed: 0 of 20. The cube slips out just after the lift and ends near where it started (median final error 0.2288 m). The blind judge also saw 0 of 20, so the judge caught real failures, not only successes. The drop counter in `trials.jsonl` stayed at zero because the cube slips from low height, slower than its 0.3 m/s trigger; that counter needs fixing.

Evidence: contact sheets in `experiments/manip/20261208-03-t1-grip100-0p6kg/evidence/` (tiles 6 and 7 show the slip), videos under `$RTOS_ARTIFACTS/evidence/20261208-03-t1-grip100-0p6kg/`.

Decision: keep as the comparison arm; it confirms minilab's cliff on the report seeds.

Needs from others: none.

## 20261208-01-scripted-t1-bare

Tried: M1, scripted Franka Panda on T1 `pick_place_cube` on a bare table in MuJoCo, seeds 0 to 19, no model in the loop. Skills from `sim/vla_sim.py` with the hand turned to the cube yaw.

Predicted: success rate 0.95 (low 0.85, high 1.0).

Observed: 20 of 20 succeeded (success rate 1.0), median final error 0.0041 m from the target centre, mean 9.3 s to finish. No arm penetration of the table, no drops, no joint limit hits. The blind video judge agreed with the predicates on 19 of 20; it marked seed 1 unclear because the arm hides the cube from the video camera after the grasp. The prediction held.

Evidence: one contact sheet per seed in `experiments/manip/20261208-01-scripted-t1-bare/evidence/`, videos and trajectories under `$RTOS_ARTIFACTS/evidence/20261208-01-scripted-t1-bare/`, judge answers in `judge.json`. Seed 1's sheet shows the occlusion.

Decision: keep. M1 passes (`check.py card` and `check.py run` print ok). Next runs move the video camera so the hand does not hide the target.

Needs from others: none. RTOS sealed the task file and `sim/manip/predicates.py` on main. Recon: `sim/manip/cameras/delivery_area.json` is ready, with the Franka table placed provisionally at the twin origin.
