# LoRR warehouse planner run on the mini: setup plan (scout, 2026-12-08)

For fleet. Read from the `DiligentPanda/MAPF-LRR2023` repo through the GitHub API (README, run.sh, compile.sh, apt.txt, configs, example_problems). Nothing was built or run. Companion to section 2 of `multirobot_benchmarks.md`.

## What is in the repo (V)

- License MIT, last push 2024-10-17, default branch `master`.
- Solver per map is chosen in `configs/<map>.json` by agent count (`lifelong_solver_name`). `warehouse_small.json` sets `LNS` (the WPPL planner) for any count up to 1,000,000 and a guidance graph `scripts/warehouse_small_weight_001.weight`. `random-32-32-20_annotated.json` shows the other option: `LNS` up to 600 agents, `LaCAM2` above. The README says PIBT is run through part of the LaCAM2 code, so plain PIBT is not a named setting I found. How to switch it off the guidance graph and LNS is not documented in what I read (unverified; `MAP_WEIGHT_PATH` and `CONFIG_PATH` env vars exist for overriding).
- Instances: `example_problems/warehouse.domain/warehouse_small_{10,50,60,100,200,400,600,800,1000}.json`, `warehouse_large_{200..8000}.json`, `sortation_large_*.json`. Each is a small JSON naming a map, an agent file, a task file, `numTasksReveal` 1 and `taskAssignmentStrategy` roundrobin.
- Run line from `run.sh`: `./build/lifelong --inputFile example_problems/warehouse.domain/warehouse_small_200.json --planTimeLimit 1 --fileStoragePath large_files/ -o out.json --simulationTime 5000`. Output is the official JSON log; `numTaskFinished` is the finished-task count (Input_Output_Format.md). Throughput is that count divided by steps.
- Build: `./compile.sh` (cmake Release). Needs boost, openmp, spdlog, eigen (`apt.txt`). Env: `OMP_NUM_THREADS`, `LNS_NUM_THREADS`.

## Fit on the mini

- `cmake` is not installed on the mini (checked on this machine, `which cmake` empty; compilers exist). Brew install of cmake, boost, libomp, spdlog and eigen is small and needs RTOS's yes since the mini is shared with ECM. Apple clang needs `libomp` from brew for OpenMP.
- `warehouse_small` at 200 to 400 agents on 5000 steps with `planTimeLimit 1` is one second per step of planning, so up to 5000 s (about 83 min) of one to four cores per run in the worst case; stay at `--simulationTime 500` for a smoke run. Use `LNS_NUM_THREADS=2` and `OMP_NUM_THREADS=2` to keep to the shared-box limit.
- `warehouse_large_8000` (the paper's Table 3 instance) is not a mini job: its heuristic precompute and 8000-agent planning are heavy. Leave it to CHTC CPU or skip.

## Plan

1. Install the toolchain (RTOS yes), clone into `~/jobs/rtos/fleet/lorr/`, compile.
2. Smoke: `warehouse_small_200`, `--simulationTime 500`, default config. Record `numTaskFinished`.
3. Sweep 100, 200, 400 agents at 2000 steps to get throughput against agent count (the curve fleet's scripted planner needs to match).
4. Run fleet's own A* with giving-way planner on the same map and tasks (the `.map` is a grid, fleet's demo is a small instance of this problem) and report both with the same step count.

## Pitfalls

- The default config is WPPL with a guidance graph, not plain PIBT. A PIBT-only number needs a config edit I have not verified. Report which solver produced each number.
- Grid world with unit moves, no dynamics: scores the planner only (paper caveat in `multirobot_benchmarks.md`).
- Throughput depends on `planTimeLimit`; keep it at the competition value 1.

## Draft card

`cards/lorr-warehouse-planner-headtohead.json`.
