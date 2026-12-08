# Shared Poses and Depth Prior Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every capture produces the splat (looks) and the collider (touch) from one pose solve, and a learned depth prior both fills the collider's holes and pulls the splat onto real surfaces.

**Architecture:** One capture folder (`CAPTURE/images`, `CAPTURE/sparse/0`) is written once by `poses.sh` and read by every later stage. MoGe-2 gives per-image metric depth and normals, scaled per image to the PatchMatch depth on the same pixels. The collider is a TSDF of PatchMatch depth with prior depth only where PatchMatch has none. 3DGRUT trains with an added depth and normal loss against that same fused depth, so both layers aim at one surface. `recon.sh` runs the stages in order and stops at the first failed check.

**Tech Stack:** COLMAP 4.2.1 (`global_mapper`, PatchMatch), 3DGRUT 3DGUT MCMC (`grut_setup2.sh`, bb203b1 plus the no-transform patch), MoGe-2 `Ruicheng/moge-2-vitl-normal`, Open3D 0.19, Colab L4.

**Spec:** Items 1 and 2 of the Niantic comparison notes (pasted in chat 2026-11-26, drawn from `reports/Niantic Spatial real to sim architecture.md`): (1) solve poses once and use them for both layers; (2) add a depth prior as a depth and normal loss for the splat and as TSDF input for the mesh.

## What the existing results already say (read before Task 1)

