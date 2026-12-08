# Monocular metric depth: published numbers and licenses (for recon's ws30 v1 swap)

Why: `docs/research/license_audit_2026-12.md` marks Depth Anything V2 Metric Indoor Large NC; D2 already uses MoGe-2. This note gives the published case for keeping MoGe-2 and the license of each alternative.

## Published numbers
MoGe-2 paper (arXiv 2507.02546, HTML Table 2, "averaged across 7 datasets": NYUv2, KITTI, ETH3D, iBims-1, DDAD, DIODE, HAMMER). Re-read 2026-12-08 from the arXiv HTML table source (not a summarizer): the averages below match the paper's table digit for digit. The HTML does not give the 7-dataset list; the table columns are NYUv2, KITTI, ETH3D, iBims-1, GSO, Sintel, DDAD, DIODE, Spring and HAMMER, with dashes where a metric is not reported.

| Method | Point Relp (lower better) | Point d1 | Depth Reld | Depth d1 | Depth with GT camera Relp / d1 | Avg rank |
|---|---|---|---|---|---|---|
| MoGe-2 | 8.19 | 93.6 | 15.7 | 76.8 | 13.6 / 87.4 | 1.95 |
| UniDepth V2 | 10.1 | 91.9 | 21.3 | 75.3 | 18.5 / 82.6 | 2.51 |
| Depth Pro | 13.7 | 81.9 | 27.6 | 54.4 | none | 3.83 |
| Metric3D V2 | none | none | none | none | 18.3 / 73.9 | 2.75 |
| Depth Anything V2 metric | none | none | 29.9 | 56.6 | none | 4.43 |

These are the MoGe-2 authors' own table. No independent number found.

### ETH3D column (Rel lower better, delta1 higher better), same table

| Setting | MoGe-2 | UniDepth V2 | Depth Pro | Metric3D V2 | DA V2 |
|---|---|---|---|---|---|
| Metric point map | 7.19 / 97.7 | 9.46 / 95.0 | 21.2 / 64.9 | none | none |
| Metric depth, no GT intrinsics | 10.4 / 90.8 | 20.7 / 69.5 | 38.5 / 32.8 | none | 36.1 / 36.3 |
| Metric depth, GT intrinsics | 10.5 / 92.2 | 15.0 / 85.2 | none | 11.8 / 88.8 | none |

On ETH3D MoGe-2 leads in all three settings, by a wider margin than on the average. Caveat: ETH3D is a mix of indoor and outdoor scenes, and the paper reports no per-scene-type split, so it says little about a factory floor at robot height.

## Licenses
| Model | Code | Weights | Source |
|---|---|---|---|
| MoGe-2 | MIT (GitHub API reports NOASSERTION because of the appended Apache section, already noted in the audit) | MIT, `Ruicheng/moge-2-vitl` card header `license: mit` | HF raw README; audit |
| UniDepth V2 | CC BY-NC 4.0 | no license tag on `lpiccinelli/unidepth-v2-vitl14`; assume NC | repo LICENSE (read) |
| Depth Pro | Apple sample code license | `apple-amlr` (Apple ML Research license, research use) | HF tag; terms text not read |
| Metric3D V2 | BSD-2-Clause | not stated; README points commercial inquiries to the authors | repo README line 394 |
| Depth Anything V2 | Apache-2.0 repo | Small Apache-2.0; Base, Large, Giant CC BY-NC 4.0 | repo README line 180 |

## Reading
MoGe-2 leads every column it shares with the others and is the only strong row that is permissive end to end, so the D2 choice holds. UniDepth V2 is the nearest accuracy rival and is NC. The only permissive alternative by license is DA V2 Small, which the paper does not list as its own row and which the metric variants (trained on Hypersim indoor) were released for Small and Base only per README line 28; whether the metric Small checkpoint is Apache was not verified.

## Open and cheap (mini, no GPU for the check)
Nothing to run: recon already uses MoGe-2. If recon wants a number on our own scene, the ws30 floor is calibrated, so scale error of MoGe-2 against the floor plane is the measurement; rnd's lift-route card already did this (control lpips 0.08).
