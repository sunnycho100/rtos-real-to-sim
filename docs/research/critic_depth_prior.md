# Critic: depth prior method (11-26 plan Tasks 3 to 5)

## 1. Before Task 3 (2026-12-08)

Read: the plan (Tasks 3 to 5, Review Focus), `critic_grut_result.md`, `critic_tsdf_collider.md`, the README results, `splat_real2sim_papers_2026-12-08.md`, `architecture-v2.md` sections 4.1 and 6, `fill_cracks.py`, `tsdf_mesh.py`, `splat_vs_collider.py`, `chtc/da_v0.sh`, the recon and R&D cards. Checked upstream today: 3DGRUT `threedgrut/trainer.py`, `threedgrut/render.py` and `configs/` on main; MoGe `moge/model/v2.py` and `moge/scripts/infer.py` on main; the result tables of DN-Splatter, 2DGS and FSGS.

### Verdict

- **Collider (Tasks 3 and 4): right priority, wrong mechanism.** A per-pixel switch inside each view, one global scale per image and a uniform-weight TSDF do not make measured depth win in 3D. A prior pixel in one view can carve or shift a surface PatchMatch measured in another view, and every PatchMatch-to-prior seam becomes a step of a few percent of depth, which is the crack size that dropped the H1s. Fix: anchor the prior locally to measured depth, fill only where no measured surface lies along the ray, and add prior triangles to the PatchMatch mesh instead of re-fusing over it.
- **Scale (Task 3): median ratio is the right base, the bars test the wrong thing.** Spread of scale across views is absorbed by aligning each image. Ghost surfaces come from shape error inside an image, at seams and deep in holes. Test fill error on hidden pixels and cross-view consistency instead.
- **Splat (Task 5): the readout trained is the readout scored**, on the same 38 training views, so the agreement bars are partly met by construction. Expected depth over opacity is dominated by small far weights. Measure median depth and try a dense PatchMatch init before writing the loss wrapper. There is also a held-out leak: the depth target comes from PatchMatch run on all 44 photos.
- **Cycle goal: the plan does not aim at LPIPS**, and its PSNR bar allows a 1 dB loss. Also, **0.36 is a VGG LPIPS**: 3DGRUT's `Trainer.init_metrics` and `render.py` both build `LearnedPerceptualImagePatchSimilarity(net_type="vgg", normalize=True)`. The sealed bar is AlexNet. The real starting point is unmeasured; my estimate is 0.25 to 0.31.

### A. Fusion rule

What the rule gets right: measured depth beats a monocular prior wherever it exists (TSDF within 5 cm of the laser on 88% of rays; a monocular model after one scale per image is typically 2 to 6% of depth off, my estimate, which is 6 to 36 cm at 3 to 6 m), and dropping grazing pixels is sensible.

What goes wrong:

1. **Measured does not win in 3D.** Open3D's legacy `ScalableTSDFVolume` gives every observation weight 1. Where view A has PatchMatch on a patch and view B has a prior fill on the same patch, the TSDF averages them. A fill more than the 8 cm band too deep writes free space (+1) on A's surface voxels: two such views against three PatchMatch views pull that surface about 5 cm towards the wrong depth, and with more prior views than PatchMatch views it disappears. So the rule can lower the 88% and open holes in surfaces PatchMatch already had.
2. **Seams.** One scale per image leaves the prior's local error at every boundary between source 1 and source 2: 6 to 18 cm at 3 m. On a floor that is a ledge or a crack in each view, and across views a smeared floor or two floors when the step exceeds the band. The pixels at the edge of a PatchMatch region are also its least reliable ones.
3. **The grazing test uses the wrong normal.** MoGe-2's `normal` comes from a separate head (`v2.py`) and gives the normal of the real surface at that pixel. Flying pixels at depth edges live in the depth map, where the head's normal is not grazing, so `|n · ray| >= 0.15` will not remove them. MoGe's own mesh export removes them with `utils3d.np.depth_map_edge(depth, rtol=0.01)`. Use that, or normals from the prior depth's finite differences.
4. **"Measured wins, also when it disagrees" is unsafe on mirrors, glass and glossy floors.** PatchMatch is multi-view consistent on a mirrored scene, so it can be valid and wrong: below the floor or behind the glass. The rule carries the reflection into the collider (a carved floor) and into Task 5's depth target, which would defeat the plan's own claim that the prior fixes the warehouse's 2.1x floor. Whether PatchMatch does this on the warehouse floor is not measured (`pm_walk` is not in the README).
5. **Sky: low risk.** MoGe-2 returns `inf` outside its mask, and `tsdf_mesh.py` drops depth beyond 12 m. Write 0, not a clipped value, for `inf` in the uint16 PNGs.
6. **Far background:** monocular error grows with distance; 5% at 10 m is a 50 cm ghost wall that no robot touches. Cap prior pixels at about 8 m.
7. **Thin structures** stay missing. PatchMatch drops them, MoGe-2 infers at about 1000 px wide (3600 tokens of 14 px; a 3 cm pole at 5 m is about 3 px there), the edge filter trims the rest, and carving by neighbouring views erodes what is left. The recall bar cannot see it: it counts only obstacles over 0.1 m2.
8. **The 30% no-surface share is partly range.** `tsdf_mesh.py` integrates with `depth_trunc` 12 m, so laser rays beyond 12 m have no TSDF surface by construction, and the prior is cut the same way. Split the 30% by laser depth before putting a bar on it.

