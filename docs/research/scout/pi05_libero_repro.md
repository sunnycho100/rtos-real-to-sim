# Reproduction plan: openpi pi05_libero on LIBERO

Sources read 2026-12-08 (raw files from github.com/Physical-Intelligence/openpi, main): `README.md`, `examples/libero/README.md`, `examples/libero/main.py`, `examples/libero/compose.yml`. Not opened: the Dockerfiles, the policy config in `src/openpi/training/config.py`.

## Checkpoint and expected number

- Checkpoint: `gs://openpi-assets/checkpoints/pi05_libero/` (README table; anonymous download worked, see the weights entry in the report). Trained in openpi with the `pi05_libero` config, "π0.5 @ 30k (finetuned)".
- Expected success (`examples/libero/README.md`, Results): Spatial 98.8, Object 98.2, Goal 98.0, LIBERO-10 92.4, average 96.85.
- Correction to `vla_libero.md` and the draft card: use these per-suite numbers from the repo itself. Object 98.2 and LIBERO-10 92.4 are the ones to compare against, not the 98.8 Spatial number alone.
- Trials: `num_trials_per_task` defaults to 50, so 500 episodes per 10-task suite and 2000 for four suites. This settles the "trials per task unverified" field in `cards/pi05-vs-smolvla-libero-spatial.json` (n_trials 500 is right).

## Exact eval settings (from `main.py`)

- Server: `uv run scripts/serve_policy.py --env LIBERO` (default checkpoint) or `policy:checkpoint --policy.config pi05_libero --policy.dir <path>`.
- Client: `--args.task-suite-name` in libero_spatial, libero_object, libero_goal, libero_10; seed 7; `replan_steps` 5; `resize_size` 224; `num_steps_wait` 10 (dummy actions while objects settle).
- Max steps per episode: Spatial 220, Object 280, Goal 300, LIBERO-10 520.
- Each episode starts from `task_suite.get_task_init_states(task_id)[episode_idx]`; success is the env's `done` flag.
- Env render 256 by 256, images rotated 180 degrees before sending (comment: "match train preprocessing"); state sent is eef position, axis-angle from `robot0_eef_quat`, and gripper.

## Cost and hardware

- README memory table: inference above 8 GB (example RTX 4090); LoRA fine-tune above 22.5 GB; full fine-tune above 70 GB. So eval fits any CHTC card; this closes the "pi0.5 GPU memory unverified" gap in `vla_libero.md`.
- Wall time per suite was not stated anywhere I opened (unverified). Plan 2 GPU hours for four suites as a placeholder; the card says 120 minutes for Spatial alone, which is generous.

## Pitfalls

- `git submodule update --init --recursive` or the LIBERO import fails.
- EGL errors: rerun with `MUJOCO_GL=glx` (the compose file sets `MUJOCO_GL=egl`, `PYOPENGL_PLATFORM=egl`, `privileged: true`, host network, X11 mount). CHTC runs Apptainer, not Docker, so the compose file will not run as is; manip has to translate it (two processes, server and client, on one node, port 8000).
- Non-Docker path needs Python 3.8 and a cu113 torch index for the client; the server is a separate uv environment.
- `env.seed(seed)` comment in `main.py`: the seed moves object positions even with a fixed init state, so keep seed 7 or the number is not comparable.
- Do not change `replan_steps` or the image rotation; both are baked into how the checkpoint was trained.
- Weight license is the Gemma question from the earlier report entry: reference baseline only.

## Decision

Run order for manip: Spatial first (already carded), then Object, Goal, LIBERO-10 if Spatial lands within 3 points of 98.8. A miss larger than 3 points on any suite is a container or version problem, per the card's rule.

## Addendum 2026-12-08: the `pi05_libero` config, read

Source: raw `src/openpi/training/config.py` on main (lines 744 to 767, plus `LeRobotLiberoDataConfig` at line 282). This closes the "policy config not opened" gap above.

- Model: `Pi0Config(pi05=True, action_horizon=10, discrete_state_input=False)`. The policy predicts 10 actions per chunk and the client executes 5 (`replan_steps` 5), so half of each chunk is discarded. Do not raise `replan_steps` above 10.
- Training data: `physical-intelligence/libero` (LeRobot format), prompts taken from the task text. Its license was not read here (the card in `libero_data_license.md` covers `HuggingFaceVLA/libero`, a different repo).
- Recipe: batch 256, AdamW with gradient clip 1.0, cosine schedule with 10k warmup and a flat 5e-5 (peak equals decay LR), EMA 0.999, 30,000 steps, initialised from `gs://openpi-assets/checkpoints/pi05_base/params`. This matches the README's "30k (finetuned)".
- `extra_delta_transform=False`: LIBERO actions are already deltas, so no delta conversion is applied; only older pi0 checkpoints used it. A client that sends absolute actions would break the number.
- Inputs (via `libero_policy.LiberoInputs`, not opened): keys `image`, `wrist_image`, `state`, `actions`, `prompt`, matching what `main.py` sends.

Division to act: manip (the serve command in the plan stays `--policy.config pi05_libero`; no change to the card).
