# Gemma Terms of Use: read 2026-12-08

Source: `https://ai.google.dev/gemma/terms` 301-redirects to `https://gemma.ai/resources/terms/`; the fetched page's footer credits Google DeepMind and the Agreement defines "Google" as Google LLC. The fetch tool summarised the page (clause numbers below come from that summary, not a raw read), and the HF `google/gemma-2b` card (license "gemma", gated, prohibited use policy at ai.google.dev/gemma/prohibited_use_policy) agrees on the license name. Host ownership of gemma.ai is not independently confirmed.

- 3.1 Redistribution of Gemma or Model Derivatives is allowed if you pass the 3.2 use restrictions on as an enforceable term, give recipients a copy of the Agreement, mark modified files, and ship a Notice file for non-hosted distributions.
- 3.2 Use may not breach the Prohibited Use Policy (incorporated by reference) or law.
- 1.1(e) "Model Derivatives" = modifications of Gemma, works based on Gemma, and models trained on Gemma's patterns (including distillation or synthetic data). Outputs are not Model Derivatives.
- 3.3 Google claims no rights in Outputs.
- 4.5 On termination you must delete Model Derivatives.
- No royalty or field-of-use cap seen, but the terms are not OSI-style and carry a termination clause.

Reading for RTOS: pi0.5 is fine-tuned from PaliGemma (Gemma-based), so openpi weights are very likely Model Derivatives (my inference; openpi states no weight license). That means usable commercially under conditions, but not Apache, MIT or BSD. Keep it a reference baseline, not the product path. Policy text itself (prohibited uses) not read.

## Addendum 2026-12-08: pi0.5 weight license, checked on the HF API and raw cards

- `lerobot/pi05_base` (card read raw): `license: gemma`, base model `google/paligemma-3b-pt-224`, ungated. The base PaliGemma model is `gemma`, gated (manual).
- `lerobot/pi05_libero_base`: API license `gemma`, ungated, base `lerobot/pi05_base`. `lerobot/pi05_libero_finetuned_v044`: card license `gemma`, base `lerobot/pi05_libero_base`. So the LeRobot ports of the LIBERO checkpoints carry the Gemma license by chain.
- openpi (Physical-Intelligence/openpi): code LICENSE is Apache-2.0 and the README and `examples/libero/README.md` contain no license line for the `gs://openpi-assets` weights (grep for "licen" and "gemma" found nothing). The official `pi05_libero` weights therefore have no stated license of their own; the LeRobot mirrors tag them `gemma`.
- Not checked: whether the LeRobot weights are the same files as `gs://openpi-assets/checkpoints/pi05_libero` (they are a port, so they are probably converted copies, inferred).

Conclusion: treat all pi0.5 weights as Gemma Terms (conditional commercial use, not Apache, MIT or BSD). Reference baseline only, as stated above.

## Addendum 2026-12-08: raw read of the Terms page (no summarizer)

Fetched `https://ai.google.dev/gemma/terms` with curl (redirects to `gemma.ai/resources/terms/`, HTTP 200, 124,587 bytes of HTML, text extracted). Page says "Last modified: April 1, 2026". The clause numbers above (1.1(e), 3.1, 3.2, 3.3, 4.5) all match the raw text. New details:
- 1.1(e)(iii): Model Derivatives include any model trained on Gemma Outputs "to cause that model to perform similarly", including distillation and synthetic-data training. Outputs themselves are not Model Derivatives.
- 1.1(b): "Distribution" includes offering Gemma or a derivative as a hosted API. 3.1 exempts hosted services only from the Notice file; the use restrictions, agreement copy and modification notices still apply.
- 3.1 Notice text: "Gemma is provided under and subject to the Gemma Terms of Use found at gemma.ai/resources/terms".
- 3.2: Google "reserves the right to restrict (remotely or otherwise) usage" it reasonably believes violates the Agreement.
- 4.5: Google may terminate if you breach a term; on termination delete all copies of Gemma and Model Derivatives. No field-of-use cap, user threshold or royalty in the text.
- Appendix lists PaliGemma and PaliGemma 2, so the PaliGemma base of pi0.5 is covered by this page (Gemma 4 has its own license page, not read).
- Prohibited Use Policy: the URL the Terms cite (`gemma.ai/resources/prohibited_use_policy`) returned 404 on fetch. Policy text still unread.

Reading unchanged: pi0.5 weights are a Model Derivative under Gemma Terms; keep as a reference baseline, and carry the agreement copy, Notice and use restrictions if ever shipped.
