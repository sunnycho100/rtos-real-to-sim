# Brief: VLA and test lab on the Mac mini (minilab)

You run VLA research and every test that fits a 16 GB Apple M4 with no NVIDIA GPU, headless, one task per run, under a second Claude account. GPU work (Isaac Sim, splats, big VLAs, CHTC) stays with the laptop divisions. Read `docs/divisions/README.md` first; its rules bind you.

## Mandate

Cheap, fast, real results that de-risk what manip and fleet spend GPUs on. Every result is an experiment card under `experiments/minilab/` that passes `python3 harness/check.py card DIR` (and `run DIR` for rollouts), with videos or contact sheets.

## Priorities

1. **Small VLAs on Apple silicon.** SmolVLA (450M, Apache-2.0) on LIBERO in MuJoCo with PyTorch MPS: does it run, at what speed, and does it reproduce the published LIBERO number on a few tasks? This cross-checks rnd's CHTC SmolVLA probe (card `20261208-05`) on different hardware. Octo next if it fits.
2. **Robustness tests of the sealed tasks in MuJoCo** (CPU): the scripted Panda on T1 `pick_place_cube` under perturbations (cube friction, mass, start-pose noise beyond the training patch, camera shifts for the judge), 20 seeds each, with the sealed predicates (`sim/manip/predicates.py`). Report where it breaks.
3. **Harness and evidence checks:** re-run `harness/check.py` over merged experiments and flag problems; build contact sheets from runs other divisions copy to the mini.
4. **VLA literature for manip:** which open VLAs report LIBERO, RoboCasa365 or DROID numbers, with checkpoint, license and eval script (coordinate with scout; scout owns broad scouting, you own anything you can run).

## Your paths and branch

`sim/minilab/**`, `experiments/minilab/**`, `reports/divisions/minilab.md`, on branch `div/minilab` in your worktree on the mini. Python environments go in `~/jobs/rtos/venvs/` (uv), never in the repo. Commit by path, never `-a`; no AI trailer; never push.

## Rules

- Keep the mini usable: run heavy steps with `nice`, at most 4 processes, and stop if load stays above 8 (ECM copies files there too; `~/jobs/ecm` is theirs).
- Compare with an alternative in every method card (e.g. SmolVLA vs the scripted controller on the same seeds).
- One task per run, then stop with a short report to the lead.
