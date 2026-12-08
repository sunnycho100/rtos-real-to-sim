# SmolVLA license chain (scout, 2026-12-08)

Question: is SmolVLA, the only small VLA with an Apache label, Apache all the way down?

Read from Hugging Face model cards (page summarizer, so the license lines are unverified verbatim):
- lerobot/smolvla_base: license apache-2.0. Model tree base: HuggingFaceTB/SmolLM2-360M, finetuned from HuggingFaceTB/SmolVLM2-500M-Video-Instruct. Names no pretraining datasets ("community datasets") and no LIBERO checkpoint.
- HuggingFaceTB/SmolVLM2-500M-Video-Instruct: apache-2.0; "We release the SmolVLM2 checkpoints under the Apache 2.0 license." Built on SigLIP (encoder), SmolLM2 (decoder), Idefics3 architecture. Ten training datasets listed (LLaVA-OneVision, M4-Instruct, FineVideo, ShareGPT4Video and others), licenses not stated.
- HuggingFaceTB/SmolLM2-360M: apache-2.0.
- google/siglip-so400m-patch14-384: apache-2.0. I did not confirm SmolVLM2 uses this exact SigLIP variant.

Result: every model card in the chain says Apache-2.0, so SmolVLA weights are as clean as any VLA we have found (pi0.5 is Gemma terms, OFT sits on Llama 2).

Not checked: licenses of the SmolVLM2 training datasets (several are generated with other LLMs or scraped video, so data terms may not be Apache), the SmolVLA community pretraining datasets, and the LIBERO dataset `lerobot/libero`.
