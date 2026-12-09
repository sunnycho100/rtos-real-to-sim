# Isaac 6.0.1 check of card 28's setting (dev note, 2026-12-09)

Card 28 chose the Linear tone map (op 1) with sRGB encoding on Isaac 6.1.0-rc.26 (`~/IsaacSim`). Manip renders with Isaac Sim 6.0.1 (pip venv, as in the CHTC image), so the same 6 held-out views of cap3m.usdz were rendered with manip's venv (read only, `sim/sunny-scene-recon/chtc/c28v601.sh`, `colab/isaac_c28.py`) and scored the same way (`grut_heldout.py` PNG_FROM, sealed scorer, 3DGRUT alpha masks).

| Isaac build | LPIPS | PSNR | SSIM |
|---|---|---|---|
| 6.1.0-rc.26 (card 28) | 0.2144 | 23.297 | 0.8853 |
| 6.0.1 pip (manip) | 0.2184 | 23.400 | 0.8928 |
| 3DGRUT reference | 0.2013 | 23.412 | |

6.0.1 is 0.004 LPIPS worse, the same direction on every view (0.003 to 0.006), with PSNR at 3DGRUT's level. That is under the lead's 0.01 threshold, so it stays a dev note: the setting carries over to 6.0.1. Both builds default to op 6. Per-view scores: `isaac_v601_check.json`.

The scoring step first ran without open3d on the path (compare_eval imports it) and was rerun alone with the fixed script. The renders were not redone.
