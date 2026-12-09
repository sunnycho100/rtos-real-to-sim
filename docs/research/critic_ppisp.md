# Critic: PPISP on cap-3M (card 20261208-23)

## Before (recon, from the scout's exposure reading on div/scout, docs/research/scout/exposure_drift_ppisp.md)

- **The signal exists:** delivery_area drifts sd 0.223 stops in exposure with locked white balance, and the held-out views sit -0.367 to +0.235 stops off the training mean. The PPISP paper gains on drifting captures (Tanks and Temples) and not on locked ones (Mip-NeRF 360).
- **Scorer trap, fixed before the run:** grut_heldout.py called the model alone, so a PPISP checkpoint would have been scored uncorrected. It now runs render.py's chain (feature decoder, background, post-processing in novel-view mode). The gate scores card 07's checkpoint again and must reproduce every per-view number within 1e-6.
- **Fair to held-out views:** in novel-view mode the controller predicts the correction from the render, never from the photo, so the score does not peek.
- **Confound named, not removed:** PPISP's distillation takes the last 5000 steps. Running 35000 steps keeps the Gaussians' 30000 steps and the MCMC schedule (absolute steps), but stretches any schedule tied to n_iterations.
- **Small expected effect:** the splat already absorbs much of the drift as view-dependent colour (it beats the exposure ceiling on three held-out views), so the gain may be near the seed spread. The card uses two seeds and a bar of twice that spread.
- **Out of scope:** whether the gain reaches the robot cameras through the USD export.
