# Multi-robot scenes and benchmarks that run in Isaac Sim (scout, 2026-12-08)

Question from brief priority 3: is there a public multi-robot benchmark or scene in Isaac Sim with published numbers? Short answer: no benchmark found. Only NVIDIA's own tutorials exist, and they publish no metrics.

## What exists in Isaac Sim itself
- Isaac Sim docs, "Multiple Robot ROS 2 Navigation" (6.0.1 and 6.2.0 pages): two Nova Carters with Nav2 in a warehouse, plus hospital and office launch files. The setup is a duplicated prim with its own namespace. No success rate, path length or collision numbers are given (search result text; page body not opened, unverified).
- NVIDIA learning lab "Scalable Multi-Robot Scene Workflows Using ROS Simulation Interfaces": same two-Carter warehouse, spawning robots and props from ROS. No metrics in what the search showed.
- License: the warehouse and robot USD assets fall under the NVIDIA Isaac Sim Additional Software and Materials License, not Apache (see `isaac_sim_requirements.md`). So these scenes are a test tool, not a shippable asset.

## Candidates that look like Isaac benchmarks but are not
- SMART (`smart-mapf/smart`, arXiv 2503.04798): MIT (GitHub API). A search summary said it uses Isaac Sim. The README says it needs Ubuntu 22.04, RPC and ARGoS 3, and the repo has an `ArgosConfig` folder and no Isaac files. The arXiv abstract says only "physics-engine-based simulators". So it is ARGoS, not Isaac. It does ship warehouse maps (`warehouse-10-20-10-2-1.map`) and an execution monitor that turns MAPF plans into robot motion, which is useful as a reference for plan-to-execution gaps. No execution-versus-plan numbers read (paper body not opened).
- mrp_bench (`boschresearch/mrp_bench`): Apache-2.0 (GitHub API). ROS 2 Galactic, Gazebo (grid-creator plugin), Ubuntu focal Docker, intralogistics maps, 5 and 9 agents typical. Not Isaac, and the stack is old. Published numbers not read.
- arXiv 2609.14567 (FMAPPO, factory task assignment): gains over MAPPO and SMAPPO (parts delivery +106% and +21%, collisions -18% and -15%, abstract). Simulator not named on the abstract page, no code, no license. Not usable as a benchmark.
- arXiv 2404.02362 (TIHDP, cooperative transport with mixed weights): simulator not named on the abstract page, no code link, no numbers read.
- Earlier entries in `multirobot_benchmarks.md` stay the best sources: RoboFactory (ManiSkill3, MIT) and League of Robot Runners (MIT).

## Reading for fleet
No public Isaac Sim fleet benchmark has published numbers, so fleet's Isaac results will be compared with RoboFactory team-size numbers and LoRR planner throughput, not with an Isaac baseline. If fleet wants an Isaac scene with two or more robots, the NVIDIA two-Carter warehouse tutorial is the fastest start. The cost is the asset license above.

## Unverified
Tutorial page bodies, SMART and mrp_bench papers' numbers, whether TIHDP or FMAPPO simulate in Isaac (the paper bodies were not opened).