Alternatives:

| Option | Measured surfaces | Seams | Large holes | Verdict |
|---|---|---|---|---|
| Plan: per-pixel switch, one TSDF | Not protected (uniform weights) | Steps | Filled, unanchored | Weakest |
| Confidence-weighted TSDF of both, PatchMatch weight 4 to 16 times the prior | Mostly protected; PatchMatch rays also carve prior ghosts in front | Averaged inside the band, steps beyond it | Filled | Principled. Legacy Open3D has no per-pixel weight; integrating each PatchMatch-only map K times emulates it |
| Prior as a separate low-weight pass | Same | Same | Same | Same thing |
| Screened Poisson with prior points | No free-space carving; prior errors become surface | Smooth | Blobs | Not as the primary (warehouse floor lost; 79% against 88%) |
| `fill_cracks.py` today: TSDF plus Poisson triangles 3 cm to 0.5 m away | Exactly kept | None on the TSDF | Not beyond 0.5 m; interpolated, not observed | Good for cracks. v0 is predicted to pass the floor bars (card 20261208-02) |
| Recommended, below | Exactly kept | Continuous by construction | Filled by an anchored prior | Use |

Recommended fusion, small and built from existing pieces:

1. PatchMatch-only TSDF mesh `M_pm` (Task 1's `tsdf` stage, unchanged).
2. Per view, anchors `z_ref`: PatchMatch depth eroded by 2 px, then the raycast depth of `M_pm` where PatchMatch is empty (cross-view measured; `RaycastingScene` as in `splat_vs_collider.py`).
3. Global scale `s0` = median of `z_ref / z_prior` over anchors with finite prior. Conflicts: anchors deeper than `s0 z_prior` by more than max(10 cm, 10%). Drop conflicts from the anchors.
4. Local scale: `log(z_ref / z_prior)` at anchors, interpolated into holes on a 1/8 grid by inverse-distance weights of the 16 nearest anchors in (u, v, log z_prior), so it does not cross depth edges (`cv2.inpaint` on the log ratio is the lazier version that does). Clamp to log s0 plus or minus 0.15, upsample.
5. Fill: `z_ref` where an anchor exists; else the locally scaled prior where MoGe's mask holds, off `depth_map_edge`, depth-derived `|n · ray| >= 0.15`, and z at most 8 m; else 0. In conflict regions use the prior only where its normal is within 25 degrees of up in the levelled frame (glossy floor); elsewhere keep PatchMatch and count it.
6. TSDF of the filled maps gives `M_fill`. Collider = `fill_cracks.py M_pm M_fill` (prior triangles only where over 3 cm from `M_pm`), then the existing Poisson crack pass. PatchMatch accuracy cannot regress, and each triangle's source is known from its index.

Source codes: 1 PatchMatch, 2 cross-view PatchMatch (raycast), 3 prior over a conflict, 4 prior fill, 0 none.

### B. Scale

**Which output.** Use MoGe-2's `depth` (z of its metric points) from `infer(image, fov_x=...)`, with `fov_x` from the COLMAP PINHOLE fx, as the WS30 probe did. In `v2.py` the network predicts an affine-invariant point map, recovers focal and z-shift from it (shift only, when `fov_x` is given), then multiplies by one metric scale from the CLS-token head. With the true focal the shift is solved right; with an estimated focal, its error becomes a wrong shift, which bends planes and gives a depth-dependent scale error that no ratio fixes. So the unknown left after `infer` is one scale plus shape error, not an affine pair. MoGe also puts the principal point at the image centre: check `|cx - w/2|` and `|cy - h/2|` are under 1% of the width, or crop. Treat `inf` as invalid: `fit_scale` as written ("both positive") counts `inf` and adds zeros to the median. Add an `inf` case to its self-check.

**How to align.**
- Scale only, as the median of log ratios, is the right base for a metric model. The metric head then only matters for images with no support, and as a diagnostic.
- Do not add a shift in z: z + c maps planes to curved surfaces. If a shift is needed, fit it in inverse depth (1/z' = a/z + b), which maps planes to planes. Keep that fit as a diagnostic: if it cuts the median residual by over 20%, the shift recovery is off (wrong `fov_x` or principal point).
- A per-image low-order warp (polynomial in u, v) fits a global bend but does not make the fill meet PatchMatch at the seam. The anchored local scale (A, step 4) does both and contains the global scale.
- DN-Splatter aligns monocular depth with a per-image scale and shift fitted to SfM points, but for a loss, where seams do not matter.

**Spread across 44 views.** On ETH3D poses the frame is metric, so scales should cluster with a CV of a few percent. The only in-house number: on WS30, `moge-2-vitl-normal` needed scales of 0.88 to 0.93 over six frames from two cameras (CV about 2%, a 9% bias), with a floor error of 0.8 to 1.5 cm after one scale. Signs of trouble:
- one image off the median of its capture neighbours by over 15% (a low-support fit: Review Focus 1's close textureless wall);
- `n_support` under 5%, or all support in one depth band;
- within-image IQR of `log(z_ref / z_prior)` over 0.10 (shape error, global scale not enough);
- a slope of log ratio against log depth beyond 0.05 (depth compression).

A wide CV across views is not itself a ghost risk; shape error within an image is. On `da_sfm` the frame is not metric, so the fallback `scale = 1.0, "metric"` is wrong there: fall back to the median of the other images' scales. The median scale on `da_sfm`, compared with `model_aligner`'s scale, is a free first data point for item 3.

### C. Depth loss in 3DGRUT

**The readout.** `pred_dist / opacity` is the opacity-weighted expected depth, and the only cheap differentiable depth the 3DGUT kernel exposes. Its weakness is the tail: a weight of 0.02 on a Gaussian 30 m behind the surface moves it by about 0.6 m. That fits +54 cm better than centre bias, which is a few cm for Gaussians a few cm across (and `hitT` is the peak response along the ray, which lies on the plane of a flat Gaussian). 2DGS fuses median depth for this reason: expected depth is more sensitive to outliers. One hypothesis worth a check: MCMC's L1 on opacity (`lambda_opacity` 0.01 in `base_mcmc.yaml`) favours several semi-transparent Gaussians per surface over one opaque one, which spreads weight along the ray.

- **Median depth** (accumulated opacity crosses 0.5) is the right readout for the collider question and for a robot occluded by the splat. Training on it needs a kernel change, but `critic_tsdf_collider.md` action 3 (a brute-force torch probe, 2k pixels in 5 views) gives it for scoring. Still open; run it first. If median depth is already within 5 cm on most PatchMatch-backed pixels, the +54 cm is a readout tail, the loss only needs to remove the tail, and the agreement metric should report both readouts.
- **First hit** (opacity crosses 0.1 to 0.3) is the safer "do not walk into what you see" readout but noisier. Report it beside the median; do not train on it.
- **Training on expected depth is fine** if the score does not use the same readout on the same views: score with the median probe, and on held-out views too.

**What the loss as written does.** Its gradient lowers weights behind the target and raises those in front, so it attacks the tail. It cannot tell a surface from a near floater plus a far background that average to the target, and that degenerate case scores as agreement in `splat_vs_collider.py`, which uses the same readout on the same 38 views.

- **Gradient check (Step 5) must test sign, not only non-zero.** Shift every Gaussian 1 cm along one view's z and compare the loss change with gradient times shift. A non-zero position gradient can arrive through the weights alone, which reweights Gaussians without moving them.
- **Supervise depth only where measured** (sources 1 and 2). Prior fills are several percent off and will fight the photometric loss; give them the normal loss only. DN-Splatter's own rows agree: sensor depth helps, monocular depth is neutral.

**Normal from rendered depth: sound, with conditions.** Supervising normals derived from rendered depth moves Gaussian positions, which 3DGUT needs because `pred_normals` is a placeholder (VCR-GauS's depth-normal term and 2DGS's normal consistency do the same; VCR-GauS not re-read today). Conditions:
- compute it on a 2x downsampled depth; 1 px differences at 5 m and 2069 px turn mm noise into tens of degrees;
- mask fused-depth edges (`depth_map_edge`, dilated 1 px) and opacity under 0.9;
- apply it only where the depth residual is already small; on a two-layer pixel the depth normal means nothing;
- it will round thin structures (see the thin-structure check in E).

**Expected appearance cost.** Known results:
- DN-Splatter, MuSHRoom, sensor depth: PSNR 24.44 to 24.77 and LPIPS 0.139 to 0.124 (within-sequence split); 21.33 to 21.95 and 0.224 to 0.185 (different-trajectory split). Monocular depth: PSNR 24.44 to 24.48.
- 2DGS against 3DGS, Mip-NeRF 360 outdoor, full view sets: PSNR 24.64 to 24.34, LPIPS 0.234 to 0.246.
- FSGS, 24 views of Mip-NeRF 360 at 1/8 resolution: 3DGS LPIPS 0.317, FSGS 0.220, but with unpooling and pseudo-views; its depth term alone (LLFF, 3 views) adds 1.19 dB and removes 0.014 LPIPS.

My prediction at 38 views with mostly measured depth: `LAMBDA_DEPTH` 0.05, PSNR minus 0.3 to plus 0.4 dB, LPIPS (AlexNet) minus 0.015 to plus 0.01; 0.2, PSNR minus 0.6 to plus 0.3 dB, LPIPS minus 0.01 to plus 0.02. Normal loss 0.05: 0 to minus 0.2 dB. Agreement share on training views from 0.69 to 0.20 to 0.45; higher on held-out views.

### D. Is the plan aimed at the cycle goal?

No. Tasks 3 to 5 target geometry; Task 5 can at best hold LPIPS.

**Step zero, no new training:**
1. Re-score with the sealed scorer. AlexNet LPIPS on the same images is usually lower than VGG. My estimate for this model is 0.25 to 0.31 (unverified; a search snippet from a 2026 3DGS re-implementation paper puts VGG about 0.04 to 0.06 above AlexNet at AlexNet 0.11 to 0.16 on Mip-NeRF 360). The v0 card's `lpips_alex` gives the number; the R2 and v0 cards' predicted 0.36 will likely miss low.
2. Training-view LPIPS from the same checkpoint. Within about 0.05 of held-out means capacity-bound; far below means generalization-bound.
3. Affine colour-corrected PSNR on the six held-out views (`render.py` already computes a `color_correct_affine` variant). SSIM 0.89 at PSNR 23.0 is consistent with a photometric offset, since PSNR is far more sensitive to a global colour shift.
4. Held-out coverage (`grut_heldout.py`): black uncovered regions bound what 38 photos allow.
5. Fix the evaluation resolution at 2069 px. "At training resolution" rewards training lower: FSGS's table has 3DGS LPIPS 0.317 at 1/8 resolution and 0.401 at 1/4.

**Levers, ranked by expected gain per L4 hour** (sealed AlexNet LPIPS; B is the step-zero number, likely about 0.27):
1. **Gaussian cap 1M to 3M** at 2069 px (`strategy.add.max_n_gaussians=3000000`; 2M if memory is short, unverified on 24 GB). MCMC always fills its cap, and 1M primitives for 2.85 MP photos of a textured courtyard blur fine texture, which LPIPS punishes most. About 1.5 to 2.5 h. Predicted B minus 0.02 to 0.05.
2. **PPISP** (`post_processing.method=ppisp` with its controller: exposure, colour, vignetting, response). Move it first if step zero item 3 shows over 1 dB; skip it under 0.5 dB. About 1 h. Predicted B minus 0 to 0.03. Check that held-out views take their correction from the controller, not the held-out photo, and that the NuRec export carries it (`export_usd.export_post_processing`).
3. **Dense init** from PatchMatch fused points of the 38 training views (`initialization=fused_point_cloud`, voxel-downsampled under the cap; loader format unverified). One run, plus a 38-view PatchMatch that Task 5 needs anyway. Predicted B minus 0 to 0.02 (MCMC is fairly robust to init), but it should shrink the depth tail, so run `splat_vs_collider.py` on it too.

Not ranked: training resolution (only after the cap rises, and only with the fixed evaluation resolution); more steps (under 0.01); anti-aliasing (train and evaluation resolutions match, so near 0); Neural Harmonic Textures (possibly large natively, but the NuRec export appears to distil to SH, so R2's Isaac path must be checked first). The depth loss: minus 0.015 to plus 0.015.

With B near 0.27 the three levers predict roughly 0.19 to 0.25: reachable, but not from the depth work. R2 stays independent: it decides whether the Isaac side-by-side looks worse than the native number.

### E. Bars

**Task 3**
- Residual at most 5% (in-sample fit): replace with fill error on hidden pixels. Hide 10% of PatchMatch-valid pixels per image in 64 and 256 px blocks, fill from the rest: median relative error at most 2%, and at most 3 cm within 30 px of an anchor. Report global against local scale. Why: the prior's job is to fill where PatchMatch is not, and 5% at 4 m is 20 cm.
- Add seam step: median at most 1 cm on the first ring of filled pixels.
- CV at most 10%: report only. Gate instead on cross-view consistency: prior-filled pixels reprojected into the three nearest views with source 1 or 2 depth, median disagreement at most 2% and p90 at most 6%. This measures Review Focus 1's ghost surface directly.
- Laser check: within 5 and 10 cm of the laser on PatchMatch-empty pixels, by depth band (0 to 3, 3 to 6, 6 to 8 m). Proposed gate: within 10 cm on at least 60% under 6 m.

**Task 4**
- F1 at 5 cm at least 0.81: keep.
- Laser within 5 cm at least 85%: split by source. With the README's 30% and 88%, closing holes to 5% keeps a pooled 85% only if the fills are within 5 cm on about 77% of their rays, which a monocular fill will not reach at 3 to 8 m. Pooled, this bar and the no-surface bar contradict each other. Gate sources 1 and 2 at 0.86 (unchanged by construction) and prior hits within 10 cm at 0.6.
- No-surface at most 5% of all pixels: replace with the sealed twin floor metrics (floor holes at most 0.05 over free floor, max crack at most 3 cm) plus no surface on at most 10% of laser rays under 8 m.
- Add arm D, the v0 collider (TSDF plus `fill_cracks.py`), and decide C against D, not A. On delivery_area the prior can mostly show non-regression; its value has to show on the warehouse.
- Warehouse: keep free IoU, false free and obstacle recall. Add no wrongly blocked blob over 0.1 m2 (prior ghosts), floor median error at most 1 cm (reflections) and recall on rack uprights (thin structures).
- Hand-off job: keep; report the Go2 apart, it stalled on v0 too.

**Task 5**
- Within 5 cm on 50% of disagreeing pixels: replace. It is conditional on a set the training shrinks. Use the share within 5 cm of the laser over all opaque laser pixels: at least 0.5 on training views, 0.35 on held-out views.
- Median error at most 5 cm: use median absolute error, since signed errors cancel. At most 5 cm on training views and 10 cm held-out, read with the median probe.
- Agreement at most 20%: keep (architecture bar); also report held-out views and both readouts.
- Held-out PSNR at least 22.0: replace with sealed LPIPS at 2069 px no worse than baseline plus the larger of 0.01 and the run-to-run noise, and PSNR no worse than baseline minus 0.3 dB. The noise comes free: `da_v0` and R3's `da_base` train the same recipe twice.
- Warehouse floor ratio at most 1.05: keep, read beside Task 4's conflict share.

### F. Fixes to fold in before Task 3

Task 3
1. MoGe-2 with `fov_x` from COLMAP fx, `use_fp16=False` as in the WS30 probe, the principal-point check, `depth` plus `mask`; `inf` invalid in `fit_scale` and in its self-check.
2. Anchors: PatchMatch eroded 2 px plus the raycast of the PatchMatch TSDF mesh. Global log-median scale, conflict test, anchored local log scale (1/8 grid, clamp 0.15). Store `s0`, the scale map and distance to the nearest anchor in the npz.
3. Low-support fallback: median of the other images' scales; never 1.0 unless the frame is metric.
4. The Task 3 bars from E; CV reported, not gated.

Task 4
5. Edge and grazing filter from the prior depth (`depth_map_edge`, rtol 0.01 to 0.03; depth-derived normals for the 0.15 test); prior capped at 8 m.
6. Fill only where no measured surface lies along the ray (A, step 2). Collider = `fill_cracks.py M_pm M_fill`, then Poisson cracks. `recon.sh` order: `patchmatch`, `tsdf` (PatchMatch only), `prior`, `fuse`, `tsdf_fill`, `union`.
7. Conflict class with the up rule for floors; report its share on both scenes.
8. Arm D (v0); per-source laser shares from raycast primitive ids; no-surface split by laser depth; the thin-structure and ghost-blob checks on the warehouse.

Task 5
9. PatchMatch on the 38 training views only, for the depth target and the init. Today's PatchMatch uses all 44, so held-out photos shape the splat's target.
10. Median-depth probe on the existing checkpoint first. Then arm 0, no trainer code: the dense fused-point init. Write `grut_prior_train.py` only if arm 0 misses the agreement bar.
11. Depth loss on sources 1 and 2 only; normal loss on all valid pixels, from a 2x downsampled depth, edge and opacity masked. Pair priors to batch frames by image name and assert the camera centre matches.
12. Gradient check with a finite-difference sign test.
13. Resample fused depth to 2069 px by nearest neighbour through both intrinsics, never bilinear, which invents depths across edges.
14. Score held-out views and both readouts; the LPIPS non-regression bar with measured noise.

Cycle goal (R5)
15. Step zero, then levers 1 to 3 from D, before or beside Task 5. Correct `architecture-v2.md` risk 2 and the R2 and v0 predictions: 0.36 is VGG.

Optional, only if Task 3 shows within-image IQR over 0.10: DA3 Metric-Large (Apache-2.0) as a second prior, dropping fills where the two disagree by over 5%.

Unverified here: the AlexNet number (estimate only); MoGe-2's accuracy on delivery_area; whether PatchMatch reconstructs the warehouse floor's reflection; 3DGUT memory at 3M Gaussians on 24 GB; whether PPISP and NHT survive the NuRec export.

Sources: github.com/nv-tlabs/3dgrut (`threedgrut/trainer.py`, `threedgrut/render.py`, `configs/base_gs.yaml`, `configs/base_mcmc.yaml`, `configs/strategy/mcmc.yaml`, `configs/initialization/`); github.com/microsoft/MoGe (`moge/model/v2.py`, `moge/scripts/infer.py`); DN-Splatter arXiv 2403.17822 (Tables 3 and 7, section 4.1); 2DGS arXiv 2403.17888 (Table 4, section 6.3); FSGS arXiv 2312.00451 (Tables 2 and 4); `experiments/rnd/20261208-01-ws30-lift-route/metrics.json`.

## 2. After R5 cap 3M (2026-12-08)

**1. LPIPS 0.245 to 0.201: probably real, not yet claimable.** Seed noise on paired held-out LPIPS is usually a few thousandths (my estimate, unmeasured); 0.044 is about ten times that. The leak (SfM init from all 44 photos) inflates both arms equally; it explains the gap only if extra capacity memorises held-out init points, which MCMC relocation makes unlikely. PSNR down 0.15 dB with SSIM up is the sharper-texture trade. Before claiming 0.20: a second cap 3M seed, `da_base` as the v0 replicate, all 6 views improving, the delta over three times the replicate spread, and the final Gaussian count.

**2. The offset drop is mostly the readout tail, not geometry.** With 3M Gaussians surfaces saturate opacity sooner, so far low-weight Gaussians lose weight in `pred_dist / opacity` (section 1 C's tail). Within 5 cm moved only 0.063 to 0.087 and disagreement 0.90 to 0.86, so 91% of rays are still off by more than 5 cm; a signed median of +0.10 m can be cancellation. Less translucency helps rendering, not contact. The collider sits at 0.88 within 5 cm; report median absolute error and the median-depth probe before using "toward the collider".

**3. Rank.** (1) Second cap 3M seed: the 0.20 claim and the 0.10 m offset both rest on one run. (2) Cap 3M plus the MoGe prior, only if card 06 meets its offset rule at LPIPS cost of 0.01 or less; predicted LPIPS 0.20 to 0.22, within 5 cm 0.15 to 0.35. (3) Cap 5M: predicted LPIPS minus 0 to 0.015, PSNR likely lower again with 38 views, and memory unverified; compare training and held-out LPIPS first.

The card's unchanged-offset prediction missed outside its range; my D lever (minus 0.02 to 0.05) landed at its edge.

## 3. Before card 17, R&D's multi-view term on 3DGRUT (2026-12-08)

**1. Surface.** PGSR alpha-blends its plane too, so pred_dist / opacity is the faithful form; the difference is the primitive. R&D's gain came from 2DGS with distortion, normal and MoGe losses that pack ray weight onto one surface. With density detached the term can still move expected depth by pulling tail Gaussians forward or shrinking them, without concentrating weight, and the scorer reads the same expected depth, so card 17 trains on the readout it is scored on. Report a sharp-depth readout beside it (re-render with density sharpened about 20 times for a first-hit depth).

**2. Port.** Faithful only if the tracer calls get_density() (it does: threedgut_tracer/tracer.py) and gradients reach positions through pred_dist. Features get no gradient from this term. The finite-difference normals open a gradient channel R&D never had: detach them.

**3. Smoke must show:** on one step the term alone gives zero density gradient and non-zero position gradient; the second render's depth matches the training render within 0.001 m; valid share at least 0.5, gated share 0.3 to 0.9, phi median under 1.5 px, NCC mean over 0.2, photo pixels near 8192, neighbour fallbacks at most 2; seconds per step before and after, scaled by Gaussian count.

**4. Baseline.** R&D's 0.29 to 0.52 was on top of the MoGe prior; rebase on card 13 if it passes. Decision: noise N from card 12 floored at 0.02 (within 5 cm) and 0.003 (LPIPS); keep if within 5 cm rises by at least max(0.10, 2N), median absolute offset and the over-10 cm share fall, the sharp-depth gap does not grow, LPIPS rises by no more than max(0.01, 2N), PSNR within 0.3 dB; depth passes but LPIPS fails: geometry arm only; drop under 0.05. If cards 13 and 17 both pass, test the combination.

After card 13: the prior moved geometry (within 5 cm 0.2517, offset 0.0237 m) but cost appearance (LPIPS 0.2458, 5 of 6 views worse), so it is the geometry arm only and card 17 stays on card 07. Card 18's hand compositing failed its gate, so the sharp-depth check waits for a readout from the renderer itself.

After card 17: the smoke gate was right. On the converged cap-3M splat only about a sixth of pixels agree across views (gated 0.16, phi 5.9 px), while the collider passes (phi 0.0014 px). The full run, started as a disclosed deviation, diverged within about 2000 steps of the term (gated 0.001, phi 426 px) and died on a CUDA error before scoring. Dropped on 3DGRUT; a retry needs depth that agrees across views first.
