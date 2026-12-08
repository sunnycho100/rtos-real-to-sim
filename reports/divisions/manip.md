# manip division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/manip.md`).

## 20261208-01-scripted-t1-bare

Tried: M1, scripted Franka Panda on T1 `pick_place_cube` on a bare table in MuJoCo, seeds 0 to 19, no model in the loop. Skills from `sim/vla_sim.py` with the hand turned to the cube yaw.

Predicted: success rate 0.95 (low 0.85, high 1.0).

Observed: 20 of 20 succeeded (success rate 1.0), median final error 0.0041 m from the target centre, mean 9.3 s to finish. No arm penetration of the table, no drops, no joint limit hits. The blind video judge agreed with the predicates on 19 of 20; it marked seed 1 unclear because the arm hides the cube from the video camera after the grasp. The prediction held.

Evidence: one contact sheet per seed in `experiments/manip/20261208-01-scripted-t1-bare/evidence/`, videos and trajectories under `$RTOS_ARTIFACTS/evidence/20261208-01-scripted-t1-bare/`, judge answers in `judge.json`. Seed 1's sheet shows the occlusion.

Decision: keep. M1 passes (`check.py card` and `check.py run` print ok). Next runs move the video camera so the hand does not hide the target.

Needs from others: none. RTOS sealed the task file and `sim/manip/predicates.py` on main. Recon: `sim/manip/cameras/delivery_area.json` is ready, with the Franka table placed provisionally at the twin origin.
