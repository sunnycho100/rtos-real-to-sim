# Reproduction plan: pi0.5 vs SmolVLA on all 10 LIBERO-Spatial tasks (100 episodes per policy)

Date 2026-12-08. For manip's ranking card. Builds on `pi05_libero_repro.md` (pi0.5 side, openpi) and `vla_libero.md` (published numbers). Nothing was run.

## Checkpoints

| Policy | Checkpoint | Source |
|---|---|---|
| pi0.5 | `gs://openpi-assets/checkpoints/pi05_libero/` (config `pi05_libero`, 30k steps) | openpi README; manip already ran it (card 20261208-02) |
| SmolVLA | `lerobot/smolvla_libero` (Apache-2.0 on the card; trained from `lerobot/smolvla_base` on `lerobot/libero`, 25k steps, batch 32, seed 1000, `train_config.json`) | HF model card and configs, read |

Use the openpi checkpoint for pi0.5 and the LeRobot one for SmolVLA, each in its own native harness, or put both in one harness (below). Do not mix the LeRobot port `lerobot/pi05_libero_finetuned_v044` into a result labelled "openpi".

## Episodes and init states

- 100 per policy over 10 tasks is 10 per task. Each task has 50 standard init states (`task_suite.get_task_init_states(task_id)`); use init states 0 to 9 for both policies so they see identical starts (paired comparison).
- openpi `examples/libero/main.py`: init state `episode_idx`, seed 7, `num_steps_wait` 10, Spatial cap 220 steps. LeRobot `lerobot-eval`: `--env.init_states=true`, cap 280 steps, 20 Hz; the docs advise the same `--seed`, `init_states=true` and `--eval.batch_size` equal to episodes per task for paired runs, and `hard_reset` (default) when reproducing benchmarks.
- Cap differs (220 vs 280). Use one cap for both policies; 280 is the more lenient and is what the SmolVLA paper-style harness uses.
- LeRobot recommends 10 episodes per task and 3 seeds. At 10 per task, a task at 9/10 has a 95% Wilson interval of about 60 to 98%, so per-task rankings are noise; only the 100-episode total is usable (power note in `scripts/libero_trial_power_output.txt`).

## Eval script

Recommended: one harness for both, to remove harness differences from the comparison: `lerobot-eval --env.type=libero --env.task=libero_spatial --eval.n_episodes=10 --eval.batch_size=10 --env.init_states=true --seed 7 --policy.path=<ckpt>` with `--policy.n_action_steps` set explicitly. For pi0.5 in this harness use the LeRobot port (labelled as such), and separately reproduce the openpi number with openpi's own loop (already done by manip on tasks 0 and 1). If manip keeps both native, run SmolVLA in LeRobot and pi0.5 in openpi, and report the harness next to each number.

## Numbers to predict against

Per-task published numbers: none found for either policy on Spatial. openpi and the SmolVLA paper (arXiv 2506.01844 Table 2) report suite level only; a 2026 controlled-evaluation paper (arXiv 2611.38676) has per-task tables for Object, not Spatial (HTML read to character 149,350; unverified beyond that). So the ranking card should predict the 100-episode total, not tasks.

| Policy | Published Spatial | Source | Predicted on 100 episodes (low, high) |
|---|---|---|---|
| pi0.5 | 98.8 (openpi); 97.0 (LeRobot port, 10 per task, `n_action_steps=10`) | openpi `examples/libero/README.md`; LeRobot docs libero | 96 (91, 99) |
| SmolVLA 0.45B | 90 (paper Table 2) | arXiv 2506.01844 | 80 (65, 90), see gap below |

## Known differences that can explain a gap

1. **Actions executed per chunk (largest).** arXiv 2611.38676 Table 25, standard LIBERO-Spatial, 500 episodes: pi0.5 96.8, 95.4, 91.0, 84.0 at 5, 10, 25 and 50 executed actions; SmolVLA 76.6, 75.4, 70.8, 58.8 at the same settings. The "default" column is 50 for these checkpoints in that paper. openpi's client executes 5 of a 10-action chunk (`replan_steps` 5, `action_horizon` 10); the LeRobot docs say they use `n_action_steps=10` "matching the original OpenPI", which is not what `main.py` does (5), so the two harnesses differ already for pi0.5. For SmolVLA, `config.json` of `lerobot/smolvla_libero` has chunk 50 and `n_action_steps` 10, but that paper reports a 50-action default; check which value your loaded config really uses before the run, and pin it in the card.
2. **SmolVLA published 90 vs this checkpoint.** The same paper measures 75 to 77 for SmolVLA at 5 to 10 actions, 14 points under Table 2's 90. Table 2 is the paper's own model (0.45B, its own training and eval); `smolvla_libero` is a later LeRobot checkpoint (25k steps, batch 32). Expect the checkpoint to land under 90; the low end of the prediction reflects that. Which protocol produced the 90 is unverified.
3. **Image resolution.** pi0.5: client resizes 256 to 224 with padding and rotates both images 180 degrees (openpi `main.py`). SmolVLA: config input 256x256 per camera, `resize_imgs_with_padding` 512x512, `image_transforms` off at train time. The LeRobot env feeds 360x360 renders in its env features (`train_config.json` env block, `observation_height` 360); the checkpoint's input is 256, so check which resize the eval path applies. Unverified whether LeRobot rotates the images the same way as the training data.
4. **State normalisation.** SmolVLA: `STATE` and `ACTION` MEAN_STD, images IDENTITY, state 8-dim (eef pos, axis-angle, gripper qpos), padded to 32. pi0.5 `pi05_libero`: openpi quantile normalisation with norm stats stored in the checkpoint (`discrete_state_input=False`; quantile detail is from memory of openpi `docs/norm_stats.md`, not re-read here). Both are tied to their checkpoint; the failure mode is loading the wrong stats (a feature-name mismatch, `rename_map` image to camera1 and image2 to camera2 in the train config).
5. **Control mode and actions.** LeRobot `--env.control_mode=relative` (default) must match the policy; both checkpoints use delta actions (openpi `extra_delta_transform=False`).
6. **Data and revision.** SmolVLA trained on `lerobot/libero` (re-encoded video, slightly lossy); pi0.5 on `physical-intelligence/libero`. LeRobot advises pinning the dataset revision.
7. **Settling and seed.** `num_steps_wait` 10 and `env.seed` shift object positions even with fixed init states; keep one seed for both policies. Soft resets (`hard_reset=false`) are not bit-identical.
8. **Licenses.** SmolVLA Apache-2.0 on the card (VLM license unverified); pi0.5 weights under Gemma terms (`gemma_terms.md`), benchmark-only.

## Pitfalls for the card

- Pin `n_action_steps` (or `replan_steps`) per policy in the card and report it; a 5 versus 50 setting moves pi0.5 by 13 points and SmolVLA by 18 (Table 25 above).
- LIBERO needs Linux; run on CHTC (or test the mini smoke in `libero_macos_rendering.md` first).
- SmolVLA on MPS (mini) fits 100 episodes in about 0.3 to 0.6 h if LIBERO renders; see `smolvla_apple_silicon.md`.

## Decision rule suggestion

pi0.5 above SmolVLA by more than 10 points on 100 paired episodes is a real ranking (published gap is 9 points; at 100 episodes a 10-point difference is about 1.5 standard errors, so also report the paired discordant counts). A pi0.5 result under 91 means a harness problem (per `pi05_libero_repro.md`, a miss over 3 points of 98.8 is a container or version issue).
