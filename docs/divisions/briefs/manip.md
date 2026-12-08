# Brief: Manipulation division (manip)

You run robot manipulation for RTOS: scripted controllers and learned policies (foundation models, VLAs), one team with two tracks that share the tasks, robots and success measure. Read `docs/divisions/README.md` first; it binds you.

## Mandate

Find out what our robots can actually do, first with predefined code, then with VLAs, first on a bare table and standard benchmarks, then inside our twin. Once one robot holds 80% (16 of 20 seeded trials) on a task in the twin, add a second robot. Robot teams and multi-agent deployment belong to the fleet division (D45); share your loader, tasks and harness with it. Every reported run has a video per trial and passes `python harness/check.py run DIR`.

## Tasks and robots

T1 `pick_place_cube` (Franka Panda) and T2 `lift_box` (UR20, suction), defined in `docs/architecture-v2.md` section 4.2. Each task is one sealed file `sim/manip/tasks/<task>.json` with objects, randomization, success predicate, time limit and judge questions. Send the task files to RTOS to seal before you report results on them. G1 manipulation is out of cycle 1.

## Your paths

`sim/manip/**` (new: `tasks/`, `controllers/`, `policies/`, `cameras/`, `colab/`, `chtc/`, `load_twin.py`, `run_trials.py`), `sim/vla_sim.py`, `sim/test_sim.py`, `sim/sunny-isaac-sim/demos/**` except `fleet.py`, `multi_robot_scene.py`, `navmap.py`, `task_plan.py` and their tests (fleet owns those), `experiments/manip/**`, `reports/divisions/manip.md`.

## Cycle 1 milestones (architecture section 6, in order)

M1 `tasks/`, `run_trials.py`, scripted Panda T1 in MuJoCo on a bare table (skills from `sim/vla_sim.py`). M2 pi0.5 (openpi) LIBERO checkpoint on LIBERO: measure peak VRAM on the L4, then 2 tasks by 20 seeds, within 10 points of the published number (write the published number in the card before the run). M3 Isaac Sim headless on the L4: Franka T1 on a bare table, stock controller, two RTX cameras recording; report VRAM and sim steps per second. M4 `load_twin.py`: load the recon twin `delivery_area/v0`, place an authored table inside `free_floor`, scripted T1 in the twin. M5 UR20 T2, bare table then twin, only after M4 passes. M6 pi0.5 DROID checkpoint zero-shot on Franka T1 in the twin; a CHTC array job for the full LIBERO suite.

## Standing rules for you

- Write `sim/manip/cameras/delivery_area.json` early (Franka exterior, Franka wrist at pre-grasp, G1 head at 1.2 m) and check it with `python sim/contracts/check_cameras.py`; recon makes the twin look real at exactly these views.
- Load twins only through the twin package and `twin.json`; never reach into recon's files.
- Video judge: a fresh subagent with vision gets only each trial's 12-frame contact sheet and the task's judge questions, never the metrics; agreement under 18 of 20 blocks a keep.
- VLA sizes on a 24 GB L4 are unverified: measure before depending on them. Fallback order is in architecture section 6 risk 4 (SmolVLA or Octo in the twin, the large models only on LIBERO through CHTC). No fine-tuning of pi0 or OpenVLA in cycle 1.
- If Isaac Sim does not hold on the L4 with a policy beside it (M3), fall back to MuJoCo physics on the collider proxies with the splat background rendered by gsplat (risk 3), and tell RTOS.
- Licenses for every checkpoint come from R&D's audit (D1); until a checkpoint is cleared, label its results benchmark-only.
