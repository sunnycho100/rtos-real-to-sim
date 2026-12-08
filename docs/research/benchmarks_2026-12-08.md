# Public manipulation benchmarks we can score against (2026-12-08)

Owner: rnd. Gathered by an rnd research subagent that opened each primary source; "V" = primary source opened, "U" = unverified. Compute figures are estimates unless a source is cited. License classes come from `license_audit_2026-12.md`.

## Ranking for us (cheapest credible reproduction first)

### 1. LIBERO (Franka, agentview plus wrist, MuJoCo, EGL headless; code MIT, datasets CC BY 4.0)

| Checkpoint | Spatial | Object | Goal | Long | Avg | Protocol | Source |
|---|---|---|---|---|---|---|---|
| pi0.5 `pi05_libero` (openpi) | 98.8 | 98.2 | 98.0 | 92.4 | 96.85 | 50 trials per task, seed 7, replan every 5 steps, 224 px resize with padding, wait 10 steps; max steps 220, 280, 300, 520 | openpi `examples/libero` README and `main.py` (V) |
| pi0.5 LeRobot `pi05_libero_finetuned` | 97.0 | 99.0 | 98.0 | 96.0 | 97.5 | 10 episodes per task, `n_action_steps=10` | huggingface.co/docs/lerobot/libero (V) |
| OpenVLA-OFT `moojink/openvla-7b-oft-finetuned-libero-*` | 97.6 | 98.4 | 97.9 | 94.5 | 97.1 | 50 trials per task, 8-step chunks, 3 seeds, A100 (drifts on other GPUs, repo note) | arXiv 2502.19645 Table I (V) |
| GR00T N1.7-LIBERO | 195/200 | 197/200 | 195/200 | 189/200 | | 720 max steps, 8 action steps. The README's percentages do not match its fractions; predict against the fractions | Isaac-GR00T `examples/LIBERO` README (V) |
| SmolVLA 0.45B | 90 | 96 | 92 | 71 | 87.3 | 10 trials per task, one action per inference; trained from the VLM, not from `smolvla_base` | arXiv 2506.01844 Table 2 (V) |
| Octo v1.0 fine-tuned | 78.9 | 85.7 | 84.6 | 51.1 | | no numbers for Octo 1.5 | (V) |

Fit: L4 (SmolVLA about 2 GB, pi0.5 and GR00T 8 to 10 GB, OFT about 16 GB, U). 20 episodes about 10 to 15 minutes (U). A 20-episode run has a 95% interval of roughly plus or minus 15 points near 80%; 10 tasks by 10 episodes per suite is the credible size.

### 2. RoboCasa365 (vendored in `sim/mujoco_houses/third_party/robocasa`; code MIT, assets CC BY 4.0)

Franka Panda on an Omron mobile base, one wrist and two third-person cameras at 256 px. 50 tasks (18 atomic-seen, 16 composite-seen, 16 composite-unseen), 30 trials per task (V).
- pi0.5 (`robocasa/robocasa365_checkpoints`, `pi05_pretrain_human300/multitask_learning/75000`): atomic-seen 39.6, composite-seen 7.1, composite-unseen 1.2, overall 16.9 (robocasa.ai leaderboard and arXiv 2603.04356 Table 1, V). Eval code `github.com/robocasa-benchmark/openpi`. **Pin RoboCasa v1.0.0**: v1.0.1 made horizons 1.5 times longer, and the pi0.5 entry is on v1.0.0.
- GR00T N1.6: 51.1, 9.4, 1.7 on v1.0.1 (V); NC weights, internal only.
- GR00T's own "RoboCasa 70.8%" is the older 24-task set with no released checkpoint.
- Fit: L4, at least 8 GB for inference; 20 episodes 30 to 60 minutes (U).

### 3. RoboLab (NVlabs; DROID Franka in Isaac Lab; Apache-2.0)

Exterior plus wrist camera, Isaac Sim 5.0 and Isaac Lab 2.2 headless, RTX GPU, 48 GB recommended, 30 GPU hours per 100 tasks (README, V).
- pi0.5 `pi05_droid_jointpos` (not the velocity `pi05_droid`): 28.0%, 336 of 1200, RoboLab-120 at 10 episodes per task (leaderboard, V).
- GR00T N1.7-DROID: 412 of 4800 (8.58%), 40 per task, open-loop horizon 8, 4 denoising steps, 180 by 320 cameras; BananaOnPlateTask 40 of 40 and UnstackRubiksCubeTask 38 of 40 are cheap smoke targets (Isaac-GR00T `examples/RoboLab`, V). N1.7 needs gated Cosmos-Reason2-2B.
- Fit: CHTC 48 GB RTX nodes with the Vulkan ICD in Apptainer; too tight for one 24 GB L4 with a policy server (U).

## PolaRiS

No success-rate tables. The website data file `polaris-evals.github.io/assets/data/main_correlation_data.json` gives normalized progress, sim against real, for `pi05_droid_jointpos`: BlockStack 0.544 / 0.833, FoodBussing 0.58 / 0.70, LatteCup 0.333 / 0.85, OrganizeTools 0.60 / 0.85, PanClean 0.55 / 0.70, Tape 0.80 / 0.75 (V). Whether these are the base checkpoint or the sim-cotrained `pi05_droid_jointpos_polaris` is unverified. 50 sim rollouts per task, joint-position actions, horizon 15. Six environments on HF `owhan/PolaRiS-Hub` (under 2 GB). Needs Isaac Lab plus the JIT-compiled (Inria-licensed) rasterizer: NC-internal. Best fit for our own phone-scan twins later, weaker as a reproduction target.

## Everything else

| Benchmark | Our checkpoints with published numbers | License (code / assets) | Rendering | Franka + wrist |
|---|---|---|---|---|
| LIBERO-Plus | OFT 69.6 total (README leaderboard, V); a prompt bug reported by a second paper (U) | none stated | EGL | Yes |
| LIBERO-PRO | pi0.5 Goal 0.97, Spatial 0.96, Long 0.93, Object 0.98, falling to 0.0 to 0.4 under its perturbations (README, V; perturbation labels undefined) | MIT / CC BY 4.0 | EGL | Yes |
| SimplerEnv | GR00T N1.7 Bridge 62.3% avg, Fractal 72.5% avg (100 per task; Isaac-GR00T README, V) | MIT | SAPIEN, Vulkan | No |
| ManiSkill3 | none | Apache / CC BY-NC 4.0 | Vulkan | varies |
| RoboArena | real-world pairwise rankings only | | | DROID, real |

## What rnd recommends to manip

1. M2 as planned (pi0.5 on LIBERO) but follow openpi's own protocol exactly (seed 7, replan 5, the per-suite max steps); otherwise a miss is uninterpretable.
2. Add SmolVLA on LIBERO: the only fully permissive checkpoint with a published number (87.3 average, 10 trials per task).
3. RoboCasa365 v1.0.0 with the released pi0.5 checkpoint: it scores the robot in the same robosuite stack we vendor, and its low published numbers (16.9 overall) make it a sensitive check.
4. RoboLab is the DROID-Franka-in-Isaac reproduction that matches the twin path (M6); plan it on CHTC 48 GB nodes once M3 shows Isaac runs there.
