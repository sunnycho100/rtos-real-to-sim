# X-VLA on LIBERO: published numbers, license, cost

Date 2026-12-08. Scout, Mac mini. For manip (third small VLA beside pi0.5 and SmolVLA). Success in percent. All pages were read through a summarizer (WebFetch), so quotes are not verbatim.

## Published numbers (paper arXiv 2510.10274, Table 2)

| Method | Size | Spatial | Object | Goal | Long | Avg |
|---|---|---|---|---|---|---|
| X-VLA | 0.9B | 98.2 | 98.6 | 97.8 | 97.6 | 98.1 |
| pi0 | 3B | 96.8 | 98.8 | 95.8 | 85.2 | 94.1 |
| OpenVLA-OFT | 7B | 97.6 | 98.4 | 97.9 | 94.5 | 97.1 |
| SmolVLA | 2B | 93.0 | 94.0 | 91.0 | 77.0 | 88.8 |
| GR00T-N1 | 3B | 94.4 | 97.6 | 93.0 | 90.6 | 93.9 |

pi0.5 is not in the table. The Long value matches Table 5 "Single-domain FT" (97.6), so the table is most likely one fine-tune per suite; Table 5 also lists a multi-domain fine-tune (Libero, Bridge, Calvin) at Long 98.1. The last 26,584 characters of the HTML were not read.

## Disagreement to resolve before citing

The GitHub README (2toinf/X-VLA, "Available Pre-trained Models") lists the per-suite LoRA adapters at Spatial 96.2, Object 96.0, Goal 94.4, Long 83.2, and the full checkpoint `2toINF/X-VLA-Libero` at 98.1 (no per-suite split). So the paper's 98.1 average belongs to the full fine-tune; the LoRA adapters are about 1.5 to 14 points lower, most on Long. The README also says converting to the HF format costs about 1 point. A card should pin the checkpoint and expect the README figures, not the paper's, if it uses an adapter.

## License and cost

- Code and checkpoint: Apache-2.0 (README sentence and HF model card field `apache-2.0`; the LICENSE file text was not opened).
- Backbone: fine-tuned from `microsoft/Florence-2-large`, HF license field `mit`. So no Gemma or Llama terms, unlike pi0.5 and OpenVLA-OFT. This is the cleanest license chain of the LIBERO-capable VLAs we have read.
- 0.9B parameters, F32 safetensors. No VRAM figure is stated; at 0.9B F32 the weights are about 3.6 GB (our arithmetic), so inference fits the mini's memory but CUDA is the tested path (Intel XPU also listed). Whether it runs on Apple silicon is unknown.
- Eval is client and server: `python -m deploy --model_path 2toINF/X-VLA-Libero --port 8000`, then POST to `/act` with `proprio`, `language_instruction`, `image0`, `domain_id`, `steps`. The LIBERO client README and `preprocess.md` were not read.

## Pitfalls

- The README points to issues #2 and #15 for converting relative to absolute actions; the LIBERO eval needs that preprocessing, which is the likeliest source of a gap from the paper.
- The HF card's usage snippet loads the WidowX repo id, not Libero; check the id.
- A comparison with SmolVLA must use one harness: this paper's SmolVLA row (88.8, 2B) is not the SmolVLA paper's 87.3 (0.45B) or 88.75 (2.25B).

## Unverified

Weight license of the Libero checkpoint beyond the model card field, the LICENSE text, VRAM and speed, Apple silicon, and the unread tail of the paper.
