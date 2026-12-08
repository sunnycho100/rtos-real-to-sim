# VLAs on LIBERO: published numbers, licenses, cost

Date 2026-12-08. Scout, Mac mini. For manip (policy side) and minilab (SmolVLA). Success rate in percent.

## Published numbers

| Policy | Pretrained on robot data | Spatial | Object | Goal | Long | Avg | Source |
|---|---|---|---|---|---|---|---|
| Diffusion Policy | No | 78.3 | 92.5 | 68.3 | 50.5 | 72.4 | SmolVLA paper (arXiv 2506.01844) Table 2 |
| Octo 0.09B | Yes | 78.9 | 85.7 | 84.6 | 51.1 | 75.1 | same |
| OpenVLA 7B | Yes | 84.7 | 88.4 | 79.2 | 53.7 | 76.5 | same |
| pi0 (PaliGemma 3B) | No | 87 | 63 | 89 | 48 | 71.8 | same |
| pi0 3.3B | Yes | 90 | 86 | 95 | 73 | 86.0 | same |
| SmolVLA 0.24B | No | 87 | 93 | 88 | 63 | 82.75 | same |
| SmolVLA 0.45B | No | 90 | 96 | 92 | 71 | 87.3 | same |
| SmolVLA 2.25B | No | 93 | 94 | 91 | 77 | 88.75 | same |
| pi0.5 finetuned, 30k steps | Yes | 98.8 | 98.2 | 98.0 | 92.4 | 96.85 | openpi `examples/libero/README.md` |
| OpenVLA-OFT | Yes | not read | not read | not read | not read | 97.1 (per-suite checkpoints), 96.8 (one combined checkpoint) | openvla-oft `LIBERO.md` (averages only; per-suite table unverified) |

SmolVLA rows are initialised from the VLM only, with no robot pretraining (paper's note). The tables come from different papers and protocols, so rows from different sources are not strictly like for like.

## Licenses

- openpi (pi0, pi0.5 code): Apache-2.0 (LICENSE file, verified). Weight license of `gs://openpi-assets` checkpoints: unverified, check the model card before the product path.
- SmolVLA base: Apache-2.0 (Hugging Face model card tag, verified).
- OpenVLA-OFT code and checkpoints: license unverified (not opened).

## Cost to try on 48 to 96 GB

- pi0.5 eval from the released `pi05_libero` checkpoint: openpi gives a Docker compose for the LIBERO client and policy server; GPU memory not stated in the README (unverified). Fits a 48 GB card in all likelihood but check.
- OpenVLA-OFT fine-tune: about 25 GB at batch size 1, about 62 GB at batch size 8 per GPU; reported on A100 and the repo warns results vary on other GPUs.
- SmolVLA 0.45B: small enough for the mini (minilab) for inference; training cost not read.

## Pitfalls (from the repos)

- openpi: `git submodule update --init --recursive`; if EGL fails use `MUJOCO_GL=glx`; the non-Docker path needs a Python 3.8 venv.
- OpenVLA-OFT: `--center_crop True` is essential; test on the training GPU type or merge LoRA on the test device; LIBERO-Goal best at the 50K checkpoint, other suites at 150K; pinned Python 3.10.14, PyTorch 2.2.0, a transformers 4.40.1 fork.

## Not found

No RoboCasa365 or RoboLab numbers for these policies were read this run. Per-suite OpenVLA-OFT numbers and the pi0.5 GPU memory are unverified.
