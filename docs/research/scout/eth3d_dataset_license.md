# ETH3D dataset: license, contents, evaluation tool

Read 2026-12-08 from eth3d.net pages and the ETH3D/multi-view-evaluation repo.

## License
- Data: Creative Commons Attribution-NonCommercial-ShareAlike 4.0 (eth3d.net front page, stated through a page summarizer; the Imprint page was not opened). So ETH3D is a benchmark input only. A twin, splat or checkpoint trained on it is NC-ShareAlike derived and must not enter the product path. Use it to score methods, not to ship weights.
- Evaluation tool `ETH3D/multi-view-evaluation`: BSD (LICENSE.txt first line read, "released under the BSD license", Copyright 2017 Schops and Schonberger). Needs Boost, Eigen, PCL; builds with CMake on Linux, Windows and macOS (eth3d.net/documentation).

## Contents (eth3d.net/datasets)
- High-res multi-view: 13 training scenes (courtyard, delivery area, electro, facade, kicker, meadow, office, pipes, playground, relief, relief 2, terrace, terrains), 12 test scenes (images only, no public ground truth). Training downloads: undistorted JPG 5.5 GB, distorted 4.7 GB, raw 12.1 GB, evaluation ground truth 1.8 GB, occlusion files 1.2 GB.
- Low-res many-view: 5 training scenes, 5 test scenes. Undistorted training 1.4 GB, ground truth 0.3 GB.
- Only training scenes have public laser-scan ground truth, so any local score is on the 13 (or 5) training scenes. Test scenes need a server submission (not tried, and a submission is outward-facing: needs the lead).

## Evaluation tool
Command from the README: `ETH3DMultiViewEvaluation --reconstruction_ply_path rec.ply --ground_truth_mlp_path scan_alignment.mlp --tolerances 0.01,0.02,0.05,0.1,0.2,0.5`. Input is a point cloud PLY, not a mesh or splat render, so splat or mesh output must be exported to points first. Output is accuracy, completeness and F1 per tolerance. Defaults: voxel size 0.01, beam divergence half-angle 0.011 deg (free-space modelling). The tolerances are the README example values, not a stated default; the benchmark's headline tolerance is 2 cm (see addendum).

## Pitfalls
- The tool compares in the scan frame, so the reconstruction must be in metric scale and aligned to the ground truth (pose models that output scale-free poses need alignment first; unverified how the benchmark's pose AUC handles it).
- Splat-derived point clouds contain floaters, which hurt accuracy and not completeness; filter before scoring and apply the same filter to every method.
- This is a point-cloud F-score, not the Tanks and Temples F1 in `collider_mesh_extraction.md`; do not compare the two numbers.

## For recon
Make ETH3D the scoring benchmark but keep its derived files out of `twins/` product packs. Build the tool on the mini (CPU, PCL via brew) and score one training scene with a gsplat point export as the baseline.

## Addendum 2026-12-08: headline tolerance read from the paper
Source: Schops et al., CVPR 2017, PDF from eth3d.net/data/schoeps2017cvpr.pdf, text extracted and read (Section 5 evaluation, Table 2).
- Accuracy and completeness are evaluated over thresholds "from 1cm to 50cm". Method ranking and Table 2 use the F1 score "with a 2cm evaluation threshold used in both cases". So the headline number is F1 at 2 cm; report 1, 2, 5, 10 cm from the tool and quote 2 cm as the comparable one.
- Only ground truth points visible in at least two images count for completeness. Accuracy discards reconstruction points in unobserved space (outside the laser beam volumes), so a splat with floaters behind walls is not penalised there but floaters in free space are.
- Scale of the field: Table 2 lists CMPMVS F1 values of 55.5, 42.0, 9.8 and 63.8 at 2 cm in different column groups (column labels not mapped here), so scores well below 100 are normal.
- Still unverified: how a submission's scale is aligned to the scan. The paper describes 7-DoF ICP only for aligning the camera images to the scans (Fig. 4), not for scoring submissions. For training scenes the camera poses are already in the scan frame, so a method that uses given poses lands in the right frame.
