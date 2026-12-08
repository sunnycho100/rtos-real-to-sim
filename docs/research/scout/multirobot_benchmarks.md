# Multi-robot benchmarks with published numbers (scout, 2026-12-08)

For the fleet division. "V" = number read from the primary source this run; "U" = not opened or not legible. Compute is the mini's web access only, nothing was run.

## 1. RoboFactory (multi-arm cooperation, ManiSkill3). Best fit for the door_team style work

Source: arXiv 2503.16408 (ICCV 2025), Table 2 (V, html version). Repo `MARS-EAI/RoboFactory`, MIT per the GitHub API (V; last push 2026-12-02, so it is alive). Franka Panda arms, 11 tasks, 1 to 4 agents, imitation learning only.

Diffusion Policy success (%), 50 / 100 / 150 demos per task:

| Agents | Task | 50 | 100 | 150 |
|---|---|---|---|---|
| 1 | Pick Meat | 32 | 61 | 58 |
| 1 | Stack Cube | 17 | 38 | 44 |
| 1 | Strike Cube | 26 | 42 | 45 |
| 2 | Pass Shoe | 9 | 20 | 12 |
| 2 | Place Food | 5 | 23 | 20 |
| 2 | Lift Barrier | 24 | 60 | 58 |
| 2 | Two Robots Stack Cube | 14 | 27 | 20 |
| 3 | Camera Alignment | 7 | 10 | 19 |
| 3 | Three Robots Stack Cube | 8 | 2 | 22 |
| 4 | Take Photo | 5 | 8 | 20 |
| 4 | Long Pipeline Delivery | 0 | 0 | 0 |

Averages by agent count at 150 demos: 49, 27.5, 20.5, 10. Success falls as the team grows; no scripted or planner baseline is published, so a scripted controller that beats these is an easy, honest win.
Pitfalls: ManiSkill uses Vulkan rendering; only DP is reported (no VLA); the 3 and 4 agent cells are noisy (Three Robots Stack Cube goes 8, 2, 22).
Cost to try: DP training on one 48 GB GPU is small (U, no compute figure read). Use for: fleet F3 team-size comparison, against our door_team result.

## 2. League of Robot Runners (lifelong MAPF, warehouse throughput). Best fit for the warehouse fleet demo

Sources: arXiv 2404.16162 Table 1 and Table 3 (V); competition paper Chan et al. ICAPS 2024 (shchan13.github.io/publications/ChanICAPS24, not opened beyond the search snippet, U). Code `DiligentPanda/MAPF-LRR2023`, MIT (V).
- Maps: Random 32x32 (100 to 800 agents), City 256x256 (1000, 3000), Game 481x530 (4000), Warehouse 140x500 (8000), Sortation 140x500 (10000).
- Warehouse, 8000 agents, 5000 steps, 20.7% agent density, throughput (Table 3, unit as printed in the extraction, goals per step per the competition definition): PIBT 10.37 with no guidance graph, 30.07 with a manual guidance graph; their planner WPPL 5.89 and 31.34. Auto guidance graph row illegible (U).
- Metric is throughput = goals reached per step by all agents. Our warehouse demo (A* with giving way, 6% to 87% slower) is a tiny instance of the same problem; PIBT is the standard baseline to run head to head and runs on CPU, so the mini can do it.
- Pitfall: the whole benchmark is grid-world with no dynamics, so it scores the planner, not the robot. The competition's newest edition adds dynamic task assignment (AAAI 2026 paper, U).

## 3. MAPush (multi-Go1 box pushing, Isaac Gym)

Source: arXiv 2411.07104 Table II (V): success over 50 trials and 4 seeds, Ours vs SA, H+L, M+L, H+L FT, M+L FT: Cuboid 77.5 +/- 3.0 vs best baseline 41.0 (H+L FT); T-Shape 63.5 +/- 7.7 vs 25.8; Cylinder 71.2 +/- 5.1 vs 56.0. Scaling 1 to 4 robots is only in Fig. 5 (no numbers). Repo `collaborative-mapush/MAPush` has no license (GitHub API returns none, V) and needs Isaac Gym Preview 4, so it stays an internal reference, not a port target. Already in `coordination_methods_2026-10-31.md`; the table adds the published numbers.

## 4. VMAS (vectorized multi-agent simulator)

`proroklab/VectorizedMultiAgentSimulator` is GPL-3.0 (V). Fast on CPU and GPU, but 2D and GPL, so not for the product path. Published numbers not opened (U).

## Recommendation

1. Fleet: use RoboFactory's agent-count axis (1, 2, 3, 4) as the template for F3 (team size), and report our scripted success next to DP at 150 demos. Draft card below.
2. Fleet: add PIBT as the alternative on the warehouse scenario (planner head to head, CPU only).
3. Skip MAPush and VMAS for the product path (no license and GPL).

## Draft card (for fleet to adopt)

`cards/robofactory-team-size.json` in this folder.
