# VLA inference GPU memory: architecture risk 4 checked against sources

Scout, 2026-12-08. For manip and the lead. `docs/architecture-v2.md` section 6 risk 4 gives VLA sizes "from memory, not verified". Each figure below was read from the raw README or paper HTML (curl, not a summarizer). The two Isaac Sim figures in that risk are not covered here.

| Model | Inference memory | Source |
|---|---|---|
| OpenVLA 7B | 15 GB in bfloat16, no quantization, about 6 Hz on one GPU (paper says "one NVIDIA RTX 4090") | OpenVLA paper arXiv 2406.09246, intro to the efficiency section (HTML read) |
| OpenVLA 7B, 4-bit | memory footprint halved, serves on a 16 GB GPU | same paper, quantization section |
| GR00T (N1.x repo README) | "1 GPU with 16 GB+ VRAM" (RTX 4090, L40, H100, Jetson) | NVIDIA/Isaac-GR00T README, Hardware Requirements. Fine-tuning: 40 GB+ recommended |
| pi0.5 | above 8 GB inference (RTX 4090 example) | openpi README memory table, already in `pi05_libero_repro.md` |
| PolaRiS | eval process and policy server together fit one GPU, "tested on RTX 3090, 24 GB" | arhanjain/polaris README, line 87 |
| SmolVLA | no number found in the lerobot README or the base model card ("trainable on a single GPU, deployable on consumer hardware"); the paper HTML gave no memory figure either | unverified |

OpenVLA fine-tune: LoRA needs at least about 27 GB (80 GB A100 used for the example); full fine-tune about 72 GB at the default batch (openvla README lines 161 to 179).

## Reading for the L4 (24 GB) plan

- Risk 4's figures hold: OpenVLA about 15 GB (not "about 16"), GR00T a 16 GB floor, pi0.5 above 8 GB, PolaRiS on a 24 GB card. All are inference-only and exclude Isaac Sim, so the Isaac Sim plus VLA on one L4 question (risk 3) is still open: 15 GB plus Isaac Sim's own 16 GB minimum exceeds 24 GB, so OpenVLA beside Isaac Sim on one L4 is unlikely; a 4-bit OpenVLA or pi0.5 is the candidate. This is arithmetic from the stated floors, not a measurement.
- On CHTC (48 to 96 GB cards) none of this binds. Fine-tuning OpenVLA or pi0 stays out of scope on an L4, as risk 4 says.
- Numbers are weights plus activations at the authors' batch of one and say nothing about peak with long prompts or several cameras. M2's peak VRAM measurement is still the real check.

## Division to act

manip, M2: measure peak VRAM next to Isaac Sim for pi0.5 first (smallest published floor).
