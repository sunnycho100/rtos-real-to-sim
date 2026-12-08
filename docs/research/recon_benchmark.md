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
| Ours: 3DGRUT 3DGUT MCMC, 3M cap, 30k | 20261208-07 | given | | | 23.412 | 0.8957 | 0.2013 | one run; second seed pending (card 12) |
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

## Tanks and Temples, training

| Scene | Ours (card) | COLMAP | Neuralangelo | 2DGS | GOF | PGSR |
|---|---|---|---|---|---|---|
| Meetingroom | | 0.19 | 0.32 | 0.17 | 0.28 | 0.33 |
| Church | | not reported | not reported | not reported | not reported | not reported |
| Barn | | 0.55 | 0.70 | 0.41 | 0.51 | 0.66 |
| Courthouse | | 0.11 | 0.28 | 0.16 | 0.28 | 0.20 |
| Mean of 6 (Barn, Caterpillar, Courthouse, Ignatius, Meetingroom, Truck) | | 0.21 | 0.50 | 0.32 | 0.46 | 0.52 |

Sources: COLMAP and Neuralangelo from Neuralangelo (arXiv 2306.03092, Table 2; COLMAP is Neuralangelo's own dense run); 2DGS arXiv 2403.17888 Table 2; GOF arXiv 2404.10772 Table 1 (its caption says official evaluation scripts); PGSR arXiv 2406.06521 Table III (its re-run of 2DGS: Meetingroom 0.18, Barn 0.45, Courthouse 0.13). T&T has no official training leaderboard, so every number is a paper running the official script itself. None of these papers reports Church.

## Head-to-head alternatives to run (README rule)

Our PatchMatch TSDF collider against: gsplat 2DGS (R&D, D3), a MILo or GOF style mesh from the splat, and nvblox TSDF. Splat appearance against 3DGRUT variants (Gaussian cap, exposure correction, dense init). Each becomes a card on the same scene, split and scorer, or cites the alternative's published number here when it does not fit the budget.