- On ETH3D `delivery_area` both layers **already use the same poses** (ETH3D's; camera centres agree to under 1 mm, `sim/sunny-scene-recon/README.md`). So the splat's +54 cm is not a pose problem. It is the splat's depth readout sitting behind real surfaces (Gaussian centre bias plus a background tail, `docs/research/critic_grut_result.md`). Item 1 matters for our own captures, where no poses are given and each tool would otherwise solve its own. Item 2 is the one aimed at the 54 cm.
- PatchMatch TSDF collider: F1 0.73 / 0.83 at 2 / 5 cm, 88% of laser rays within 5 cm, but no surface on 30% of pixels, and robots fell through the cracks. Poisson closes them (3% holes) but is less accurate (79%). The prior fill targets exactly that gap.
- Warehouse (synthetic, glossy floor): splat depth 2.1 times too deep on the floor, right on walls (median ratio 1.01). A monocular prior does not see reflections, so it should fix this without `floor_clip.py`.

## Global Constraints

- Licenses must allow commercial use: Apache-2.0, MIT or BSD only. MoGe-2 (code and `moge-2-vitl-normal` weights MIT, verified 2026-11-26) is the prior. Metric3D v2 (BSD-2) is the fallback. **Excluded:** MVSAnywhere (non-commercial), Depth Anything V2 Base/Large (CC-BY-NC-4.0), UniDepth (non-commercial).
- Heavy compute runs on a Colab L4 via the `colab` CLI, never the Mac. Do not use the lab GPUs (`ssh cee`) without asking Sunghwan.
- Keep the dataset (COLMAP) frame end to end: 3DGRUT with no world normalization, NuRec export with `--no-transform` (patch in `sim/sunny-isaac-sim/colab/grut_setup2.sh`).
- Open3D pinned at 0.19 (`/content/o3d19`); 0.20's legacy TSDF returns empty meshes.
- Self-checks follow the repo pattern: `python FILE.py` with no arguments runs asserts and prints `ok` (see `grut_collider.py`).
- An Opus critic subagent reviews the method before Task 3 and after Tasks 4 and 5 (standing rule); relay its verdict and fold fixes in before the next task.
- All new files live in `sim/sunny-scene-recon/colab/`.

## Review Focus

1. **Per-image prior scale drifts** between neighbouring views (few PatchMatch pixels on a close textureless wall), which stacks ghost surfaces in the TSDF. Expect one consistent surface. Pinned by the scale-spread bar in Task 3.
2. **Prior invents surfaces on glass, mirrors and sky** where PatchMatch is empty, giving an invisible wall or a fake floor. Expect them to show up as prior-filled in the source mask so they can be found. Pinned by the source-mask share report in Task 4; real handling is item 6 (trust maps), out of scope.
3. **Thin structures** (railings, poles, shelf edges) smoothed away by the prior or the normal loss. Expect obstacle recall to hold. Pinned by the per-obstacle recall bar in Task 4.
4. **The depth loss costs appearance** (PSNR drop, new floaters). Expect looks within 1 dB. Pinned by the PSNR bar in Task 5.
5. **Pose solve registers only part of the capture** and later stages run on the rest without saying so. Expect a hard stop. Pinned by the registration check in Task 1.

---

### Task 1: One pose solve per capture, one frame check

**Files:**
- Create: `sim/sunny-scene-recon/colab/poses.sh`
- Create: `sim/sunny-scene-recon/colab/frame_check.py`
- Create: `sim/sunny-scene-recon/colab/recon.sh`

**Interfaces:**
- Produces: `bash poses.sh CAPTURE [GIVEN_MODEL_DIR]` writes `CAPTURE/sparse/0/{cameras,images,points3D}.txt` (PINHOLE, undistorted, the frame every later stage uses) and `CAPTURE/poses.json` `{"source": "given"|"global_mapper", "n_images": int, "n_registered": int}`; exits 1 if `n_registered < 0.9 * n_images`.
- Produces: `python frame_check.py CKPT SPARSE_DIR [USDZ]` exits 1 unless every training camera centre in the 3DGRUT checkpoint is within 1 mm of `images.txt` and the USDZ Volume local-to-world is rigid with last column (0, 0, 0, 1). Prints one JSON line `{"max_centre_err_m": float, "volume_rigid": bool}`.
- Produces: `bash recon.sh CAPTURE NAME` runs stages `poses`, `patchmatch`, `tsdf`, `grut`, `pack`, `checks` in order, each skipped if its output exists, stopping on the first non-zero exit. Outputs under `CAPTURE/out/NAME/`. Later tasks add stages.

- [ ] **Step 1: Write the self-check in `frame_check.py __main__`** (no args): a synthetic checkpoint-centre list and `images.txt` that agree pass; one centre moved 2 mm fails; a 4x4 with translation in the last column (the transposed NuRec bug) fails `volume_rigid`.
- [ ] **Step 2: Run `python frame_check.py`**, expect it to fail (functions not written).
- [ ] **Step 3: Implement `frame_check.py`.** Camera centres from the checkpoint via `threedgrut.datasets.make` (as `grut_depth.py` does); USDZ matrix read as in `grut_collider.py`.
- [ ] **Step 4: Run `python frame_check.py`**, expect `ok`.
- [ ] **Step 5: Implement `poses.sh`.** Given poses: copy `GIVEN_MODEL_DIR` into `sparse/0`. Otherwise: the `compare_splat.sh` lines 31 to 37 recipe (SIFT, exhaustive matching, `global_mapper`, `model_orientation_aligner`, TXT), then `image_undistorter` so `CAPTURE/images` and `sparse/0` are the undistorted pair.
- [ ] **Step 6: Implement `recon.sh`** with the stage bodies taken from `sim/sunny-isaac-sim/colab/pm_da.sh` (PatchMatch), `da_tsdf.sh` (TSDF) and `grut_run.sh` (3DGRUT, pack), all reading `CAPTURE/images` and `CAPTURE/sparse/0` instead of their own copies. `checks` runs `frame_check.py`, the ETH3D evaluator when the capture has a scan, and `splat_vs_collider.py ... SCAN_DIR`, writing `CAPTURE/out/NAME/checks.json`.
- [ ] **Step 7: Baseline on Colab, given poses:** `bash recon.sh /content/cap/da da_base` with ETH3D's poses. Expect `frame_check` to pass and `checks.json` to reproduce the README within noise: collider within 5 cm of the laser on about 88% (TSDF), splat 0.3%, splat median error about +54 cm. This is the baseline every later bar compares to.
- [ ] **Step 8: Same scene, solved poses:** `bash recon.sh /content/cap/da_sfm da_sfm` from the raw images with no given poses. Expect 44 of 44 registered, and after `colmap model_aligner` to ETH3D's poses (scoring only; scale and gravity are item 3), median centre error at most 3 cm (earlier run: 2.3 cm) and `frame_check` passing.
- [ ] **Step 9: Commit** `poses.sh`, `frame_check.py`, `recon.sh`, and the two `checks.json` copied into `docs/evidence/recon/`.

### Task 2: Critic gate on the prior method

- [ ] **Step 1:** Send an Opus subagent at max effort Tasks 3 to 5 of this plan, `docs/research/critic_grut_result.md`, `critic_tsdf_collider.md` and the Task 1 `checks.json`. Ask: is "PatchMatch first, prior only where empty" the right fusion; is per-image median-ratio scaling enough or is scale plus shift needed; are the bars below the right ones. Save its answer as `docs/research/critic_depth_prior.md` and fold its fixes into Tasks 3 to 5 before starting them.

### Task 3: Prior depth and normals, scaled to PatchMatch

**Files:**
- Create: `sim/sunny-scene-recon/colab/prior_depth.py`

**Interfaces:**
- Consumes: `CAPTURE/sparse/0`, `CAPTURE/images`, PatchMatch geometric depth maps (`dense/stereo/depth_maps/*.geometric.bin`, read with `colmap_depth.read_array`).
- Produces: `python prior_depth.py CAPTURE PM_DEPTH_DIR OUT` writes `OUT/{stem}.npz` with `z` (float32 metres, camera z-depth at the image's resolution, already scaled), `normal` (float32 HxWx3, OpenCV camera frame, unit), `scale` (float), `n_support` (int, pixels used for the fit), `scale_source` (`"patchmatch"`, `"sfm"` or `"metric"`), and `OUT/summary.json` with the per-image scale list and its coefficient of variation.
- Produces: `fit_scale(z_prior: np.ndarray, z_ref: np.ndarray) -> tuple[float, int]` returning the median of `z_ref / z_prior` over pixels where both are positive, and the count.

- [ ] **Step 1: Self-check in `__main__`:** `z_true` a random plane scene, `z_prior = z_true / 2.5`, `z_ref = z_true` on 30% of pixels with 5% of those replaced by outliers; assert `fit_scale` within 1% of 2.5. With `z_ref` all zero, assert the image falls back to SfM points, and with none, to `scale = 1.0, scale_source = "metric"`.
- [ ] **Step 2: Run `python prior_depth.py`**, expect failure.
- [ ] **Step 3: Implement.** MoGe-2 `moge-2-vitl-normal` per image (its `depth` and `normal` outputs), `fit_scale` against PatchMatch when at least 5% of pixels are valid, else against SfM points projected into the view.
- [ ] **Step 4: Run `python prior_depth.py`**, expect `ok`.
- [ ] **Step 5: Run on Colab** for `da_base` (44 images). Bars: median per-image residual `|s z_prior - z_pm| / z_pm` at most 5%; coefficient of variation of `scale` at most 10% (MoGe-2 is metric, so scales should cluster near one value; a wide spread is Review Focus 1). Also run `depth_check.py` on the scaled prior against the laser depth and report the share within 5 cm next to PatchMatch's 66%.
- [ ] **Step 6: Commit** `prior_depth.py` and `summary.json` into `docs/evidence/recon/`.

### Task 4: Prior-filled TSDF collider

**Files:**
- Create: `sim/sunny-scene-recon/colab/fuse_depth.py`
- Modify: `sim/sunny-scene-recon/colab/recon.sh` (stage `fuse` before `tsdf`; `tsdf` reads the fused folder)

**Interfaces:**
- Consumes: `prior_depth.py` output (Task 3), PatchMatch depth maps.
- Produces: `python fuse_depth.py CAPTURE PM_DEPTH_DIR PRIOR_DIR OUT` writes a `tsdf_mesh.py` capture folder (`OUT/images/*.png`, `OUT/depth/*.png` uint16 mm, `OUT/sparse/0`, `OUT/test.txt`) plus `OUT/source/*.png` uint8: 1 PatchMatch, 2 prior, 0 none, and `OUT/source.json` with the share of each over all pixels.
- Produces: `fuse(z_pm, z_prior, normal, ray_dir) -> tuple[np.ndarray, np.ndarray]` returning (fused z, source mask). Rule: PatchMatch wherever it is valid (measured wins, also when it disagrees with the prior); prior only where PatchMatch is empty and `|normal · ray_dir| >= 0.15` (drops grazing pixels, which are flying points at depth edges).

- [ ] **Step 1: Self-check in `__main__`:** PatchMatch valid on the left half, prior everywhere; assert left half is source 1 with PatchMatch values even where the prior differs by 50%, right half source 2; a pixel with normal perpendicular to its ray is source 0.
- [ ] **Step 2: Run `python fuse_depth.py`**, expect failure.
- [ ] **Step 3: Implement `fuse` and the folder writer** (folder layout as `da_tsdf.sh` writes it).
- [ ] **Step 4: Run `python fuse_depth.py`**, expect `ok`.
- [ ] **Step 5: Three arms on Colab, same poses, 2 cm TSDF:** A PatchMatch only (Task 1 baseline), B prior only, C fused. On `da_base` score ETH3D F1, `splat_vs_collider.py` laser shares and the no-surface share. On the warehouse capture (`/robot/walk/full_warehouse`, exact poses) score `score_robot.py` and `collider_audit.py` per-obstacle recall. Then the three-robot hand-off job on arm C (RUNSHEET step 4 command with `da_world.usda` pointing at the C collider).
  Bars for C: F1 at 5 cm at least 0.81; laser within 5 cm at least 85%; no-surface share at most 5%; warehouse free IoU at least 0.9, false free at most 0.01, no obstacle over 0.1 m² under 50% recall; hand-off job all three arrive with no fall in `traj_check.py`. Report `source.json` (Review Focus 2).
- [ ] **Step 6: Critic gate** on the arm table (Opus, max effort); save as `docs/research/critic_depth_prior.md` section 2.
- [ ] **Step 7: Commit** `fuse_depth.py`, the `recon.sh` change and the arm table into `docs/evidence/recon/`.

### Task 5: Depth and normal loss in 3DGRUT

3DGRUT has no depth loss (`Trainer.get_losses` sums L1, SSIM, opacity and scale only). The 3DGUT tracer's backward does take a gradient on `ray_hit_distance`, so a loss on `pred_dist` reaches the Gaussians. `pred_normals` is a constant placeholder in 3DGUT, so normals are taken from the rendered depth.

**Files:**
- Create: `sim/sunny-scene-recon/colab/grut_prior_train.py`
- Modify: `sim/sunny-scene-recon/colab/recon.sh` (stage `grut` calls it when `PRIOR=1`)

**Interfaces:**
- Consumes: Task 4's fused folder (`OUT/depth/*.png`, the same depth the collider is built from).
- Produces: `python grut_prior_train.py PRIOR_DIR LAMBDA_DEPTH LAMBDA_NORMAL START_STEP <train.py hydra args>` (3dgrut venv, repo root). It wraps `Trainer.get_losses` at import time (no fork of 3DGRUT), then calls `train.py`'s main with the remaining args.
- Produces: `depth_loss(pred_dist, opacity, d_ray, valid) -> torch.Tensor`, the mean of `|pred_dist / opacity - d_ray| / d_ray` over `valid & (opacity > 0.5)`, where `d_ray` is the fused z-depth turned into ray distance (`z * |K⁻¹ [u, v, 1]|`).
- Produces: `normals_from_depth(dist, ray_dirs_cam) -> torch.Tensor` (HxWx3, unit, camera frame): back-project, cross product of the x and y finite differences.
- Produces: `normal_loss(n_render, n_prior, valid) -> torch.Tensor`, the mean of `1 - |n_render · n_prior|` over valid interior pixels.

- [ ] **Step 1: Self-checks in `__main__` (CPU torch):** `normals_from_depth` on a rendered tilted plane returns that plane's normal within 1°; `depth_loss` is 0 when `pred_dist = opacity * d_ray` and 0.1 when 10% long.
- [ ] **Step 2: Run `python grut_prior_train.py`**, expect failure.
- [ ] **Step 3: Implement.** Find the frame index in the batch from `threedgrut/datasets/dataset_colmap.py` to look up the right prior; load all priors at start, resized to the training resolution. Losses switch on at `START_STEP` (default 1000).
- [ ] **Step 4: Run the self-checks**, expect `ok`.
- [ ] **Step 5: Gradient check on Colab:** one batch, `LAMBDA_DEPTH=1`, all other losses off, `backward()`; assert the Gaussian position gradient is non-zero. If it is zero, stop and report: the kernel ignores the distance gradient and this task needs a different readout.
- [ ] **Step 6: Train on `da_base`**, 30k steps, two arms: `LAMBDA_DEPTH` 0.05 and 0.2, `LAMBDA_NORMAL` 0.05. Bars against the Task 1 baseline: splat within 5 cm of the laser on at least 50% of disagreeing pixels (0.3%); splat median error at most 5 cm (+54 cm); splat and collider over 10 cm apart on at most 20% of opaque pixels (69%); held-out PSNR at least 22.0 (23.0). On the warehouse, the better arm: floor median rendered over true depth at most 1.05 (2.1) with no `floor_clip.py`.
- [ ] **Step 7: Critic gate** on the result (Opus, max effort), section 3 of `critic_depth_prior.md`. If no arm meets the bars, the hybrid stays as is and the report says so.
- [ ] **Step 8: Commit** `grut_prior_train.py`, the `recon.sh` change and the result table.

### Task 6: Full run and write-up

- [ ] **Step 1:** `bash recon.sh` with `PRIOR=1` end to end on `da_sfm` (solved poses) so items 1 and 2 are tested together, and export the hybrid USDZ (`pack`).
- [ ] **Step 2:** Add a results paragraph and table to `sim/sunny-scene-recon/README.md` (baseline vs fused collider vs prior-trained splat, the bars, what failed), and the new stages to its pipeline block.
- [ ] **Step 3: Commit** the README and evidence together.

## Compute

About 6 L4 hours: PatchMatch on both scenes (about 1.5 h), MoGe-2 on 284 images (under 15 min), five 3DGRUT trainings at about 48 min (baseline, two `delivery_area` arms, one warehouse arm, the Task 6 run), plus robot walks. Keep `pull_results.sh` running on the Mac during each session.

## Out of scope here

Scale and gravity (item 3; Task 1 aligns to ETH3D only for scoring), capture protocol (4), packaging for MuJoCo (5), trust maps (6). Task 4's source mask is the first input item 6 will need.
