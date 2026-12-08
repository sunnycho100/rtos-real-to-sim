# Feed-forward pose estimators: published ETH3D numbers and what to try

Scout, 2026-12-08. For recon (poses for the twin) and rnd (alternatives list). Every number is read from the cited table; licenses are copied from `docs/research/splat_real2sim_papers_2026-12-08.md` (verified there, not re-opened by me).

## Published pose accuracy (AUC3 / AUC30, higher is better)

Source: Depth Anything 3 paper, arXiv 2511.10647, Table 2 (read from the arXiv HTML page; first 100000 characters only).

| Method | Params | ETH3D | ScanNet++ | HiRoom | 7Scenes | DTU |
|---|---|---|---|---|---|---|
| MapAnything | 0.56B | 19.2 / 77.4 | 20.2 / 84.1 | 17.9 / 82.8 | 12.6 / 79.7 | 6.5 / 72.7 |
| VGGT | 1.19B | 26.3 / 80.8 | 62.6 / 95.1 | 49.1 / 88.0 | 23.9 / 85.0 | 79.2 / 99.8 |
| Pi3 | 0.96B | 35.2 / 87.3 | 50.7 / 92.1 | 67.0 / 94.8 | 25.5 / 86.3 | 62.5 / 94.9 |
| DA3-Giant | 1.10B | 48.4 / 91.2 | 85.0 / 98.1 | 80.3 / 95.9 | 28.5 / 86.8 | 94.1 / 99.4 |
| DA3-Large | 0.36B | 32.2 / 86.9 | 60.2 / 94.7 | 58.7 / 94.2 | 29.2 / 86.6 | 70.2 / 96.7 |
| DA3-Base | 0.11B | 15.1 / 74.6 | 25.1 / 83.4 | 19.0 / 83.2 | 20.1 / 82.9 | 60.1 / 95.9 |
| DA3-Small | 0.03B | 8.59 / 62.1 | 10.9 / 71.9 | 9.49 / 75.2 | 14.0 / 78.7 | 30.6 / 91.2 |

Cross-check from MapAnything's own paper (arXiv 2509.13414v3, Table 2, two-view, averaged over ETH3D, ScanNet++ v2, TartanAirV2): MapAnything pose AUC 56.0 and ATE 0.02 against VGGT 34.2 and 0.07. The two papers disagree on the ranking (MapAnything wins in its own two-view setting, loses to VGGT in the DA3 multi-view setting), so the input protocol matters. Neither table says which MapAnything checkpoint was used.

## Which of these we may ship (license column)

| Model | Code | Weights usable in product | Source |
|---|---|---|---|
| MapAnything | Apache-2.0 | only `facebook/map-anything-apache` | splat survey table; the paper says the Apache variant is "still competitive with the VGGT baseline" but gives its numbers only in Figure S.2 (values not in the text, unverified) |
| VGGT | custom, commercial except military | only `VGGT-1B-Commercial` (gated) | splat survey |
| DA3 | Apache-2.0 | Small, Base, Metric-Large Apache; Large, Giant, Nested NC | splat survey |

## Reading the table for our decision

- The best published pose model on ETH3D (DA3-Giant, AUC30 91.2) is NC. The best product-path DA3 checkpoint in the table that is also Apache is Base (AUC30 74.6) and Small (62.1), both below VGGT (80.8) and MapAnything (77.4) on ETH3D. DA3-Large (86.9) would beat both, but the survey lists Large as NC, so it is not a product option.
- The table says nothing about the Apache MapAnything checkpoint on ETH3D. That is the gap worth a GPU test: if its AUC30 on ETH3D is near 77, it is the product-path pose model; if it falls toward DA3-Base's 74.6 or lower, then COLMAP refinement carries the result.
- ETH3D here is the low-AUC3 regime (all methods at or below 48), so feed-forward poses are good for initialisation, not final accuracy. Final accuracy has to come from COLMAP or bundle adjustment on top.
- Not found: Tanks and Temples pose numbers for any of these in the two papers (MapAnything has none in text; DA3 Table 2 has no T&T column). Marked unverified for T&T.

