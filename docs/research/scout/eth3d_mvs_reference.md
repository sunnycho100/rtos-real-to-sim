# ETH3D leaderboard MVS reference on delivery_area (COLMAP and ACMMP at 2 and 5 cm)

Source (opened with curl, no browser needed): `https://www.eth3d.net/high_res_multi_view?set=training&tolerance_id=2` and `high_res_multi_view_export_csv?set=training&tolerance_id=N` (N: 1 1 cm, 2 2 cm, 3 5 cm). Fetched 2026-12-08, 300 rows each. The page is static HTML; the default test-set view has no delivery_area column, so `set=training` is the one that does. Metric selected: F (F1 score, percent). Slices kept in `docs/research/scout/data/eth3d_training_f1_delivery_area_{2cm,5cm}.csv`.

delivery_area F1 (percent), training set, per-scene column "delivery area":

| Method | 2 cm | 5 cm | License tag on the page |
|---|---|---|---|
| RoFA-MVS (best at 2 cm) | 92.57 | 98.44 | not read |
| DVP-MVS++ | 92.38 | 98.17 | not read |
| SteuartSystems-ACMMP | 89.84 | 97.36 | not read |
| ACMMP | 88.49 | 96.55 | copyleft or restrictive (icon on the page) |
| PCF-MVS | 88.17 | 96.02 | not read |
| AdaColmap | 86.06 | 95.19 | not read |
| ACMP | 85.68 | 93.98 | not read |
| OpenMVS | 84.79 | 95.06 | not read |
| ACMM | 83.40 | 92.19 | not read |
| COLMAP_ROB (the COLMAP entry) | 77.98 | 89.65 | not read |
| TinyColmap | 71.69 | 85.64 | not read |

Median over all 288 entries with a delivery_area value: 79.3 at 2 cm, 91.0 at 5 cm. The earlier quote (COLMAP 70.41, ACMP 80.57 at 2 cm) was the indoor test subset; those numbers are not delivery_area.

## Reading

- Classical MVS on delivery_area scores 0.78 to 0.90 F1 at 2 cm and 0.90 to 0.97 at 5 cm. The critic's 0.75 bar at 5 cm is a classical-MVS number, which is why it was out of reach for splats (best published splat mesh 0.43, `eth3d_splat_f1_published.md`).
- This is not the same quantity as the splat papers' F1. The leaderboard scores a point cloud from the method's depth maps against laser scan ground truth with ETH3D's own evaluator, using all images and the given poses, with occlusion handling. The splat numbers score an extracted mesh at 5 cm with a protocol the paper does not fully state (unverified). Use the ETH3D row as an upper reference for what multi-view geometry can reach on this scene, not as the bar for a mesh.
- A like-for-like check for rnd: run the ETH3D multi-view evaluator (`ETH3DMultiViewEvaluation`, from the ETH3D repo) on a point cloud sampled from our splat mesh, then compare with the 5 cm column. Not tried here.
- Licenses: ACMMP is flagged restrictive on the page. COLMAP is BSD (from its repository, not re-read this run). Product path stays COLMAP or OpenMVS-class if a classical collider is wanted; OpenMVS license not read here (unverified).

## For rnd

Add to the collider row: classical MVS reference on ETH3D delivery_area, F1 at 2 and 5 cm: COLMAP 77.98 and 89.65, ACMMP 88.49 and 96.55 (copyleft), best 92.57 and 98.44. State that the protocol differs from the mesh F1 in the splat papers.
