# Splat trainer on the product path: gsplat published numbers and exposure handling

Scope: the splat component of the twin. Question: which permissive trainer settings have published numbers, and what in gsplat handles exposure and appearance at robot camera height. Dated 2026-12-08.

## Published numbers (gsplat docs, `docs/source/tests/eval.rst`, read via raw GitHub)

Mip-NeRF 360, mean of 7 scenes, 30k steps, A100 (feature ablation table):

| Setting | PSNR | SSIM | LPIPS | Gaussians | Mem GB | Min |
|---|---|---|---|---|---|---|
| default | 29.00 | 0.87 | 0.14 | 3.24 M | 5.62 | 19.4 |
| absgrad | 29.11 | 0.88 | 0.12 | 2.47 M | 4.40 | 18.1 |
| antialiased | 29.03 | 0.87 | 0.14 | 3.38 M | 5.87 | 19.5 |
| MCMC 1 M | 29.18 | 0.87 | 0.14 | 1.00 M | 1.98 | 15.4 |
| MCMC 3 M | 29.65 | 0.89 | 0.12 | 3.00 M | 4.99 | 27.6 |

Parity with the Inria code (TITAN RTX): 28.95 PSNR for both at 30k, gsplat 5.7 GB against 9.0 GB. 2DGS in gsplat, no regularisation, RTX 4090: 28.76 PSNR, 15m44s, 3.70 GB; with normal and distortion regularisation 27.80 PSNR (the geometry cost is about 1 dB). LPIPS uses torchmetrics, so it is not comparable with paper LPIPS.

## License and features

- gsplat LICENSE: Apache-2.0 (first lines read). The CUDA rasteriser is gsplat's own, not the Inria one, which is why it is the product-path trainer. Per-file headers not audited.
- `examples/simple_trainer.py` (read from main) has: `post_processing` = `bilateral_grid` or `ppisp` (per-image exposure and colour compensation), `app_opt` (per-image appearance embedding), `with_ut` and `with_eval3d` (3DGUT, for distorted lenses), `camera_model` incl. fisheye and ftheta, MCMC strategy. README says PPISP works with both default and MCMC strategies since Jul 2026.
- Not found: any published PSNR for bilateral grid, PPISP or 3DGUT inside gsplat's own tables (the docs page says it has none). PPISP numbers are in the section below (paper opened); 3DGUT paper numbers are in the section at the end (opened via a summarizer, spot-check one cell).

## PPISP paper (arXiv 2601.18336, CVPR 2026; HTML version, first 100k of 127k characters read)

Novel-view PSNR, Table 1 (PSNR-CC aligns colours to ground truth, so it is not deployable):

| Scene and base | plain | + bilateral grid (BilaRF) | + ADOP | + PPISP no controller | + PPISP with controller |
|---|---|---|---|---|---|
| Tanks and Temples, 3DGUT | 22.86 | 19.78 | 20.28 | 21.52 | 24.62 |
| Tanks and Temples, 3DGS | 23.08 | 20.58 | 20.63 | n/a | 24.36 |
| Mip-NeRF 360, 3DGUT | 27.74 | 24.97 | 26.42 | 27.55 | 28.15 |
| Mip-NeRF 360, 3DGS | 27.67 | 25.46 | 26.51 | n/a | 27.97 |

Findings: per-image compensation without a test-time rule hurts novel views (bilateral grid costs 2.5 to 3.3 dB on T&T). The PPISP controller predicts exposure and white balance from the rendered radiance, trained in a second 5k-iteration stage; it is what turns a loss into a gain. Ablation on T&T (Table 2): full 24.62, no exposure 23.33, no vignetting 24.08, no colour correction 24.27, no response curve 24.36, so the exposure module matters most. License: nv-tlabs/ppisp is Apache-2.0 (LICENSE read). Not read: the last 27k characters (Table 3 on EXIF inputs, limitations). Numbers come through a page summarizer, so spot-check one cell before quoting outside the team.

