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
