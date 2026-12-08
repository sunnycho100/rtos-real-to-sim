# League of Robot Runners planner built and run on the mini (scout, 2026-12-08)

Follows `lorr_pibt_repro.md`. Repo `DiligentPanda/MAPF-LRR2023` (MIT, LICENSE read), commit c051515, cloned to `~/jobs/rtos/scout/lorr/`. Installed with user-space Homebrew, no sudo: cmake 4.5.1, boost 1.92, spdlog 1.17, eigen 5.0.1 (libomp 21.1.8 was already there).

Build needed three fixes in my scratch clone (not in this repo): pass libomp flags to cmake `FindOpenMP`; replace `std::random_shuffle` (removed from libc++, two RHCR files) with `std::shuffle`; build with `-DCMAKE_POLICY_VERSION_MINIMUM=3.5`. Build time about 3 min on 3 cores.

Repo defect: `configs/warehouse_small.json` points at `scripts/warehouse_small_weight_001.weight`, which is not in the repo, so the shipped config exits with "Failed to load". An empty `map_weights_path` loads all-one weights, so I ran two scratch configs (via `CONFIG_PATH`) without the guidance graph: `LNS` (the WPPL planner, unguided) and `LaCAM2` (the PIBT-based planner).

Result, `warehouse_small_100` (100 agents), `--planTimeLimit 1 --simulationTime 500`, 2 threads, all moves valid (`AllValid: Yes`):

| planner | tasks finished in 500 steps | per step | wall time |
|---|---|---|---|
| LNS (WPPL, no guidance graph) | 1,292 | 2.58 | 476 s |
| LaCAM2 (PIBT-based) | 890 | 1.78 | 0.8 s |

So the learned-free search planner is 1.45x the PIBT-based one in throughput, at 600x the compute. Numbers in `scripts/lorr_smoke_100.json`. Caveats: one run each (planners are seeded, 0), no guidance graph so below the competition configuration, 500 steps not 5,000, no comparison with fleet's own planner yet (step 4 of the plan in `lorr_pibt_repro.md`: fleet's demo is a different action model, so the comparison needs an agreed map).
