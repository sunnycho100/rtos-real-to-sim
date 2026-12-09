# Reconstruction accuracy on public data

Owner: recon. Updated with every run (D45). F1 values of our rows come from the ETH3D evaluator output saved with each twin (`eval/eval_*.txt`). Our rows come only from an experiment card's `metrics.json`; each published row names its paper and table. A blank cell is not yet measured.

## Protocol

- **ETH3D high-res, training scenes** (laser scan ground truth). Geometry: the official `ETH3DMultiViewEvaluation`, F1 at 2 and 5 cm, on points sampled at 1 cm from the surface we would hand to a robot (the collider), and on the fused PatchMatch points (what MVS papers submit). Poses: ETH3D's given poses unless the row says solved. Appearance: every 8th photo held out (6 of 44 on delivery_area), PSNR, SSIM and LPIPS (AlexNet, `normalize=True`) at 2069 px by the sealed `compare_eval.scores`.
- **Held-out split everywhere** (2026-12-08, critic): from the next card on, PatchMatch and any depth target use only the training photos of a scene, so held-out photos never shape the geometry or the splat. Rows before that are marked "PM on all photos".
- **Tanks and Temples, training scenes with ground truth** (Meetingroom first, then Church, Barn, Courthouse): the official evaluation script and per-scene threshold, F-score.
- **LPIPS network:** the 3DGRUT README number for delivery_area (0.36) is VGG LPIPS from 3DGRUT's own `render.py`; this table uses AlexNet. Do not compare across networks.

## ETH3D delivery_area

| Method | Card | Poses | F1 2 cm | F1 5 cm | PSNR | SSIM | LPIPS (Alex) | Notes |
|---|---|---|---|---|---|---|---|---|
| Ours: PatchMatch fused points | 20261208-02 | given | 78.15 | 88.34 | | | | PM on all photos; level with COLMAP |
| Ours: TSDF 2 cm plus Poisson crack fill (collider) | 20261208-02 | given | 71.38 | 82.20 | | | | PM on all photos |
| Ours: 3DGRUT 3DGUT MCMC, 1M, 30k | 20261208-02 | given | | | 23.565 | 0.8941 | 0.245 | 6 held-out views |
| Ours: 3DGRUT 3DGUT MCMC, 3M cap, 30k | 20261208-07, 20261208-12 | given | | | 23.412, 22.905 | 0.8957, 0.891 | 0.2013, 0.2043 | two seeds, mean LPIPS 0.2028 |
| Ours, earlier: PatchMatch points, 3200 px (README, 2026-10-31) | none | given | 78 | 88 | | | | not from a card; README gives two digits |
| COLMAP (`COLMAP_ROB`, ETH3D leaderboard, training) | none | given | 77.98 | 89.65 | | | | official evaluator |
| ACMM (arXiv 1904.08103; ETH3D leaderboard, training) | none | given | 83.40 | 92.19 | | | | |
| ACMMP (TPAMI; ETH3D leaderboard, training) | none | given | 88.49 | 96.55 | | | | best classical entry here |
| Vis-MVSNet (BMVC 2020; ETH3D leaderboard, training) | none | given | 84.01 | 94.89 | | | | learned |
| PatchmatchNet (ETH3D leaderboard, training) | none | given | 68.66 | 86.03 | | | | learned |

F1 in percent. Leaderboard: https://www.eth3d.net/high_res_multi_view?set=training (Metric F1, tolerance 2 and 5 cm). The per-scene export for all 13 training scenes is in `$RTOS_ARTIFACTS/evidence/benchmark/eth3d_training_f1_{2cm,5cm}.csv`. Training averages over 13 scenes (2 cm, 5 cm): COLMAP 67.66, 80.50; ACMM 78.86, 87.68; ACMMP 83.42, 92.03; Vis-MVSNet 72.77, 84.38; PatchmatchNet 64.21, 78.67.

Appearance: no 3DGS-family paper gives per-scene ETH3D numbers. The closest is a mean over 7 ETH3D scenes, every 8th image held out (Desiatov and Sattler, arXiv 2603.20714, Table S10; LPIPS network not stated): 3DGS 21.95 / 0.827 / 0.289, 3DGS-MCMC 23.60 / 0.849 / 0.231 (PSNR / SSIM / LPIPS).

## ETH3D, other training scenes

Indoor and industrial first (pipes, office, kicker, relief, terrains, electro). Columns as above.

