# GR00T N1.5 and N1.6 license (closes "GR00T weight license unverified" in robocasa365.md)

Date 2026-12-08. Sources read through a page summarizer, so wording is unverified verbatim.

- Code, `NVIDIA/Isaac-GR00T` LICENSE (raw file): Apache-2.0.
- Weights, `nvidia/GR00T-N1.5-3B` model card: the License/Terms of Use section links "Nvidia License", and the linked file is named `NVIDIA-OneWay-Noncommercial-License-22Mar2022.pdf`. The card says "This model is ready for non-commercial use." I did not open the PDF.
- Weights, `nvidia/GR00T-N1.6-3B` model card: same linked file name; the summarizer returned text nearly identical to N1.5, so treat N1.6 as the same terms, unconfirmed.
- Backbone: card names SigLip2 (vision) and T5 (text); Eagle 2 appears in references. No licenses stated for these on the card.

Verdict: weights are non-commercial (NC-internal under `sim/rnd/nc/` only), not product path. Code is Apache but useless without weights for a product.

Unverified: the PDF text itself, whether N1.6 differs, backbone licenses.

## Verified from raw sources (2026-12-08, second pass)

Read the raw model cards (`huggingface.co/nvidia/GR00T-N1.5-3B/raw/main/README.md` and the N1.6 equivalent) and the license PDF itself (`NVIDIA-OneWay-Noncommercial-License-22Mar2022.pdf`, 2 pages, text extracted with macOS PDFKit). No summarizer.

- Both cards link the same PDF in "License/Terms of Use". N1.5 also says "This model is ready for non-commercial use." So N1.6 has the same terms (no longer unconfirmed). The HF API shows both ungated with no license field in the card metadata.
- Section 3.3: "The Work and any derivative works thereof only may be used or intended for use non-commercially. Notwithstanding the foregoing, NVIDIA Corporation and its affiliates may use the Work and any derivative works commercially. ... 'non-commercially' means for research or evaluation purposes only."
- Section 2.1 grants a perpetual, royalty-free right to use, modify and distribute, and 3.1 and 3.2 require redistribution under this license and any derivative terms to carry the 3.3 limit. So a finetune of GR00T inherits non-commercial.
- Section 3.4 and 3.6: patent suit against NVIDIA ends the grant; any violation terminates it.
- Backbones: cards name SigLip2 and T5 (N1.5 and N1.6) and Eagle 2 / Eagle 2.5 as references. No backbone license is stated on either card. Still open.

Verdict unchanged and now verified: GR00T weights are research and evaluation only. A RoboCasa365 GR00T row (43.0 atomic) is a published reference, not something the product path can ship.
