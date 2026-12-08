# Coordinated carry: published numbers for CooHOI and COLA (scout, 2026-12-08)

For the fleet division. "V" = read from the paper's HTML this run. Nothing was run. This adds numbers to the carry rows of `docs/research/coordination_methods_2026-10-31.md`.

## CooHOI (arXiv 2406.14558, Isaac Gym, two humanoids carry a box). V

Table 1, success rate and final placement precision:

| Agents | Method | Weight kg | Distance m | Success % | Precision cm |
|---|---|---|---|---|---|
| 1 | InterPhys | 5 to 26 | 1 to 10 | 94.3 | 8.3 |
| 1 | CooHOI + weight augmentation | 2 to 26 | 1 to 20 | 93.98 | 4.8 |
| 1 | CooHOI | 2 to 13 | 1 to 20 | 96.48 | 6.9 |
| 2 | From scratch | 15 to 40 | 2 to 20 | 0 | n/a |
| 2 | CooHOI | 15 to 40 | 2 to 20 | 89.54 | 3.86 |

Table 2 (objects): table 97.07, armchair 97.26, high stool 99.21 (one agent); sofa 84.17 with two agents (precision 10.12 cm).
Table 4 (observation noise, Gaussian std): one agent 10 kg falls from 96.85 (0) to 60.03 (std 3) and 48.48 (std 4); two agents 20 kg fall only from 90.33 to 79.93 (std 4). Pairs are more robust to noise than a single carrier.
Text only: one agent handles about 13 kg and falls to 30% at 20 kg; the paper mentions a four-person test with no numbers.

Use for fleet: a head-to-head target for our door_team or carry scenario is 89.5% success, 3.9 cm precision for two agents on 15 to 40 kg. Pitfalls: Isaac Gym only; the repo has no license (see the coordination doc), so it stays an internal reference; the baseline "from scratch" scoring 0 shows the AMP single-agent skill stage is what matters.

## COLA (arXiv 2510.14293, Isaac Lab, one G1 co-carries with a human). V

No success rate is reported; the metric is how well the robot follows a human partner. Simulation, Table III (lower is better):

| Method | Lin. vel. error m/s | Ang. vel. error rad/s | Avg. interaction force N |
|---|---|---|---|
| Explicit goal estimation | 0.235 | 0.335 | 19.07 |
| Transformer | 0.178 | 0.310 | 19.38 |
| COLA-F | 0.109 | 0.118 | 14.58 |
| COLA-L | 0.102 | 0.098 | 12.30 |

Abstract says human effort drops 24.7% in simulation; the introduction says 31.47% (the paper contradicts itself). User study with 23 participants, 1 to 5 scale: height tracking 3.96 against 2.96 (locomotion policy) and 3.09 (vanilla MLP); smoothness 3.96 against 2.61 and 3.09. Objects 3 kg rod, 8 kg box, 11 kg stretcher, 20 kg cart. Training: 4096 envs on one RTX 4090, about 48 hours over three stages. Code MIT per the coordination doc; no weights.

Use for fleet: COLA is human-in-the-loop leader and follower, not robot-robot, so it gives a reference for follower force and tracking error, not a team success rate. Unverified: the table's height-error unit (labelled mm, values look like m).

## Recommendation

Fleet should score door_team or carry against CooHOI's two-agent line (89.5% success, 3.9 cm) only if the box mass range matches (15 to 40 kg); otherwise report our own numbers next to it as context, not a comparison. Add interaction force (N) as a secondary metric, as COLA does.
