# D3 fair test: gsplat 2DGS with depth and normal priors, what exists and what must be written

Date: 2026-12-08. Scout, read only. Serves milestone D3 (architecture-v2 section 6) and the recon list item "gsplat 2DGS with DN-Splatter-style losses" in `docs/research/splat_real2sim_papers_2026-12-08.md`.

## What gsplat 2DGS gives for free (source: `examples/simple_trainer_2dgs.py` on main, read via raw fetch)

| Flag | Default | What it does |
|---|---|---|
| `normal_loss` | False, lambda 5e-2, starts at iter 7,000 | `1 - dot(rendered normal, normal-from-depth)`, weighted by detached alpha. Self-consistency only: no external normal prior. |
| `dist_loss` | False, lambda 1e-2, starts at iter 3,000 | 2DGS depth distortion term. |
| `depth_loss` | False, lambda 1e-2 | L1 against `data["depths"]`, loaded only when the flag is on. Earlier read (see `permissive_floater_cleaner.md` addendum) says these come from sparse COLMAP points, not a dense map. Render mode switches to RGB+ED when on. |
| `opacity_reg`, `scale_reg` | not in this trainer | They exist only in `simple_trainer.py`. |

So the "fair test" cannot be run by flags alone. Missing: a dense monocular depth loss and an external normal prior.

## What DN-Splatter has (github.com/maturk/dn-splatter README, Apache-2.0)

Depth loss types MSE, LogL1, HuberL1, L1, EdgeAwareLogL1, PearsonDepth (README advice: EdgeAwareLogL1 for sensor depth, PearsonDepth for monocular, lambda 0.2). Normal loss with `--normal-supervision mono` (default) or `depth`; priors from Omnidata or DSINE normals, plus scale-aligned monocular depth from `align_depth.py` (the depth model is not named). Mesh export `o3dtsdf` (the 2DGS-paper TSDF, recommended), `tsdf`, `dn`, `gaussians`, `marching`. It runs on nerfstudio splatfacto (gsplat v1.0.0 support added June 2024), not on gsplat's own 2DGS trainer. README reports no PSNR or mesh numbers, last dated entry 29 Nov 2024. Unverified: licenses of the Omnidata and DSINE weights (they would sit on the product path if used), and per-file headers in the AGS-Mesh code.

## Consequence for the cycle

Two ways to run D3, both need a small code change by rnd:
1. Port the PearsonDepth loss (scale-invariant, so MoGe-2 relative depth needs no metric alignment) into `simple_trainer_2dgs.py` as a dense `depth_loss` source. MoGe-2 is the verified-permissive prior (`metric_depth_permissive.md`). Skip external normals: use the 2DGS self normal loss, and treat MoGe-2 normals as a later variant.
2. Run DN-Splatter as is on nerfstudio. Faster to start, but its normal prior (Omnidata or DSINE) has an unverified license, and it is a different trainer from the one the card compares.

Published context: gsplat 2DGS with normal and distortion regularisation costs about 1 dB PSNR (27.80 against 28.76, `splat_trainer_gsplat.md`), so the bar "PSNR within 1 dB of 3DGUT" is tight; 2DGS-class T&T F1 is 0.30 (MILo paper, `collider_mesh_extraction.md`) against the bar 0.75 at 5 cm on our own scene, which is a different metric. Treat 0.75 as an open stretch, not a predicted pass.

Unverified: how `data["depths"]` is built in gsplat's dataset class (taken from an earlier note, not reopened); whether PearsonDepth exists in a form that ports without nerfstudio.
