# RoboCasa365 pi0.5 atomic: reproduction plan

Date 2026-12-08. Scout, Mac mini. For manip. Sources: robocasa docs v1.0.1 (robocasa.ai/docs/build/html/benchmarking/policy_learning_algorithms.html and multitask_learning.html, read), robocasa README, HF repo robocasa/robocasa365_checkpoints. Pages were fetched through a summarizer, so commands are quoted from its output; re-check against the page before running.

## Checkpoint and code

- Released checkpoint: `huggingface.co/robocasa/robocasa365_checkpoints`, folder `pi05_pretrain_human300/multitask_learning/75000` (pi0 and GR00T N1.5 and Diffusion Policy checkpoints sit in the same repo). Trained 75k steps, batch 64, on the Human300 pretraining soup. Repo license tag Apache-2.0, README empty. The pi0.5 weights descend from openpi weights (license unstated, see `docs/research/scout` openpi note) and PaliGemma (Gemma terms), so treat as internal reference only. File sizes not seen.
- Code: fork `github.com/robocasa-benchmark/openpi` (Apache-2.0 plus LICENSE_GEMMA.txt). The docs page names pi0 only; the pi0.5 config name in `src/openpi/training/config.py` is not confirmed (guess `pi05_robocasa_pretrain_human300`, unverified). Inference needs at least 8 GB GPU (fork README).

## Eval commands (multitask_learning page, pi0 example, swap config and dir)

```
python scripts/serve_policy.py --port=8000 policy:checkpoint \
  --policy.config=<pi05 config> --policy.dir=<ckpt>/75000
python examples/robocasa/main.py --args.port 8000 \
  --args.task_set atomic_seen --args.split pretrain --args.log_dir <ckpt>/75000
python examples/robocasa/get_eval_stats.py --dir <ckpt>/75000
```

Task sets `atomic_seen`, `composite_seen`, `composite_unseen`; split `pretrain` (the published numbers are in pretraining kitchens). Run `atomic_seen` only.

## Expected number

Docs table, same as paper Table 1: Diffusion Policy 15.7, pi0 34.6, pi0.5 39.6, GR00T N1.5 43.0 on atomic seen. The docs say pi0 34.6, which resolves the earlier mismatch: paper-era 36.3 against docs and the later paper 34.6. Use 34.6 for pi0.

## Pitfalls

- Version: v1.0.1 (2026-05-12) changed horizons by 1.5x and the README says to evaluate on the latest. Unknown whether the released checkpoints' numbers were produced before or after; if the result lands low, rerun on v1.0.
- Trial count is not in the docs; the paper says 30 per task (Appendix G.2), 65 atomic tasks, so about 1,950 episodes. Rendering, not inference, will dominate wall time.
- Setup: conda Python 3.11, robosuite master, `python -m robocasa.scripts.download_kitchen_assets` (about 10 GB). Needs EGL or an equivalent headless GL on CHTC (untested).
- Fork may need JAX plus a GPU build; match `XLA_PYTHON_CLIENT_MEM_FRACTION` from the docs.

## For the card

`cards/pi05-robocasa365-atomic.json`: fill checkpoint path above, task_set atomic_seen, split pretrain, trials 30 per task. Budget of 240 GPU minutes is a guess; measure one task first.

## Addendum 2026-12-08: config name and checkpoint layout read

Sources: HF tree API for `robocasa/robocasa365_checkpoints/pi05_pretrain_human300/multitask_learning/75000` and `src/openpi/training/config.py` in `robocasa-benchmark/openpi` (both read through a summarizer, so unverified against the raw text).

- The pi0.5 config is `pi05_pretrain_human300` (not the guessed `pi05_robocasa_pretrain_human300`). It is the only pi0.5 config for the pretraining soup; pi0 configs use the `pi0_robocasa_*` prefix. Settings: pi05 flag, max_token_len 200, init from the pi05 base, peak LR 2.5e-5 with cosine decay over 100k steps, batch 64. The config trains 100k steps but the released folder is step 75000.
- The checkpoint folder holds `_CHECKPOINT_METADATA` (426 bytes) and the directories `assets`, `params`, `train_state`. Per-file sizes were not returned for the directories, so total size is still unknown. `train_state` is optimizer state and is not needed for serving, so a partial download of `params` and `assets` should do (untested).
- Serve command therefore: `--policy.config=pi05_pretrain_human300 --policy.dir=<ckpt>/75000`.

## Addendum 2026-12-08 (2): checkpoint size measured from the HF API

Source: `https://huggingface.co/api/models/robocasa/robocasa365_checkpoints/tree/main/pi05_pretrain_human300/multitask_learning/75000?recursive=true` (raw JSON, 55 entries, file sizes summed per top-level folder).

- `params`: 12.44 GB. `train_state`: 32.28 GB. `assets`: one file, `norm_stats.json`, 3,208 bytes.
- So a serving download is about 12.4 GB; the full folder is about 44.7 GB. Skip `train_state` (optimizer state, untested but not needed to serve).
- Fits the 96 GB card with room: 12.4 GB of params is a ~3B-parameter bf16 model's worth, so serving should need well under 24 GB (inference estimate, not measured).
