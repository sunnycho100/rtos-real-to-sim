# Published splat-mesh F1 on ETH3D delivery_area, and what it says about the 0.75 bar

Source (opened, raw arXiv HTML): 3D Gaussian Flats, arXiv 2509.16423, Figure 10 "Full Mesh Extraction Results on ETH3D Scenes", Appendix A Metrics: "F1-score at 5 cm threshold". Meshes come from TSDF fusion for 3DGS; the paper does not say how the other rows were extracted.

| Method | Electro | Terrace | Delivery area |
|---|---|---|---|
| 3DGS | 0.2511 | 0.4517 | 0.2335 |
| 2DGS | 0.2570 | 0.4036 | 0.2366 |
| GOF | 0.2991 | 0.4045 | 0.3131 |
| PGSR | none | none | 0.4287 |
| DN-Splatter | none | none | 0.2516 |
| 3D Gaussian Flats (paper) | 0.3009 | 0.5033 | 0.3313 |

DN-Splatter has no multi-camera support, hence the blanks.

## Reading

- On delivery_area, our scene, the best published F1 at 5 cm is PGSR 0.43 (PGSR code is non-commercial, so not product path). Permissive-class 2DGS is 0.24. rnd's measured 0.119 (card 02) and 0.369 (card 03, with the MoGe-2 prior) sit below and above that 2DGS figure; card 03 is already between 2DGS and PGSR.
- The critic's bar of F1 at 5 cm >= 0.75 (`critic_tsdf_collider.md`) is about 1.7 times the best number anyone published on this scene. Treat it as unreachable for splat geometry in this setup. A more honest bar for the full-length D3 run: beat 0.43 (PGSR) to count as state of the art, 0.24 (published 2DGS) to count as reproduced.
- Caveat: protocols may differ (view split, image resolution, which ETH3D evaluator, box cropping). rnd should state its own against this paper before comparing.

## Not found

- RaDe-GS, MILo, and classical MVS (COLMAP, ACMMP) ETH3D numbers: none opened. A search snippet quoted indoor-subset 2 cm COLMAP F1 70.41 and ACMP 80.57, paper unidentified (unverified). The eth3d.net leaderboard was not opened. Classical MVS at 2 cm being near 0.7 to 0.8 suggests the 0.75 bar was borrowed from MVS, not splats.
- ACMP (1912.11744), DeepC-MVS (1912.00439), ACMM (1904.08103) PDFs did not fetch.
