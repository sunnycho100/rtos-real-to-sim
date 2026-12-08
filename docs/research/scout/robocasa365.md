# RoboCasa365: published numbers, license, cost

Date 2026-12-08. Scout, Mac mini. For manip (policy reference) and rnd. Success rate in percent.

Source caveat: the arXiv PDF (2603.04356) exceeded the fetch size limit, so every number below comes from a third-party summary of the paper (emergentmind.com/papers/2603.04356). Treat all of it as unverified until someone reads the paper's tables. The abstract itself (arxiv.org/abs/2603.04356) confirms 365 tasks, 2,500 kitchens, over 600 h human and over 1,600 h synthetic demos.

## Multi-task training, 30k human demos, language-conditioned

| Policy | Atomic | Composite-seen | Composite-unseen | Average |
|---|---|---|---|---|
| Diffusion Policy | 15.7 | 0.2 | 1.25 | 6.1 |
| pi0 | 36.3 | 5.2 | 0.7 | 15.0 |
| pi0.5 | 39.6 | 7.1 | 1.2 | 16.9 |
| GR00T N1.5 | 43.0 | 9.6 | 4.4 | 20.0 |

A later paper (Axiom-0, arXiv 2610.14155) lists pi0 as 34.6 / 6.1 / 1.1 and 14.8 overall, so pi0 differs by source or benchmark version (unverified which). The repo notes v1.0.1 changed horizon lengths for evals, so check the version before comparing.

## Scale and pretraining findings (GR00T N1.5, summary only)

- 65 atomic and 300 composite tasks, 220 need mobile manipulation; 2,500 pretraining kitchens (50 layouts x 50 styles), 10 target kitchens.
- Target-only 43.7 at full data; pretrain plus fine-tune 51.1 (35.9 vs 21.0 at 10% data), roughly 3x data efficiency.
- Scene count: zero-shot 29.6 with 5 scenes, 44.7 with 2,500; fine-tuned 53.3 to 62.4.
- Human-only pretraining (52.5) beat human plus MimicGen (51.1) at full target data.

The scene-count result is the one that matters for us: it says kitchen variety, not only demo count, moves success. Our twins are one scene each, so a policy tested only in one twin says little about transfer.

## License and cost

- Code MIT, assets and datasets CC BY 4.0 (robocasa README, read). Backend robosuite 1.5 (MuJoCo); asset download about 10 GB; Python 3.11 conda env.
- GPU need not stated. Eval is rendering plus policy inference, so a 48 GB card is enough for pi0.5 in all likelihood (unverified).
- GR00T N1.5 and pi0.5 weight licenses: unverified.
- The README gives no eval procedure; it points to the docs site and a leaderboard at robocasa.ai/leaderboard.html (not opened).

## Pitfalls

- Pin the benchmark version; horizons changed in v1.0.1.
- Composite-unseen is near zero for every baseline, so it cannot separate methods at our budget; use atomic tasks.

## Not found

RoboLab numbers (not searched this run). Per-task trial counts. The paper's own table numbers.
