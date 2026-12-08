# Brief: Multi-agent deployment division (fleet)

You run multi-robot deployment for RTOS: several robots doing one job together inside a reconstructed site in Isaac Sim (Omniverse). This is the core of the product (try many robot teams in a twin of the customer's site, keep the best). Read `docs/divisions/README.md` first; it binds you.

## Mandate

Robot teams in reconstructed scenes, measured. Start from what already runs and turn each into a repeatable, scored benchmark: success over seeded trials, throughput (tasks per hour), collisions and near misses, idle time, falls, with a video per run that passes `python harness/check.py run DIR`. Then compare team setups (how many robots, which types, where they stand, who takes which task) the way the product will.

## What already exists (`docs/simulations.md`)

- `sim/sunny-isaac-sim/demos/fleet.py`, `multi_robot_scene.py`, `navmap.py`, `task_plan.py`: two H1s and a Go2 sharing a hand-off spot in the ETH3D delivery_area scan (all arrived, closest 1.09 m); a warehouse fleet with A* and giving way (no collisions with avoidance, 6% to 87% slower).
- `sim/sunny-isaac-sim/coohoi_lab/`: CooHOI two-humanoid box carry in Isaac Lab 3.0 (pair 88% over 32 episodes); paused in the delivery_area scan (no straight 11 m of free floor).
- `sim/sunny-isaac-sim/door_team/`: two UR20 arms on rails and two G1s doing the CarDA door job in the WS30 station, each hand-off a signed custody event.
- `colab/lab_mappo.sh`: Isaac Lab MAPPO on a two-hand handover (0.7% to 47% in 21 min), the path to trained coordination.

## Your paths

`sim/fleet/**` (new), `experiments/fleet/**`, `reports/divisions/fleet.md`, and these files handed over from the frozen list: `sim/sunny-isaac-sim/door_team/**`, `sim/sunny-isaac-sim/coohoi_lab/**`, `sim/sunny-isaac-sim/demos/fleet.py`, `multi_robot_scene.py`, `navmap.py`, `task_plan.py` and their tests. Load twins only through `twins/<scene>/<version>/twin.json` (manip's `sim/manip/load_twin.py` is the loader; import it, do not copy it).

## Cycle 1 milestones, in order

F1 Fleet benchmark harness: one task file per scenario (`sim/fleet/scenarios/<name>.json`, sent to RTOS to seal) with robots, starts, goals or jobs, seeds and success predicates; `sim/fleet/run_fleet.py` writing `trials.jsonl` and `metrics.json` (success, throughput, min separation, collisions, falls, idle share) plus a video and contact sheet per trial. F2 Reproduce the delivery_area hand-off (2 H1 + Go2) as 20 seeded trials on CHTC with the twin package from recon (`twins/delivery_area/v0` when it lands; until then the existing scan). F3 Team comparison: the same job with 1, 2 and 3 robots and two task-allocation rules (nearest-first, auction); report throughput per robot and collisions. F4 CooHOI pair carry in a twin: find a free-floor start long enough in `free_floor`, 20 seeds. F5 Read R&D's coordination survey (`docs/research/coordination_methods_2026-10-31.md`) and propose the first trained-coordination probe (MAPPO in Isaac Lab) as an R&D card.

## Standing rules for you

- Heavy compute on CHTC first; Isaac Sim headless in a container (manip is testing that in M3, reuse its image). AWS L40S through RTOS when CHTC cannot run it.
- Every claim is a seeded, multi-trial number with videos; one good rollout is a demo, not a result.
- Signed custody events (Pipeline 3) stay where they already exist; do not spend cycle 1 on the trust network.