| Scene | Method | Card | F1 2 cm | F1 5 cm | Published comparison |
|---|---|---|---|---|---|
| courtyard | Ours: PatchMatch fused points | 20261208-19 | 80.59 | 89.90 | COLMAP_ROB 80.49 / 90.96, ACMMP 88.47 / 95.88 (leaderboard, training) |
| courtyard | Ours: TSDF 2 cm plus Poisson crack fill (collider) | 20261208-19 | 61.09 | 67.38 | |
| courtyard | Ours: the same collider with card 11's floor fill | 20261208-19 | 57.95 | 65.77 | fill contradicted by the laser, not kept |

## Twin bars by scene

Sealed check_twin physics bars: holes at most 0.05, crack at most 0.03 m, floor height 95th percentile at most 0.02 m, collider within 5 cm of the laser at least 0.75, frame error at most 0.001 m; photoreal adds LPIPS at most 0.20. Floor bars from twin_pack.py (`da`, or `floor` before a splat exists), laser free floor, seeded levelling (99daabdd).

| Scene | Collider | Card | Free floor m2 | Holes | Max crack m | Height p95 m | Within 5 cm | LPIPS (Alex) | check_twin |
|---|---|---|---|---|---|---|---|---|---|
| delivery_area | TSDF plus floor fill, 2 cm vertex raster | 20261208-11 | 70.38 | 0.0322 | 0.39 | 0.0139 | 0.8696 (v0.3) | 0.2028 (3M cap, two seeds) | fails crack |
| courtyard | TSDF, measured floor only (fill rejected by the laser) | 20261208-19, 20261208-20, 20261208-24 | 27.25 | 0.4702 | 0.75 | 0.021 | 0.9143 | 0.1982 (3M cap, two seeds) | fails holes, crack, height |

delivery_area's free floor and floor bars are its card 11 collider re-scored with `twin_pack.py floor` (0.0321 holes as recorded unseeded); its 5 cm agreement is v0.3's packed number. Courtyard's splat stage was not run because the floor already fails.

## Tanks and Temples, training

| Scene | Ours (card) | COLMAP | Neuralangelo | 2DGS | GOF | PGSR |
|---|---|---|---|---|---|---|
| Meetingroom | 0.135 collider, 0.124 fused points (20261208-05; registration suspect, see note) | 0.19 | 0.32 | 0.17 | 0.28 | 0.33 |
| Church | | not reported | not reported | not reported | not reported | not reported |
| Barn | | 0.55 | 0.70 | 0.41 | 0.51 | 0.66 |
| Courthouse | | 0.11 | 0.28 | 0.16 | 0.28 | 0.20 |
| Mean of 6 (Barn, Caterpillar, Courthouse, Ignatius, Meetingroom, Truck) | | 0.21 | 0.50 | 0.32 | 0.46 | 0.52 |

Sources: COLMAP and Neuralangelo from Neuralangelo (arXiv 2306.03092, Table 2; COLMAP is Neuralangelo's own dense run); 2DGS arXiv 2403.17888 Table 2; GOF arXiv 2404.10772 Table 1 (its caption says official evaluation scripts); PGSR arXiv 2406.06521 Table III (its re-run of 2DGS: Meetingroom 0.18, Barn 0.45, Courthouse 0.13). Our Meetingroom row: precision is only 0.33 at 5 cm for both point sets, which points to the alignment to the ground truth rather than the geometry; it is checked before the other scenes run. Camera-order check (colab/tnt_order_check.py, tnt_meetingroom_order_check.txt): GT log, GOF's regenerated log and GOF's images.bin all hold 371 cameras in the same file-name order; paired by index, GOF's centres match the GT centres within 5.5 mm median (1.7 cm max, 0.2 degrees max) after one similarity, against 21 cm for a one-frame shift. The index pairing in trajectory_alignment is correct, so the first alignment is not the cause; the registration-stage check (CHTC 9323077) is still pending. T&T has no official training leaderboard, so every number is a paper running the official script itself. None of these papers reports Church.

## Head-to-head alternatives to run (README rule)

Our PatchMatch TSDF collider against: gsplat 2DGS (R&D, D3), a MILo or GOF style mesh from the splat, and nvblox TSDF. Splat appearance against 3DGRUT variants (Gaussian cap, exposure correction, dense init). Each becomes a card on the same scene, split and scorer, or cites the alternative's published number here when it does not fit the budget.
