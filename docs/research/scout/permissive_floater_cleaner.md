# Permissive options for removing floaters and novel-view artifacts (scout, 2026-12-08)

Follow-up to `novel_view_artifact_fix.md`, which said the product path needs a cleaner that is not non-commercial. Question: is there a method with an MIT, Apache-2.0 or BSD code license and a published number on novel views?

## Nerfbusters (ICCV 2023, arXiv 2304.10532, Table 1 via ar5iv, summarizer)

Code: `ethanweber/nerfbusters`, LICENSE read, MIT (GitHub API also says MIT, last push 2025-09-20). It is a NeRF method (Nerfacto in nerfstudio, density-based score distillation from a 3D diffusion prior), not a Gaussian splat method. I found no 3DGS port (unverified, one search).

| Method (Nerfbusters captures) | PSNR | SSIM | LPIPS | Coverage |
|---|---|---|---|---|
| Nerfacto | 17.00 | 0.5267 | 0.3800 | 0.896 |
| + visibility loss | 17.81 | 0.5538 | 0.3432 | 0.854 |
| + Nerfbusters (DSDS) | 17.99 | 0.6060 | 0.2496 | 0.630 |

The paper says it deletes floaters, so coverage drops (0.896 to 0.630); it cleans geometry only and cannot edit texture; the prior has no semantics and removes transparent objects.

Problems for us:
- The prior is trained on voxelized ShapeNet cubes (Sec. 4.1, 4.2). ShapeNet's own terms are research-only, I believe, but I did not read them, so whether the released diffusion weights can be used commercially is unverified. Treat the weights as unclear until someone reads the ShapeNet terms.
- It targets NeRF, so it does not plug into gsplat. Its gain (LPIPS 0.38 to 0.25) is comparable to Difix3D+ on 3DGS (0.33 to 0.26) but at the cost of coverage.

## Floater methods for 3DGS found by search (arXiv only; code and license NOT read)

- StableGS, arXiv 2503.18458 (dual opacity, separates geometry regularization from appearance).
- TIDI-GS, arXiv 2601.09291 (monocular depth prior plus periodic multi-view-consistency pruning, indoor).
- Low-Frequency First, arXiv 2508.02493 (Gaussian expansion, shrink, split, low-opacity removal).
- FreeSplat++, arXiv 2503.22986 (feed-forward; weighted floater removal by depth consistency).
The search results showed no repo links or licenses for any of these. I did not read their tables, so no numbers here.

## Reading for us

1. No permissive, ready-made cleaner with a published 3DGS number was found. The only license-verified permissive piece is Nerfbusters code (MIT), on NeRF, with weights of unclear terms.
2. Floaters are the lesser problem for WS30: the lift-route result had coverage 0.44 because the viewpoint is unseen, and removing floaters lowers coverage further.
3. Cheapest permissive route is already in the stack: gsplat (Apache-2.0) strategies, depth regularization from a permissive depth model, and held-out low-camera-height views. Test those before porting anything.

## Next step if recon wants it
Read the four repos' LICENSE files (one fetch each) and Tables for StableGS and TIDI-GS on a shared dataset; then draft a card of "floater pruning on or off" in gsplat on delivery_area, scored with the sealed scorer.

## Addendum: the four 3DGS floater methods, licenses and tables read (scout, 2026-12-08)

Sources: arXiv HTML of each paper (numbers copied from the page text), GitHub API and repo files for licenses.

| Method | Code | License found | Verdict for product path |
|---|---|---|---|
| StableGS (2503.18458) | `MooreThreads/StableGS` (matched by name, README has no paper link: unverified it is the paper's repo) | no LICENSE file, GitHub license field empty; vendors `diff-gaussian-rasterization_radegs` and `_taming` submodules | unusable: no grant, and RaDe-GS is non-commercial (see `collider_mesh_extraction.md`) |
| TIDI-GS (2601.09291) | none found in one GitHub search | none | unusable |
| Low-Frequency First, EFA-GS (2508.02493) | `jcwang-gh/EFA-GS` (README links the arXiv id) | `LICENSE.md` is the Inria and MPII Gaussian-Splatting License (research, evaluation use); README says follow the 3DGS license | non-commercial |
| FreeSplat++ (2503.22986) | `wangys16/FreeSplatPP` | no LICENSE; README says "The code will be released recently" | unusable, no code |

Name collision: `zyl123456aB/StableGS` is MIT but is a different paper ("Geometric Probing ... Sparse-View 3DGS", ECCV 2026) and says its 3DGS base stays non-commercial. Do not cite it as StableGS.

Published numbers (all against a 3DGS baseline, so the gain is the idea, not a drop-in):
- StableGS Table 1, Tanks and Temples PSNR / SSIM / LPIPS: 3DGS 23.933 / 0.8562 / 0.1697, StableGS 24.196 / 0.8590 / 0.1610; Mip-NeRF 360 indoor 31.160 to 31.542 PSNR. A gain of 0.26 dB and 0.009 LPIPS on T&T: small.
- EFA-GS Table II (RWLQ, low-quality initialization) PSNR: vanilla 3DGS 27.71, EFA-GS(3DGS) 28.70, Mip-splatting 26.67, EFA-GS(Mip) 28.35. Table I: with noisy initialization the test PSNR drop on kitchen falls from 3.64 (Mip-splatting) to 1.75.
- TIDI-GS: scenes are Auditorium, Ballroom, Church, Museum (T&T) and Room (Mip-NeRF 360); I did not extract a table.
- None reports coverage, so the cost seen with Nerfbusters (coverage 0.90 to 0.63) is unmeasured for these.

Reading: all four are 3DGS-based and none gives a permissive path, which confirms ranking 3 above (gsplat-native regularization). The ideas are small enough to reimplement inside gsplat (Apache-2.0) from the papers: EFA-GS shrink and low-opacity removal on noisy init, StableGS opacity split. A reimplementation must not copy their code.

## For rnd
Add to the novel-view row: Nerfbusters, code MIT, NeRF only, ShapeNet-trained prior (weights terms unverified); LPIPS 0.38 to 0.25, coverage 0.90 to 0.63 (paper Table 1).

## Addendum 2026-12-08: the built-in gsplat route, flags read from source

`examples/simple_trainer.py` (main, read raw): `opacity_reg` and `scale_reg` default 0.0 (lines 212 and 214), imported from gsplat's loss helpers. `depth_loss` is off by default, marked "experimental", weight `depth_lambda` 1e-2, and queries depth at sparse COLMAP points through grid_sample, so it is a sparse-point loss, not a dense depth prior. No published number exists for these flags at novel heights. Draft card: `cards/gsplat-regularizers-lowheight.json` (scorer and held-out robot-height split left TODO).
