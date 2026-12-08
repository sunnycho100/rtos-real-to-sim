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
| OpenVLA-OFT (Cont-L1, wrist image and proprio, filtered data) | Yes | 97.6 | 98.4 | 97.9 | 94.5 | 97.1 (per-suite checkpoints); 96.8 for the one combined checkpoint | arXiv 2502.19645 Table I (via a summarizer, spot-check one cell); openvla-oft `LIBERO.md` for the averages |

SmolVLA rows are initialised from the VLM only, with no robot pretraining (paper's note). The tables come from different papers and protocols, so rows from different sources are not strictly like for like.

## Licenses

- openpi (pi0, pi0.5 code): Apache-2.0 (LICENSE file, verified). Weight license of `gs://openpi-assets` checkpoints: unverified, check the model card before the product path.
- SmolVLA base: Apache-2.0 (Hugging Face model card tag, verified).
- OpenVLA-OFT code: MIT (LICENSE file read, Copyright Moo Jin Kim, Chelsea Finn, Percy Liang). LIBERO checkpoints (`moojink/openvla-7b-oft-finetuned-libero-*`): HF license field `mit`. The OFT card names no base model. The `openvla/openvla-7b` card says all checkpoints and the training code are MIT, lists Llama-2 as the language model, and gives no Llama terms. Llama 2 Community License (meta-llama/llama LICENSE, read via a summarizer, spot-check the clauses): royalty-free, non-exclusive, non-transferable limited license; redistribution of the materials or derivatives requires passing on a copy of the agreement and the notice line "Llama 2 is licensed under the LLAMA 2 Community License"; products above 700 million monthly active users need a separate license from Meta; the Acceptable Use Policy applies; outputs may not be used to improve another LLM. So the MIT label is not the whole story: the weights are a derivative of Llama 2, and I found no source saying the Llama terms fall away. Inference: they probably still bind, so OFT is not strictly Apache, MIT or BSD clean. Whether a robot-policy product trips the clauses is for RTOS to decide; I read no text saying Llama 2 is permissive by the project's definition. Unopened: the Prismatic repo license and the Llama 2 AUP page.

## Cost to try on 48 to 96 GB

- pi0.5 eval from the released `pi05_libero` checkpoint: openpi gives a Docker compose for the LIBERO client and policy server; inference needs above 8 GB (openpi README memory table). Full plan: `pi05_libero_repro.md`.
- OpenVLA-OFT fine-tune: about 25 GB at batch size 1, about 62 GB at batch size 8 per GPU; reported on A100 and the repo warns results vary on other GPUs.
- SmolVLA 0.45B: small enough for the mini (minilab) for inference; training cost not read.

## Pitfalls (from the repos)

- openpi: `git submodule update --init --recursive`; if EGL fails use `MUJOCO_GL=glx`; the non-Docker path needs a Python 3.8 venv.
- OpenVLA-OFT: `--center_crop True` is essential; test on the training GPU type or merge LoRA on the test device; LIBERO-Goal best at the 50K checkpoint, other suites at 150K; pinned Python 3.10.14, PyTorch 2.2.0, a transformers 4.40.1 fork.

## Not found

No RoboCasa365 or RoboLab numbers for these policies were read this run. The pi0.5 GPU memory is unverified. Last 26k characters of the OFT paper were not read.

## Addendum 2026-12-08: Llama 2 clauses read from the raw LICENSE

Source: raw.githubusercontent.com/meta-llama/llama/main/LICENSE (7,023 characters, opened directly, not a summarizer). Confirmed verbatim in substance: 1.a non-exclusive, worldwide, non-transferable, royalty-free limited license; 1.b.i pass on a copy of the agreement when distributing; 1.b.iii keep the notice "Llama 2 is licensed under the LLAMA 2 Community License, Copyright (c) Meta Platforms, Inc. All Rights Reserved." in a Notice file; 1.b.iv Acceptable Use Policy incorporated by reference; 1.b.v no use of the materials or their output to improve any other large language model; 2 a separate Meta license only if monthly active users exceeded 700 million on the Llama 2 release date. The earlier summary was accurate. Still open: whether the OFT or OpenVLA weights count as "derivative works" of Llama 2 under these terms is a legal reading, not something the files settle. The cards say MIT, the language backbone says Llama 2, so a product path should carry the Notice file and the agreement copy, or use a non-Llama VLA (pi0.5 is under the Gemma terms, SmolVLA is Apache on every card).

## Addendum 2026-12-08: openpi weight license, what the raw sources say

Read raw: openpi `README.md` (main, 23 kB) and `examples/libero/README.md` and `docs/norm_stats.md` (grep for licen/gemma/terms: no hits in any of them). The README's Model Checkpoints section lists `pi05_base`, `pi05_libero`, `pi05_droid` under `gs://openpi-assets` and states no weight license. The repo LICENSE is Apache-2.0 (code only). The only machine-readable weight tag found is the HF API record of the LeRobot port `lerobot/pi05_libero_finetuned_v044`, which carries `license:gemma` (base model `lerobot/pi05_libero_base`). That is consistent with `gemma_terms.md` (PaliGemma backbone, Gemma Terms apply). Not read: a license file inside the gs:// bucket (not browsable here), so the official PI checkpoint terms stay unconfirmed; treat the weights as Gemma Terms until PI says otherwise.
