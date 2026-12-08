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

## Addendum 2026-12-08: rollouts per hour on the M4 mini, from measured inference and a bracketed sim cost

Measured on the mini (M4, 16 GB, ECM running alongside), `lerobot/smolvla_libero` (chunk 50, `n_action_steps` 10, `num_steps` 10, two 256x256 cameras, random inputs, no rendering). Script `scripts/smolvla_rollout_timing.py`, output `scripts/smolvla_rollout_timing_output.txt`, 101 calls on MPS and 31 on CPU:

| Device | One forward pass (per 10 env steps) | Mean per env step | Load |
|---|---|---|---|
| MPS | 0.292 s median (first call 0.42 s) | 30.7 ms | 2.6 s |
| CPU | 8.56 s median | 857 ms | 2.8 s |

This agrees with minilab card `20261208-02-smolvla-mps-speed` (MPS 0.395 s per chunk with the base checkpoint, CPU 12.8 s; the gap is load from ECM and 10 against 50 action steps). MPS is about 29 times faster than CPU. Minilab card 16 shows 2 to 3 denoising steps cut the pass to 0.21 s offline (closed loop untested), so MPS has about 30 percent of headroom left.

Sim cost is not measured. LIBERO does not install on the mini through LeRobot (docs: Linux only), and nothing here renders. As a floor, a physics-only Panda scene (stock Menagerie, 25 `mj_step` per control step, `scripts/mujoco_ctrl_step_time.py`) costs 0.24 ms per control step, so physics is negligible and the sim cost is robosuite Python overhead plus two camera renders. No published per-step figure found (a search turned up none; StarVLA trace quotes about 0.4 ms per render, one secondary source, unverified). I bracket it at 10 to 50 ms per env step and say so; the true value is the one number a LIBERO smoke on the mini would settle.

Episode caps from LeRobot `sim/integrations/libero.py`: spatial 280, object 280, goal 300, libero_10 520 steps, control 20 Hz. Rollouts per hour, assuming every episode runs to its cap (worst case; successes end earlier, so real rates are somewhat higher), one process:

| Suite | MPS, sim 10 ms | MPS, sim 50 ms | CPU (either) |
|---|---|---|---|
| Spatial (280) | 328 per hour | 162 per hour | 14 to 15 per hour |
| libero_10 (520) | 177 per hour | 87 per hour | 8 per hour |

Answer for 100+ episodes per policy: **inference fits on the mini through MPS** (100 Spatial episodes take about 0.3 to 0.6 h, 150 take 0.5 to 0.9 h; all four suites at 100 each about 2 to 4 h). **CPU does not fit**: 100 Spatial episodes take about 7 h and libero_10 about 12 h, and it would block ECM. The gate is not speed but whether LIBERO (robosuite, MuJoCo, an offscreen renderer) installs and renders on arm64 macOS; that is unverified, and until a smoke episode runs, the plan is CHTC. The pi0.5 reference stays on CHTC either way (no MPS number read for it). Memory: 3.45 GB per process (minilab card 02), so one MPS process beside ECM is fine; parallel MPS processes share one GPU and I did not test whether they scale.

Pairs with `libero_trial_power_output.txt`: 100 per policy gives power about 0.8 against SmolVLA at 87, 150 at 90.
