# Fixing novel-view artifacts in splats: Difix3D+ numbers and license

Scope: recon's WS30 result (lpips 0.74 from two fixed cameras, `experiments/rnd/20261208-01-ws30-lift-route`) says the gap is the viewpoint. This note asks whether a single-step diffusion cleaner can close part of it, and whether we may ship it. Dated 2026-12-08.

## Published numbers (Difix3D+, arXiv 2503.01774, HTML v1, Tables 2 to 5, read via a page summarizer; spot-check one cell before citing)

Novel views, per-scene:

| Dataset | Base | PSNR | LPIPS | FID | + Difix3D+ PSNR | LPIPS | FID |
|---|---|---|---|---|---|---|---|
| Nerfbusters | 3DGS | 17.66 | 0.3265 | 113.84 | 18.51 | 0.2637 | 41.77 |
| DL3DV | 3DGS | 17.18 | 0.3835 | 107.23 | 17.99 | 0.2932 | 40.86 |
| Nerfbusters | Nerfacto | 17.29 | 0.4021 | 134.65 | 18.32 | 0.2789 | 49.44 |
| Real driving scenes | Nerfacto | 19.95 | 0.5300 | 91.38 | 21.75 | 0.4016 | 73.08 |

Ablation (Table 4, Nerfbusters, Nerfacto): the cleaner alone, with no 3D update, takes LPIPS from 0.4021 to 0.2996 and FID from 134.65 to 49.87 but PSNR only 17.29 to 17.40. The gain in PSNR comes from distilling the cleaned views back into the 3D model. Cost: about 76 ms per view on an A100 as a post-render step; fine-tuning "a few hours" on one consumer GPU (card and memory not stated).

Reading for us: gains are about 0.4 to 0.9 dB PSNR and 0.06 to 0.09 LPIPS on 3DGS at held-out views near the capture. WS30 is far from that regime (two fixed cameras, the OUT view is a different viewpoint, coverage 0.44), so expect a smaller relative gain; the cleaner repairs artifacts, it does not invent missing structure.

## License (read from the repo, nv-tlabs/Difix3D, `LICENSE.txt`)

- NVIDIA License: section 3.3 says the Work and derivatives may only be used non-commercially (NVIDIA exempt).
- The file also carries the Stability AI Community License (the base model is Stable Diffusion): research, non-commercial and limited commercial use; registration needed, and licenses end above US $1M annual revenue.
- Verdict: not product path. At most `"NC-internal"` under `sim/rnd/nc/`. Weights' own model card not opened (unverified).

## Not opened

LPIPS in Difix3D+ is the paper's own; ours uses compare_eval, so numbers are not comparable across. Permissive alternatives (a self-trained cleaner, or multi-view regularisers inside gsplat) were not searched in this run.

## For rnd
- Add Difix3D+ to the alternatives list as an NC-internal appearance baseline for novel views. If rnd wants a test: take the WS30 OUT-view render, run Difix single step (76 ms), rescore with compare_eval; prediction lpips 0.74 to about 0.60 (0.50 to 0.74), coverage unchanged because the cleaner does not fill black regions much. One variable: the cleaner on or off.
- Product path needs a permissive cleaner; scout next run.
