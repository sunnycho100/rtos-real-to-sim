# manip division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/manip.md`).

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