## Cost to try

All of these fit on one 48 GB GPU for tens of frames (VGGT-Omega's 200 frames at 20.8 GB is in the survey; others unverified for long sequences). Cost is minutes of GPU for an ETH3D scene set, so it fits a CHTC short job.

## Draft card

`docs/research/scout/cards/mapanything-apache-eth3d-poses.json` (scorer and scene list left TODO for recon).

## Addendum 2026-12-08: Apache MapAnything checkpoint, what is and is not published

Re-checked for a published number on `facebook/map-anything-apache` and found none in text.
- Repo README (github.com/facebookresearch/map-anything): lists `map-anything-apache` and `map-anything-apache-v1` as Apache-2.0, recommended for commercial use; the benchmark section names Dense Up-to-N-View, Single-View Calibration and RobustMVD with no results; ETH3D and pose AUC are not mentioned. The two variants differ "in the training data composition and resulting license terms".
- HF model card: license apache-2.0, no datasets named, no benchmark numbers.
- Paper arXiv 2509.13414v3 appendix (arXiv HTML): "the Apache model is trained on 6 datasets, while the CC-BY-NC one is trained on 13"; "While we observe a decrease in performance, the Apache variant is still competitive with the VGGT baseline". Figure S.2 has the plot but its caption gives no values, and Tables S.1 and S.2 do not say which variant they report. Fetched through a page summarizer, so the quotes are unverified verbatim.

Consequence: the draft card's premise holds. The Apache checkpoint lost 7 of 13 training datasets, so expect it to sit below the 77.4 AUC30 (the table above may be the NC model, unstated). Only a run settles it.

## Addendum 2026-12-08: Tanks and Temples gap closed (no numbers exist) and ETH3D reconstruction F-score

Source: Depth Anything 3 paper, arXiv 2511.10647 HTML, whole page read (103,712 characters) through a page summarizer, so row values are unverified verbatim. Column order inferred from Table 2's order (HiRoom, ETH3D, DTU, 7Scenes, ScanNet++), each with "w/o p." and "w/ p." (without and with given poses).

- Tanks and Temples: no pose AUC and no F1 for any feed-forward model in DA3. Table 5 (novel view synthesis) has a T&T column group but reports PSNR, SSIM and LPIPS, and has no Pi3 or MapAnything rows. So T&T pose and F1 for these models stay unpublished in the two papers I opened; we would have to measure them.
- Table 3 ("Comparisons with SOTA methods on reconstruction accuracy"), ETH3D F-score, w/o poses then w/ poses (higher is better):

| Method | ETH3D F w/o p. | ETH3D F w/ p. |
|---|---|---|
| Pi3 | 72.7 | 80.6 |
| VGGT | 57.2 | 66.7 |
| MapAnything | 54.8 | 71.9 |
| DA3-Giant | 79.0 | 87.1 |

- Reading: with known poses (our case, since ETH3D poses are laser-registered and COLMAP or GLOMAP gives poses) the gap between methods shrinks, and the best of these is 87.1 F against PatchMatch's 0.88 F1 at 5 cm in our own delivery_area score (`docs/research/overnight_report_2026-10-31.md`; the thresholds of the two F-scores are not confirmed to match, so do not compare them as equal). Feed-forward depth is not yet a collider source at that level. MapAnything gains most from poses (54.8 to 71.9).
- Which license-clean models are in this table is unknown (Table 3 does not say which MapAnything checkpoint), so the Apache checkpoint question in the card `mapanything-apache-eth3d-poses.json` stands.

## Addendum 2026-12-08: licenses re-read from the source pages

- `facebookresearch/map-anything` LICENSE: Apache 2.0 text, silent on weights.
- `facebook/map-anything-apache` card: tag apache-2.0, "This is the Apache 2.0 variant of the model"; no license text, no training-data list, no commercial-use statement.
- `depth-anything/DA3-LARGE` card: cc-by-nc-4.0 (non-commercial), confirming Large is not product-path.
- Not opened: VGGT-1B-Commercial, DA3 Small, Base and Metric-Large cards.
- All pages read through a page summarizer.

## Addendum 2026-12-08: Tanks and Temples pose numbers, searched again

- MapAnything paper (arXiv 2509.13414v3, HTML read through a summarizer): no T&T pose result. T&T appears once, as excluded from Table 4 because it is "not metric". Pose results are Table 2 two-view averages over ETH3D, ScanNet++ v2 and TAv2 (images only: VGGT ATE 0.07, AUC 34.2; MapAnything ATE 0.02, AUC 56.0), not ETH3D alone and not the Apache variant.
- Block-Sparse Global Attention (arXiv 2509.07120): T&T pose appears in main-text Figure 9 as AUC@30 against sparsity at 50, 100 and 200 frames, for sparse VGGT, sparse pi3 and sparse MapAnything. Values are only in the plot. A search snippet claimed a 200-frame table with ATE near 0.012 (VGGT) and 0.011 (MapAnything); I could not find that table in the HTML (Appendix E "Full Results Tables" was cut off), so treat those two numbers as unverified.
- Not found: any T&T number for the Apache MapAnything checkpoint. Gap stays open, so the ETH3D card remains the only way to rank it.

## Addendum 2026-12-08: DA3 ETH3D pose protocol read (split gap closed, scene list partial)

Source: Depth Anything 3 paper, arXiv 2511.10647 HTML, characters 0 to 100000 of 103712, through a page summarizer, so quotes are unverified verbatim.

- Scenes (Section 6.3): "We select 11 scenes" of ETH3D; the summarizer returned only five names (courtyard, electro, kicker, pipes, relief), the other six not read. "All frames are used in the evaluation", no subsampling on ETH3D (7Scenes is downsampled by 11, ScanNet++ by 5).
- Cap (Section 6.1): "if the total number exceeds the limit, we randomly sample 100 images using a fixed random seed". The limit itself was not stated in the text read, so the per-scene frame count is unknown.
- Metric (Section 6.2): AUC is the integral of the accuracy-threshold curve, where accuracy at each threshold is the smaller of relative rotation accuracy and relative translation accuracy; thresholds 3 and 30 reported; protocol follows VGGT and PoseDiffusion. Units assumed degrees.
- Input resolution for the pose benchmark: not stated in the text read.

Consequence: recon can match the protocol with 11 ETH3D scenes, all frames capped at a seeded 100-image random sample, VGGT-style AUC at 3 and 30. Remaining to read: the six scene names and the cap value, in the paper's last 3,712 characters or the released DA3 benchmark code (not opened).

## Addendum 2026-12-08 (2): DA3 ETH3D scene list and cap closed from the repo docs

Source: ByteDance-Seed/Depth-Anything-3, docs/BENCHMARK.md, through a page summarizer (quotes unverified verbatim). Scenes: courtyard, electro, kicker, pipes, relief, delivery_area, facade, office, playground, relief_2, terrains (11, matches the paper). Config default `max_frames: 100`, matching the paper's 100-image cap. Some ETH3D images with unusual camera rotations are dropped via `ETH3D_FILTER_KEYS` in `constants.py` (not opened). Not stated: input resolution, and how frames are sampled above the cap beyond the paper's seeded random draw.

## Addendum 2026-12-08 (3): DA3 ETH3D protocol read from the source files (raw GitHub, not a summarizer)

Source: ByteDance-Seed/Depth-Anything-3 main, `src/depth_anything_3/utils/constants.py`, `bench/datasets/eth3d.py`, `bench/evaluator.py`, `bench/utils.py`, `bench/configs/eval_bench.yaml`. Read verbatim.
- Scenes: the same 11 as before. `terrace` and `meadow` are commented out ("Excluded: known issues").
- `ETH3D_FILTER_KEYS` drops named problem images, matched by `image_name.endswith(key)`: delivery_area 4 images (711 to 714), electro 6 (9289 to 9293, 9298), playground 6 (587 to 592), relief 12 (427 to 438), relief_2 11 (458 to 468), all `.JPG`. The code comment says "known problematic views"; the earlier "unusual rotations" wording came from the summarizer and is not in the source. Filtering happens before sampling.
- Cap: `max_frames: 100`; above it `random.seed(42)`, shuffle the indices, keep the first 100, sorted (`evaluator.py` `_sample_frames`). Same sample for every model.
- Reference view: `first`.
- Scorer: `compute_pose` aligns predicted and GT poses to the first camera, computes relative rotation and translation angle errors over all pairs, and calls `calculate_auc_np(rError, tError, max_threshold=t)` for t in 30, 15, 5, 3 (keys `auc30`, `auc15`, `auc05`, `auc03`). So "AUC3" in the paper is `auc03`. The body of `calculate_auc_np` was not opened.
- Still not found: input resolution (no `process_res` in `evaluator.py`; likely set inside the model's inference call).

## Addendum 4 (2026-12-08): scorer body and input resolution closed

Source: raw `src/depth_anything_3/bench/utils.py` and `api.py` on main, read verbatim (not a summarizer).
- `calculate_auc_np(r_error, t_error, max_threshold)`: per pair take `max(rotation error, translation error)` in degrees, histogram with integer bins `arange(max_threshold + 1)`, divide by the pair count, and return the mean of the cumulative sum over the bins. So AUC at 30 is the average over thresholds 1 to 30 of the fraction of pairs with both errors below that threshold. Values are fractions (the paper's tables are presumably times 100; unverified).
- Rotation error: quaternion angle of the relative rotation. Translation error: angle between unit translation directions, with the sign ambiguity folded (`min(a, 180 - a)`), so the scale of the prediction does not matter. Poses are the extrinsics from the results file, aligned to the first camera.
- Input resolution: `evaluator.py` passes no `process_res`, so the API default applies: `process_res=504`, `process_res_method="upper_bound_resize"` (`api.py` lines 145 to 146). Another model run on this benchmark should be fed images at the same 504 px upper bound for a fair comparison (MapAnything and VGGT have their own native sizes: choose one and state it in the card).
- Pitfall: error is on pair directions only, so a model with wrong metric scale still scores fine here. It tells nothing about the metric scale a collider needs.

Nothing about the DA3 pose protocol is still open.

## Addendum 2026-12-08: Tables 2 and 3 verified verbatim from the raw arXiv HTML

Source: `https://arxiv.org/html/2511.10647` fetched with curl (365 KB), table cells parsed from the HTML, no summarizer. Column order confirmed as HiRoom, ETH3D, DTU, 7Scenes, ScanNet++ (Table 2 each with Auc3 and Auc30; Table 3 each with w/o p. and w/ p.).

- Table 2, ETH3D Auc3 / Auc30: DUSt3R 4.30 / 27.3, Fast3R 8.10 / 44.4, MapAnything 19.2 / 77.4, Pi3 35.2 / 87.3, VGGT 26.3 / 80.8, DA3-Giant 48.4 / 91.2, DA3-Large 32.2 / 86.9, DA3-Base 15.1 / 74.6, DA3-Small 8.59 / 62.1. Every ETH3D value quoted earlier in this file (VGGT 80.8, MapAnything 77.4, Base 74.6, Large 86.9, Giant 91.2) matches.
- Table 3, ETH3D F-score w/o p. / w/ p.: MapAnything 54.8 / 71.9, Pi3 72.7 / 80.6, VGGT 57.2 / 66.7, DA3-Giant 79.0 / 87.1, DA3-Large 65.8 / 75.2, DA3-Base 49.5 / 66.7, DA3-Small 41.6 / 63.4. The earlier table matches.
- New rows not quoted before: Pi3 87.3 AUC30 (above MapAnything and VGGT; its weight license is not read, so unverified for product path) and DA3-Small 62.1.
- The tables do not name the MapAnything checkpoint, so the Apache question in the card stands. The caption's "Auc3" and "Auc30" are the same metric as the card's AUC3 and AUC30.

The "unverified verbatim" flags on the two tables above are cleared for the ETH3D columns.
