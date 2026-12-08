# Scripted control: IK and motion-planning alternatives for the Panda

Scope: what could replace or sit beside the hand-written IK in `sim/vla_sim.py` (class `Panda`) for the scripted T1 and T2 skills (architecture-v2 milestone M1, bar 16 of 20).

## What we have
`Panda.ik` (sim/vla_sim.py lines 119 to 142) is damped least squares, 200 iterations, 6D error with the home orientation held, joint clipping, no collision check. `skill_pick` and `_place` move in joint space on a cosine ramp between IK solutions with no path planning. It raises "out of reach" when position error is above 1 cm. Known limits: no obstacle avoidance (a table-edge or box between the hand and the target is ignored), no singularity handling beyond damping 1e-4, and a joint-space straight line can sweep the hand through objects.

## Candidates

| Method | What it adds | License | Runs on the mini | Published numbers |
|---|---|---|---|---|
| mink 1.4.0 | Differential IK as a QP on MuJoCo: joint limits, collision-avoidance inequalities, posture task, Panda example | Apache-2.0 (pyproject `license`, LICENSE file read) | Yes: macOS arm64 wheels for Python 3.11 to 3.14 on PyPI | None. README gives no benchmark. |
| MPlib 0.2.1 | Sampling-based planning (collision-free paths) with screw-motion and IK helpers | MIT (LICENSE file read) | Probably not: PyPI lists only manylinux x86_64 wheels (Python 3.8 to 3.12); a Mac build from source is untested | None in README. |
| cuRobo (v2, v1 pinned at v0.7.8) | GPU collision-free IK and trajectory optimisation | Apache-2.0 (LICENSE file read; older v1 releases used an NVIDIA license, not rechecked) | No, needs a CUDA GPU | Paper abstract (arXiv 2310.17274): hard problems solved in 50 ms on average, 60x faster than prior trajectory optimisation; geometric planner 20 ms; collision-free IK over 7000 queries per second. No success rates read. |

None of the three publishes success on our task, so published numbers cannot decide this; a measurement on our scene can.

## Recommendation
Try mink first. It is the smallest change: replace `Panda.ik` with a mink configuration (frame task on the TCP, posture task, joint limits, a collision-avoidance limit between hand and table or box), keep the cosine joint ramp. It fits the mini, is Apache-2.0, and needs no GPU. MPlib and cuRobo matter only if the scripted task needs paths around obstacles, which T1 (cube on a bare table) does not.

The metric is the one already in the architecture: scripted success over seeds 0 to 19 with the sealed scorer, plus two cheap extras measurable without a scorer: IK failure rate over a grid of reachable table targets, and minimum hand-to-object clearance along the path.

## Pitfalls
- Gripper force dominates over IK: stock `actuator8` squeezes about 2 N (see `panda_grasp_force.md`). A better IK will not fix drops above 0.25 kg, so run the gripper card first or hold it fixed in this comparison.
- mink needs Python 3.11 or newer; check the venv before installing.
- Hold the home gripper orientation in both methods, otherwise the comparison changes two things.

## Unverified
- mink success or timing numbers (none found in README; docs and paper not opened).
- MPlib license text matches MIT (read), but the macOS build is untested.
- cuRobo v2 numbers (README gives none) and whether v1 license differs.
- cuRobo paper success-rate tables (only the abstract was read).

## Addendum 2026-12-08: cuRobo paper numbers read
Source: cuRobo paper arXiv 2310.17274 (HTML, summarizer fetch; the last 59k of 159k characters not read). Success rates are in Figure 6, not a table; the paper's own tables (1 to 7) hold no benchmark results, so the figure values are as quoted by the fetcher. Panda, 2600 problems (MotionBenchMaker 800 plus MPINets 1800), RTX 4090: cuRobo and cuRobo-GP 99.8% (5 failures), Tesseract-GP (OMPL RRTConnect) 98.6% (36), Tesseract (TrajOpt) 98.53% (38). Mean motion generation 50 ms against 2.95 s for Tesseract (Fig. 12); 1000-batch IK 27 ms against TracIK 629 ms (Fig. 17); rejection-sampled TracIK fails 20% of collision-free IK problems. The paper text is CC BY-NC-ND, which is the paper, not the code. These are free-space and cluttered-scene planning numbers, not scripted pick success, so they do not predict our T1 result. Still unverified: mink numbers, MPlib on macOS, cuRobo v2.
