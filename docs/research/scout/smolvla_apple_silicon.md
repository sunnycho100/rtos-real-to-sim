# SmolVLA on the Mac mini (Apple silicon): what runs and what does not

Date 2026-12-08. For minilab. Nothing was run; all numbers are from the sources below.

## Findings

- Model: `lerobot/smolvla_base`, 0.5B parameters, license apache-2.0 on the model card (read). The base VLM is a finetune of HuggingFaceTB/SmolVLM2-500M-Video-Instruct; its license is not stated on the card (unverified).
- The LeRobot LIBERO page (docs/lerobot/libero) says "LIBERO requires Linux (`sys_platform == 'linux'`)". So `lerobot-eval --env.type=libero` cannot run on the mini. Only policy inference can be tested there; the LIBERO rollout stays on CHTC (or a Linux box).
- MPS works for SmolVLA in LeRobot: GitHub issue huggingface/lerobot#2374 shows `--policy_device=mps` on macOS 15 arm64 through the async policy server (setup only, no latency).
- Latency, self-reported by port authors, one 50-action chunk:
  - mlx-smolvla (PyPI, HF forum post), Apple M5 Pro, fp32: MLX 110.75 ms median, PyTorch MPS 204.58 ms. Loopback tested only; no task success validated.
  - tokimoa/smolvla-mlx model card (hardware not confirmed): MLX 160 ms, MPS 263 ms, PyTorch CPU 5,835 ms.
  - Our M4 with 16 GB, shared with ECM, is not an M5 Pro; expect slower. Unmeasured.
- Reference for LIBERO on small edge hardware: arXiv 2609.14146 reports SmolVLA on LIBERO-Object on a Jetson Orin Nano at 353 to 457 ms median inference (read from a search summary, unverified).
- Published SmolVLA LIBERO average: 87.3 (0.45B) and 88.75 (2.25B), see `vla_libero.md`.

## What minilab can do on the mini

1. Install `lerobot[smolvla]`, load `smolvla_base` on `mps`, time `select_action` on a recorded frame (10 warm runs, median). Predict 200 to 500 ms per chunk on the M4; CPU in seconds.
2. Offline action error on the `lerobot/libero` dataset (1.9 GB, MP4) against ground-truth actions, to compare checkpoints without a simulator. This is not a success rate and should not be reported as one.
3. Success rate on LIBERO stays with manip on CHTC.

## Pitfalls

- Camera names must be renamed to `camera1` to `camera3` (`--rename_map`) or loading fails with a feature mismatch.
- Keep to 4 processes and watch memory: ECM shares the 16 GB.
- Fine-tuning is out of reach on the mini (docs: about 4 hours for 20k steps on one A100).

Sources: https://huggingface.co/lerobot/smolvla_base, https://huggingface.co/docs/lerobot/smolvla, https://huggingface.co/docs/lerobot/libero, https://pypi.org/project/mlx-smolvla/, https://discuss.huggingface.co/t/mlx-smolvla-smolvla-checkpoint-execution-and-validation-on-apple-silicon/179927, https://huggingface.co/tokimoa/smolvla-mlx, https://github.com/huggingface/lerobot/issues/2374