## Why it matters for us

Mip-NeRF 360 is a test-view metric on training-height views. Our need is novel views at robot camera height, with auto-exposure drift across a handheld capture. No public number measures that. The held-out-at-robot-height gap is what recon would be the first to measure.

## Pitfalls

- Bilateral grid or PPISP fit per-training-image colour; at test time the exposure of a novel view is undefined. The paper shows grid-off evaluation loses 2.5 to 3.3 dB on T&T and PPISP without its controller sits 1.3 dB below plain. Evaluate PPISP with the controller, the bilateral grid with the grid off, and say which.
- MCMC fixes the Gaussian count, so it gives a size knob (1 M to 3 M is 0.5 PSNR) useful for the Isaac Sim render budget.
- Regularised 2DGS loses about 1 dB; the collider and the render may want separate models.

## Draft card

`cards/gsplat-ppisp-exposure.json`: PPISP on against off, same capture, PSNR and LPIPS on held-out frames. Scorer and capture TODO recon.

## 3DGUT paper numbers (arXiv 2412.12507, code nv-tlabs/3dgrut Apache-2.0, LICENSE first lines read)

Source: paper HTML through a summarizer, cells unverified verbatim. FPS on one RTX 6000 Ada.

- Table 1, Mip-NeRF 360 PSNR / FPS: 3DGS 27.26 / 347, 3DGUT 27.26 / 265, 3DGUT sorted 27.26 / 200, 3DGRT 27.20 / 52. Tanks and Temples: 3DGS 23.64 / 476, 3DGUT 23.21 / 277, sorted 22.90 / 272, 3DGRT 23.20 / 190. So on pinhole data 3DGUT costs up to 0.4 dB on T&T and about 25 to 40 percent of the speed.
- Table 3, ScanNet++ equidistant fisheye (PSNR / Gaussians): 3DGS 22.76 / 1.31M (taken from the FisheyeGS paper), FisheyeGS 28.15 / 1.07M, 3DGUT sorted 29.11 / 0.38M. No FPS.
- Table 5, Waymo with rolling shutter: 3DGS 29.83 (rectified images, not comparable), 3DGRT 29.99, 3DGUT sorted 30.16.

Use: 3DGUT is only worth turning on when the capture lens is fisheye or distorted; on a rectified pinhole capture plain gsplat is faster and no worse. A card would compare `with_ut` on raw fisheye frames against 3DGS on undistorted frames, same held-out views.


## Addendum 2026-12-08: PPISP Table 1 spot-check, Table 3 and limitations (arXiv 2601.18336 HTML, via summarizer)

Table 1 PSNR re-read: every cell in the table above matches (3DGUT 22.86 and 27.74, PPISP with controller 24.62 and 28.15, 3DGS 23.08 and 27.67, with controller 24.36 and 27.97). New rows: 3DGS + GLO (per-image latent) 18.74 on T&T and 21.26 on Mip-NeRF 360, far below plain, so per-image appearance embeddings are the worst option for novel views. The 3DGS block has no "w/o ctrl." row.

Table 3 (3DGUT, novel-view PSNR, HDR-NeRF and PPISP datasets, with and without camera metadata): without metadata plain 17.81 and 12.44, PPISP 17.86 and 14.69; with metadata (exposure, ISO and similar) PPISP 34.30 and 21.69, against 31.27 and 20.44 for the metadata row of the plain method. The check marks were not cleanly attached to rows in the extraction, so read the metadata pairing as unverified. Takeaway: where exposure varies a lot, camera metadata matters far more than the controller alone.

Limitations (Section 6): the controller needs extra metadata when shutter, aperture or ISO are manually overridden, and it relies on correlations in the data. The paper says nothing about novel views at a different height. The last 27k characters (appendices, hyperparameters) held nothing further.

Use for recon: record EXIF (exposure time, ISO, f-number) for every frame of the capture; Table 3 suggests it is the largest lever on exposure drift.
