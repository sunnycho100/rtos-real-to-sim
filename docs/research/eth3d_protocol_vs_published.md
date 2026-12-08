# rnd's D3 geometry protocol against the published delivery_area numbers

Published source: 3D Gaussian Flats, arXiv 2509.16423 (v2 HTML), Figure 10 and Appendix A. Scout table: `docs/research/scout/eth3d_splat_f1_published.md` on main. Bars set by the lead on 2026-12-08: F1 at 5 cm of 0.24 counts as reproduced (published 2DGS 0.2366), 0.43 as state of the art (PGSR 0.4287, non-commercial code).

| Item | rnd (cards 02, 03, 10, 12) | Paper (Fig. 10) |
|---|---|---|
| Images | ETH3D DSLR undistorted JPEGs, 1/3 resolution (gsplat data_factor 3) | not stated |
| Split | gsplat test_every=8: 38 train, 6 held out | "every 8th image as a test image" |
| Poses | ETH3D ground truth, no normalisation, so no alignment step | not stated (no COLMAP or alignment mentioned) |
| Training length | 7000 steps (02, 03, 12); 30000 (card 10) | 30K iterations, stated for all methods in the NVS section |
| 2DGS mesh | median depth of the training views, Open3D TSDF, 1 cm voxel, 4 cm truncation, alpha > 0.5 | TSDF of the median depth; voxel and truncation not stated |
| Evaluator | official ETH3D multi-view evaluator, scan_alignment.mlp, tolerances 2 and 5 cm, on mesh vertices | "F1-score at 5 cm"; the code is not named for ETH3D (Appendix E names AirPlanes code for its meshing metrics); vertex or sampled points not stated; cropping not stated |

## Reading

- Matching: the scene, the every-8th split, the median-depth TSDF for 2DGS and the 5 cm tolerance.
- Different or unknown: training length for cards 02, 03 and 12 (7000 against 30000), image resolution, the evaluator and its point sampling. The ETH3D evaluator scores only scan-observed space and counts completeness against the laser scan; a mesh-to-mesh F1 such as AirPlanes' samples both surfaces, so the same mesh can score differently.
- So the two bars are reference points, not a matched comparison. Card 10 (30000 steps) is the closest match in length. The paper's 2DGS row (0.2366) is a plain 2DGS; rnd's no-prior arm of card 10 is the like-for-like reproduction check, and its prior arm is the one to compare with 0.43.
- Card 02 (plain 2DGS, 7000 steps, opacity reset off) scored 0.119, half the published 0.2366. Either the 7000-step length or the protocol differences above can explain that; card 10's no-prior arm separates the first from the second.
