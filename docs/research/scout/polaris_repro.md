# PolaRiS: what is released, licenses, and what it takes to run on CHTC

Scout, 2026-12-08. Source reading only; nothing installed or run (mini has no GPU). Closes the "PolaRiS code license not checked" gap in `splat_sim2real.md`.

## What is released (all read from raw files, 2026-12-08)

- Code: `github.com/arhanjain/PolaRiS`, LICENSE is MIT (raw file; GitHub API says MIT). Last push 2026-07-13.
- Environments: HF dataset `owhan/PolaRiS-Hub`, card says `license: mit`, ungated, under 2 GB. Folders: block_stack_kitchen, food_bussing, move_latte_cup, nvidia_droid, organize_tools, pan_clean, tape_into_container. Each has mesh, Gaussian splat `.ply`, `initial_conditions.json`, `scene.usda`, and a rubric (success and progress) defined in `src/polaris/environments/__init__.py`.
- Policies: five co-trained DROID joint-position checkpoints at `gs://openpi-assets/checkpoints/polaris/...` (pi0.5, pi0-FAST, pi0, pi0 100k, PaliGemma binning), plus the base ones. Co-training recipe: 10 percent simulated data, 90 percent DROID, 1k steps (`docs/checkpoints_and_envs.md`). Serve with openpi `scripts/serve_policy.py`, config `pi05_droid_jointpos_polaris`. Eval: `scripts/eval.py --environment DROID-FoodBussing`. Output: videos and a CSV of success and progress per episode.
- New scenes: COLMAP then 2DGS (splat plus `fuse_post.ply` mesh), compose in a web GUI, add an environment entry (`docs/custom_environments.md`). Stated cost: 20 minutes human time, 40 minutes offline training.

## Licenses that matter for us

- PolaRiS code and Hub scenes: MIT.
- `src/diff-surfel-rasterization` and `src/simple-knn` carry the **Inria and MPII Gaussian-Splatting license**: research and evaluation use only, "non-commercially" (raw `LICENSE.md`). The splat renderer is therefore NC-internal even though the repo is MIT. Eval use passes; it cannot enter the product path. For a product-path twin renderer use gsplat (Apache-2.0, see `splat_trainer_gsplat.md`), which does not change the evaluation use here.
- Checkpoint weights: licence not stated in the README. pi0.5 base weights follow the Gemma terms (see `gemma_terms.md`). Unverified for the PolaRiS-specific checkpoints.
- Isaac Sim: `isaaclab==2.3.0` pins `isaacsim==5.1.0.*` (PyPI metadata). Our fleet runs use Isaac Sim 6.0.1, so PolaRiS needs its own 5.1 environment, not our 6.0.1 container.

## Numbers to match (from `splat_sim2real.md`, paper Sec 5, App C)

Pearson r 0.9 average between sim and real policy scores over 6 scenes (worst 0.81), r 0.98 with RoboArena; 20 real rollouts per policy per scene. Absolute success rates are in figures only, so a reproduction targets the ranking, not a table value.

## Plan and pitfalls

1. Smoke on CHTC: `uv sync` (CUDA 13 default, change the torch index for CUDA 12), download the Hub, run the random-action example on DROID-FoodBussing. Pass: the program prints `Episode Finished` with a rubric dict. Risks: Vulkan on the bad-node list; the 2DGS kernels JIT compile and need nvcc on the node; README tested only on 3090 and 5090 (24 GB, and 32 GB).
2. Serve pi05 PolaRiS checkpoint and run 20 episodes on the 6 scenes. The paper has no per-scene table in text, so there is no number to match; record success and progress and look for the right order of the five policies.
3. For our twin: the same pipeline (2DGS mesh as collider, splat for the camera) is what recon would test. `gs://` checkpoints need gsutil access; whether anonymous read works is unverified.
