# LIBERO data and SmolVLA training-data licenses

Read 2026-12-08 through a page summarizer (clause text not checked against raw pages).

- LIBERO code: MIT, "Copyright (c) 2023 Lifelong Robot Learning" (raw LICENSE, Lifelong-Robot-Learning/LIBERO master). The task and demo files in that repo are not covered by a separate statement I read.
- `HuggingFaceVLA/libero` dataset card: metadata `license: apache-2.0`, no usage restrictions stated. The card says it was "created using LeRobot", gives no source dataset and its citation is "[More Information Needed]". So the Apache tag is the uploader's claim, with provenance unstated (whether it re-hosts the original LIBERO or OpenVLA-regenerated demos is unknown).
- `lerobot/libero`: the page was not opened (unverified). The SmolVLA base card only shows it in an inference example and does not say it was used for training.
- `lerobot/smolvla_base` card: license apache-2.0 for the model only. It names no training datasets ("community datasets") and gives no data license, so the SmolVLA community-data terms stay open.

Conclusion: for the product-path test, the LIBERO eval code is MIT and the LeRobot-format demo set is tagged Apache, but provenance is undocumented. Fine for a benchmark comparison; do not claim a clean data chain for SmolVLA weights.

## Addendum: `physical-intelligence/libero` (pi05_libero training data)

Read 2026-12-08 from the raw card (`/raw/main/README.md`) and the HF API, not a summarizer. License `cc-by-4.0`, ungated. The card says it merges Libero-Spatial, Object, Goal and 10, "taken from" `openvla/modified_libero_rlds` and converted to LeRobot format: 1,693 episodes, 273,465 frames, 40 tasks, 10 fps, 256x256 images. So the chain is original LIBERO demos, then OpenVLA's regenerated RLDS, then this copy, with CC-BY 4.0 (attribution required) stated at the last hop. The license of `openvla/modified_libero_rlds` itself was not opened (unverified). The `pi05_libero` weight license is still unread.

## Addendum 2: `openvla/modified_libero_rlds` (upstream of the pi05_libero data)

Read 2026-12-08 from the raw card and the HF API (sha 6ce6aaa, last modified 2024-09-05). License `mit`, ungated. The card says these are the four modified LIBERO datasets used in the OpenVLA fine-tuning experiments (OpenVLA paper, Appendix E) and points to the LIBERO repo for its citation. It states no other restriction. So the chain is LIBERO code MIT, then OpenVLA RLDS MIT, then `physical-intelligence/libero` CC-BY 4.0, each stated at its own hop. Limit: the card does not say whether the original LIBERO demo files carry their own terms; I read none, so the MIT tag is the re-uploader's claim. The `pi05_libero` weight license is still unread (see the Gemma entry in `gemma_terms.md`).
