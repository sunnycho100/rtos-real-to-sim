# Pi3 and Pi3X weight license

Date 2026-12-08. Scout, Mac mini. For recon and rnd. Closes the "Pi3 weight license not read" gap in `poses_feedforward.md` (Pi3 87.3 AUC30 on ETH3D, above MapAnything 77.4 and VGGT 80.8).

## Finding

Pi3 and Pi3X weights are non-commercial. Treat them as NC-internal, like VGGT-class NC checkpoints.

| Source (raw, fetched 2026-12-08) | What it says |
|---|---|
| github.com/yyfz/Pi3 README, section "License" (lines 209 to 217) | Code: BSD 3-Clause, commercial use permitted. Model weights (Pi3 and Pi3X): CC BY-NC 4.0, "Strictly Non-Commercial"; "Due to the nature of the training datasets" weights are restricted to non-commercial research and education; redistribution must keep the restriction. |
| GitHub API, repo license | BSD-3-Clause (code only). |
| huggingface.co/yyfz233/Pi3, API tag and card | Tag `license:bsd-2-clause`. Card text: "For academic use, this project is licensed under the 2-clause BSD License ... For commercial use, please contact the authors." |

The Hugging Face tag (BSD-2) and the GitHub README (CC BY-NC 4.0 for weights) disagree. The README is newer (it mentions Pi3X, released 2025-12-28; the HF Pi3 record was last modified 2025-07-19) and states the stricter, specific term, and the HF card itself requires contacting the authors for commercial use. Follow the stricter reading. I did not open the Pi3X HF card (unverified; the README groups it with Pi3).

## Consequence

- Pi3 cannot be the product-path pose initialiser. Only the Apache MapAnything checkpoint (`facebook/map-anything-apache`) stays permissive, which keeps `cards/mapanything-apache-eth3d-poses.json` as the one open permissive pose test.
- Pi3 is still useful as an NC-internal upper reference on ETH3D (87.3 AUC30 in the DA3 paper, see `poses_feedforward.md`), under `sim/rnd/nc/`, if recon wants to know how much the Apache checkpoint gives up.
- The BSD-2 tag must not be copied into `alternatives.md` as the weight license.
- Dependencies: `requirements.txt` lists only torch, numpy, pillow, opencv, plyfile, huggingface_hub, safetensors (no extra weight downloads named there; the DINOv2 backbone license inside the checkpoint was not checked).

## Addendum: Pi3X card read (2026-12-08)

HF API for yyfz233/Pi3X (raw JSON, last modified 2026-03-11): tag and cardData `license: cc-by-nc-4.0`, ungated. Its README (raw) says "Model Weights: CC BY-NC 4.0 (Strictly Non-Commercial)". So Pi3X agrees with the GitHub README and is NC-internal. Only the older Pi3 record (last modified 2025-07-19) still carries the BSD-2 tag, which is stale next to these two. The repo LICENSE file (raw) is BSD-3-Clause text and covers code only.

## Unverified

Any author reply on commercial terms; the backbone license of the encoder weights.
