# RoboCasa365: published numbers, license, cost

Date 2026-12-08. Scout, Mac mini. For manip (policy reference) and rnd. Success rate in percent.

Verification (2026-12-08, third pass): every number below is now read from the paper's arXiv HTML (arxiv.org/html/2603.04356): Table 1 (policies), Table 2 (foundation model), Table 4 (pretraining mixtures) and Table 8 (scene diversity, Appendix H.1). Protocol from Appendix G.2: 30 trials per task, task-dependent maximum timesteps, binary success; Table 1 is evaluated in the pretraining kitchens, Tables 2 and 4 in the 10 target kitchens. The task counts (65 atomic, 300 composite, 220 mobile) are from Section 3.

## Multi-task training, 30k human demos, language-conditioned

| Policy | Atomic | Composite-seen | Composite-unseen | Average |
|---|---|---|---|---|
| Diffusion Policy | 15.7 | 0.2 | 1.25 | 6.1 |
| pi0 | 36.3 | 5.2 | 0.7 | 15.0 |
| pi0.5 | 39.6 | 7.1 | 1.2 | 16.9 |
| GR00T N1.5 | 43.0 | 9.6 | 4.4 | 20.0 |

A later paper (Axiom-0, arXiv 2610.14155) lists pi0 as 34.6 / 6.1 / 1.1 and 14.8 overall. The leaderboard (robocasa.ai/leaderboard.html, read 2026-12-08 through a page summarizer) carries those same pi0 numbers, and shows GR00T N1.5 at 50.7 / 14.8 / 2.7 (overall 23.9), against 43.0 / 9.6 / 4.4 in the paper. Its note says the N1.5 row "reflects the RoboCasa 1.0.1 update" and was re-evaluated with a 1.5x longer horizon. So the paper and the leaderboard differ by benchmark version for pi0 and N1.5 (the pi0 row's version is inferred, not stated); pi0.5 (39.6 / 7.1 / 1.2) and Diffusion Policy (15.7 / 0.2 / 1.3) are identical in both. Check the version before comparing. Leaderboard top entries are 79.5 overall (HexaShell), 65.2 and 62.1; it lists 18 atomic, 16 composite-seen and 16 composite-unseen tasks (50 total), so it is a subset of the paper's 65 / 300 and its numbers are not paper-Table-1 numbers. Leaderboard entries are self-reported (unverified).

## Scale and pretraining findings (GR00T N1.5, paper Tables 2, 4, 8)

- 65 atomic and 300 composite tasks, 220 need mobile manipulation; 2,500 pretraining kitchens (50 layouts x 50 styles), 10 target kitchens.
- Table 2, average over atomic and composite: target-only 43.7 at 100% target data, pretrain plus fine-tune 51.1; at 10% data 21.0 against 35.9 (about 3x data efficiency, our reading). Pretraining only: 15.1 average, atomic 41.9.
- Table 8 (Appendix H.1): pretraining scenes 5, 25, 2,500 give zero-shot 29.6, 39.6, 44.7 and, after fine-tuning on 10% of atomic target data, 53.3, 56.7, 62.4. Caveat: this ablation uses MimicGen data on 17 atomic tasks only, evaluated in the 10 target kitchens.
- Table 4: human-only pretraining (Human300) 52.5 average at 100% target data against 51.1 for human plus MimicGen (Human300 + MG60); at 10% it is 40.0 against 35.9.

The scene-count result is the one that matters for us: it says kitchen variety, not only demo count, moves success. Our twins are one scene each, so a policy tested only in one twin says little about transfer.

## License and cost

- Code MIT, assets and datasets CC BY 4.0 (robocasa README, read). Backend robosuite 1.5 (MuJoCo); asset download about 10 GB; Python 3.11 conda env.
- GPU need not stated. Eval is rendering plus policy inference, so a 48 GB card is enough for pi0.5 in all likelihood (unverified).
- GR00T N1.5 and pi0.5 weight licenses: unverified.
- The README gives no eval procedure; it points to the docs site and the leaderboard (now read, see above).

## Pitfalls

- Pin the benchmark version; horizons changed in v1.0.1.
- Composite-unseen is near zero for every baseline, so it cannot separate methods at our budget; use atomic tasks.

## Not found

RoboLab numbers (not searched in this note). The 17-task list behind Table 8 and the GPU need.
