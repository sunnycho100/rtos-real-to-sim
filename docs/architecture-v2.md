# RTOS architecture v2: twin, robots, evidence

Date: 2026-12-08. Cycle 1 runs 2026-12-08 to 2026-12-15. Implements `docs/superpowers/specs/2026-12-08-rtos-engineering-divisions-design.md`. Inputs: `docs/research/splat_real2sim_papers_2026-12-08.md`, `docs/research/research_harness_survey_2026-12-08.md`. `docs/architecture.md` (the trust network, C1 to C7) is unchanged and out of scope here.

Files marked **(new)** do not exist yet. Everything else is in the repo today.

## 0. Decisions in one page

1. **One hand-off object: the twin package.** A folder with a splat (what cameras see), a collider mesh (what bodies touch) and `twin.json` (frame, scale, checks). Recon writes it, Manipulation loads it, nothing else crosses that boundary.
2. **Product path for looks: 3DGRUT (3DGUT, MCMC) exported as NuRec ParticleField USDZ, rendered by RTX cameras in Isaac Sim.** It is Apache-2.0, already trains in 48 min on the L4, and already loads in Isaac Sim on the L4. gsplat 2DGS stays a challenger inside R&D until it passes the critic's bar.
3. **Product path for contact: PatchMatch depth fused by TSDF, holes filled by a MoGe-2 prior** (the 11-26 plan). Until that lands, the v0 collider is TSDF plus `fill_cracks.py`.
4. **First recon job is a diagnosis, not a new method.** Score the same held-out views twice: 3DGRUT's own render, and the Isaac Sim render of the exported USDZ. The gap says whether "looked unreal" is the splat or the Isaac render path. Nobody has measured this yet.
5. **One robot first: Franka Panda.** It is the scripted robot (`sim/vla_sim.py`, Isaac Sim stock pick and place) and the VLA robot (DROID setup, as PolaRiS uses). UR20 box lift is the second robot. G1 manipulation is out of cycle 1 (`docs/manipulation-status-2026-10-29.md`: 1 of 5 physical trials pass).
6. **First VLA: pi0.5 through openpi.** LIBERO checkpoint on LIBERO in MuJoCo to prove the eval harness reproduces a published number, then the DROID checkpoint zero-shot on the Franka in the twin. OpenVLA-OFT is second, GR00T third.
7. **The photoreal manipulation scene in cycle 1 is ETH3D delivery_area with an authored table, not WS30.** WS30 has only two fixed cameras, so no multi-view splat can be trained from it (see section 6, risk 1). WS30 ships as an authored-geometry twin in the same package format, and R&D probes whether a splat route exists. This departs from the spec's "WS30 is the working twin" for the photoreal part only. Lead to confirm.
8. **Harness: four files per experiment and one checker script.** No framework.

## 1. Components

```
capture -> poses -> depth (PatchMatch + prior) -> collider ---+
                \-> splat (3DGRUT) -> NuRec USDZ -------------+-> twin package -> Isaac Sim twin -> tasks -> scripted controllers -> eval
                                                                              \-> MuJoCo scene (fallback)          \-> VLA policies -> eval
```

| # | Component | Pick | Builds on | Owner |
|---|---|---|---|---|
| 1 | Capture | A capture folder: `images/`, optional given `sparse/0`. ETH3D delivery_area DSLR (44 photos) for scoring; CarDA WS30 cycle 003 (two ZED 2 cameras) for the station | `sim/sunny-scene-recon/colab/setup.sh`, `run_eth3d.sh`; `sim/sunny-isaac-sim/ws30_station/run.sh` | Recon |
| 2 | Poses | Given poses when the dataset has them; otherwise COLMAP `global_mapper`. One solve, read by every later stage | 11-26 plan Task 1: `poses.sh`, `frame_check.py`, `recon.sh` **(new)**; recipe in `compare_splat.sh` lines 31 to 37 | Recon |
| 3 | Collider | PatchMatch geometric depth, TSDF at 2 cm (Open3D 0.19), MoGe-2 depth only where PatchMatch is empty | `colab/tsdf_mesh.py`, `fill_cracks.py`, `colmap_depth.py`, `pm_sources.py`; `sim/sunny-isaac-sim/colab/pm_da.sh`, `da_tsdf.sh`; 11-26 plan Tasks 3 and 4: `prior_depth.py` **(new)** | Recon |
| 4 | Photoreal splat | 3DGRUT 3DGUT MCMC, dataset frame kept, NuRec USDZ with `--no-transform`; then depth and normal loss against the fused depth | `sim/sunny-isaac-sim/colab/grut_setup2.sh`, `grut_run.sh`, `grut_post.sh`; `colab/grut_depth.py`, `grut_points.py`; 11-26 plan Task 5 | Recon |
| 5 | Twin assembly, Isaac Sim | Collider baked into the USDZ frame and packed as `/World/mesh`; the loader references the USDZ, applies one transform, turns collision on for the mesh, adds no ground plane | `colab/grut_collider.py`, `splat_vs_collider.py`; `sim/sunny-isaac-sim/demos/h1_in_scene.py` (reference a scene, never open it as root), `multi_robot_scene.py`, `scene_bbox.py` | Recon packs, Manipulation loads |
| 6 | Twin assembly, MuJoCo | `scene.xml` with plane, boxes and hulls fitted to the collider. Optional in cycle 1, the fallback if Isaac Sim does not hold on the L4 | `sim/sunny-scene-recon/build_scene.py`, `check_collisions.py`, `walk_in_scene.py` | Recon |
| 7 | Authored twin (WS30) | Geometry from `layout.json` in the CarDA plant frame, cameras with CarDA intrinsics | `sim/sunny-isaac-sim/ws30_station/ws30_station.py`, `layout.json`, `finish.py` (real vs Isaac side-by-side) | Recon |
| 8 | Robots and controllers | Franka Panda: scripted skills in MuJoCo, stock pick and place controller in Isaac Sim. UR20 with a suction gripper for the box lift | `sim/vla_sim.py` (class `Panda`, skill methods), `sim/menagerie/franka_emika_panda`, `universal_robots_ur10e`; Isaac stock examples recorded by `demos/record_all.sh`; UR20 asset as used in `door_team/rig.py` | Manipulation |
| 9 | Task suite | T1 `pick_place_cube`, T2 `lift_box` (section 4.2). Each runs on a bare table, then in the twin | new `sim/manip/tasks/` **(new)** | Manipulation |
| 10 | VLA policies | pi0.5 (openpi) first; OpenVLA-OFT second; GR00T third. Policy runs as a server next to the sim | `sim/mujoco_houses/third_party/robosuite`, `robocasa` (vendored); new `sim/manip/policies/` **(new)** | Manipulation |
| 11 | Evaluation | Sealed scripts on `main`, numbers only from `metrics.json`, a video for every robot run | `colab/compare_eval.py`, `score_robot.py`, `depth_check.py`, `splat_vs_collider.py`, `collider_audit.py`; `demos/traj_check.py` | Lead seals, divisions run |
| 12 | Multi-robot | Started in cycle 1 by the fleet division (D45), in parallel with single-robot work | `demos/fleet.py`, `navmap.py`, `multi_robot_scene.py`, `sim/sunny-isaac-sim/coohoi_lab/` | Fleet |

What is known today, so nobody re-derives it (all from `sim/sunny-scene-recon/README.md`):

- 3DGRUT on delivery_area: PSNR 23.0, SSIM 0.89, and LPIPS 0.36 on held-out views was VGG LPIPS (3DGRUT's trainer and render.py); the sealed scorer uses AlexNet and has not measured it yet (critic estimate 0.25 to 0.31, recon card 20261208-02 measures it). The target is 0.20 (AlexNet).
- Splat depth sits a median 54 cm behind the laser scan. Splat and collider disagree by over 10 cm on 69% of opaque pixels.
- TSDF collider: within 5 cm of the laser on 88% of rays, but no surface on 30% of pixels, and robots fell through. With `fill_cracks.py` both H1s arrive.
- gsplat 2DGS collapsed at the first opacity reset; with the reset off it trains (`gs2d_run.sh`, overnight report). It has never been scored to the end.

## 2. Hand-off contracts

### 2.1 Conventions (all contracts)

- **Twin frame:** right-handed, +Z up, metres, floor of the workspace at z = 0. Seconds, kilograms. No angles in JSON: rotations are 4x4 matrices.
- **Matrices:** `T_a_from_b`, 4x4, row-major nested lists, column-vector convention (`p_a = T @ [p_b, 1]`). USD uses row vectors, so the loader transposes (see the comment in `grut_collider.py`).
- **Cameras:** OpenCV convention (x right, y down, z forward), as COLMAP writes them. Intrinsics as `fx, fy, cx, cy, w, h` in pixels.
- **Scale:** uniform 1.0 between twin and reality. `twin.json` says where scale came from.
- **Artifacts root:** binaries do not go in git and do not live inside a worktree. They live under `$RTOS_ARTIFACTS` (default `~/rtos-artifacts/`), which all three worktrees and the lead read. Git holds the small JSON with a sha256 for each binary.

### 2.2 Twin package (Recon to Manipulation)

```
twins/<scene>/<version>/twin.json            in git, on div/recon, merged by the lead
$RTOS_ARTIFACTS/twins/<scene>/<version>/
  splat.usdz          NuRec ParticleField USDZ with the collider packed as /World/mesh (photoreal twins)
  visual.usd          authored geometry instead of splat.usdz (authored twins, WS30)
  collider.ply        triangle mesh, metres, the source of the packed collider
  mujoco/scene.xml    optional, from build_scene.py
  eval/metrics.json   numbers from the sealed eval scripts
  eval/side_by_side_*.jpg   real | rendered pairs
  eval/heldout/       real_<view>.png, render_<view>.png
```

`twin.json` fields:

| Field | Meaning |
|---|---|
| `schema` | `"rtos.twin/1"` |
| `scene`, `version`, `created`, `commit` | `delivery_area`, `v0`, date, the recon commit that built it |
| `grade` | `"physics"` or `"photoreal"` (bars below) |
| `source` | `{dataset, license, n_images, poses: "given" or "global_mapper", n_registered}` |
| `frame` | `{up: "+Z", units: "m", floor_z: 0.0, recon_frame: "colmap" or "carda_plant", T_twin_from_recon, scale_source: "dataset_metric", "charuco" or "prior"}` |
| `appearance` | `{kind: "nurec_usdz" or "authored_usd", file, sha256, trainer, n_gaussians, train_res_px}` |
| `collider` | `{file, sha256, method, voxel_m, triangles, prim: "/World/mesh", frame: "recon"}` |
| `mujoco` | `{file}` or `null` |
| `bbox_m` | `[[xmin, ymin, zmin], [xmax, ymax, zmax]]` in the twin frame |
| `free_floor` | list of polygons `[[x, y], ...]` in the twin frame where a robot or a table can stand |
| `validated_cameras` | list of `{name, height_m, n_views, lpips, max_dist_to_train_cam_m, evidence}`: the viewpoints this twin was checked at |
| `metrics` | copied from `eval/metrics.json`: `lpips_alex`, `psnr`, `ssim`, `collider_within_5cm_laser`, `collider_floor_holes`, `floor_max_crack_m`, `floor_z_median_err_m`, `splat_collider_gt10cm_share`, `frame_max_centre_err_m` |
| `known_issues` | plain sentences, for example "roofed area has no laser ground" |
| `licenses`, `product_ok` | one row per input with its license; `product_ok` is false if any row is non-commercial |

Files stay in the recon frame (the COLMAP frame for splats, as the 11-26 plan requires, because the NuRec exporter's transform is unreliable). `T_twin_from_recon` levels the floor to z = 0 with +Z up. The loader applies it once to the parent of both splat and collider, so the two cannot drift apart.

**Acceptance check:** `python sim/contracts/check_twin.py twins/<scene>/<version>` **(new, lead-owned)** prints `ok`. It runs on the Mac and checks: schema; every sha256; the collider, after `T_twin_from_recon`, has its floor within 2 cm of z = 0 over `free_floor` and a bounding box equal to `bbox_m`; and the grade bars against `eval/metrics.json`:

| Bar | physics | photoreal |
|---|---|---|
| `collider_floor_holes` (downward rays over `free_floor` that hit nothing) | at most 0.05 | same |
| `floor_max_crack_m` | at most 0.03 | same |
| `collider_within_5cm_laser` (only scenes with a scan) | at least 0.75 | at least 0.85 |
| `frame_max_centre_err_m` (splat twins) | at most 0.001 | same |
| `lpips_alex` on held-out views | reported | at most 0.20 |
| `splat_collider_gt10cm_share` | reported | at most 0.20 |
| `eval/side_by_side_*.jpg` present | yes | yes, at every camera in `validated_cameras` |

Manipulation may build on a `physics` twin from day 1. A `photoreal` grade is what goal 1 of the spec asks for.

### 2.3 Robot cameras (Manipulation to Recon)

Recon can only make the twin look real where it knows the robot will look. `sim/manip/cameras/<scene>.json` **(new)**: list of `{name, robot, T_twin_from_cam, fx, fy, cx, cy, w, h}`. Cycle 1 entries: Franka exterior camera, Franka wrist camera at the pre-grasp pose, G1 head at 1.2 m (for later). **Acceptance check:** `python sim/contracts/check_cameras.py FILE twins/<scene>/<version>` **(new)**: every camera centre is inside `bbox_m` and above `free_floor`. Recon renders these views into `eval/` and lists them in `validated_cameras`.

### 2.4 Run package (Manipulation to lead and R&D)

Every reported robot result is one experiment folder (section 5) whose `metrics.json` holds `success_rate`, `n_trials`, `n_success`, and whose `trials.jsonl` has one line per trial: `{seed, success, predicates: {...}, steps, sim_seconds, video, sheet, traj, judge: {...}}`. `traj` is a CSV at the control rate (`t, body, x, y, z, qw, qx, qy, qz`), the format `demos/traj_check.py` already reads. **Acceptance check:** `python harness/check.py run DIR` **(new)**: `n_trials` equals the number of lines, every video and sheet exists with its sha256, success recomputed from `predicates` equals `n_success`.

### 2.5 Idea card (R&D to a division)

A card folder under `experiments/rnd/` with a finished probe, plus a `handoff` block in its `result.json`: `{to: "recon" or "manip", ask, predicted_for_division: {metric, value, low, high}, license}`. **Acceptance check:** `python harness/check.py card DIR` passes and the license is Apache, MIT or BSD. The division accepts by opening its own card that names the R&D card in `source_card`.

### 2.6 Division report (division to lead)

`reports/divisions/<division>.md`, newest first. Each entry starts with `## <card id>` and gives tried, predicted, observed, evidence, keep or drop, needs from others. **Acceptance check:** `python harness/check.py report FILE`: every number in an entry appears in that card's `metrics.json` or `card.json`. The lead does not merge a branch whose report fails.

## 3. Ownership

A session edits only its own paths. Reading is open. If a division needs a change in another owner's file, it asks in its report and the owner makes it.

| Owner | Branch | Paths |
|---|---|---|
| **Reconstruction** | `div/recon` | `sim/sunny-scene-recon/**`; `sim/sunny-isaac-sim/ws30_station/**`; `sim/sunny-isaac-sim/photo_recon/**`; `twins/**`; `experiments/recon/**`; `reports/divisions/recon.md` |
| **Manipulation** | `div/manip` | `sim/manip/**` (new: `tasks/`, `controllers/`, `policies/`, `cameras/`, `colab/`, `chtc/`, `load_twin.py`, `run_trials.py`); `sim/vla_sim.py`; `sim/test_sim.py`; `sim/sunny-isaac-sim/demos/**` except the fleet files; `experiments/manip/**`; `reports/divisions/manip.md` |
| **R&D** | `div/rnd` | `docs/research/**` (new files only; existing ones are history); `sim/rnd/**` (spikes, thrown away or handed over, never imported by other divisions); `experiments/rnd/**`; `reports/divisions/rnd.md` |
| **Fleet** (multi-agent deployment) | `div/fleet` | `sim/fleet/**`; `sim/sunny-isaac-sim/door_team/**`; `sim/sunny-isaac-sim/coohoi_lab/**`; `sim/sunny-isaac-sim/demos/fleet.py`, `multi_robot_scene.py`, `navmap.py`, `task_plan.py` and their tests; `experiments/fleet/**`; `reports/divisions/fleet.md` |
| **Lead** | `main` | `sim/contracts/**` (schemas, check scripts, `SEALED.txt`); `harness/**`; `docs/architecture-v2.md`; `docs/meetings/**`; `docs/simulations.md`; `docs/decisions.md`; `docs/superpowers/**`; `README.md`; `sim/README.md`; `sim/requirements.txt`; `.gitignore`; `CLAUDE.md`; and everything not listed above |

Frozen for cycle 1 (lead-owned, nobody edits): `sim/sunny-isaac-sim/colab/**` (the overnight recipes; copy what you need into your own folder), `carda/`, `film/`, `coohoi/`, `g1coop_port/`, `sim/sam-g1-manipulation/`, `sim/mujoco_houses/`, `sim/handoff/`, `robot_consult_demo/`, `network/`, `site/`.

Two rules that prevent the usual collisions:

- **New recon scripts go in `sim/sunny-scene-recon/colab/`**, as the 11-26 plan says. New Isaac Sim robot scripts go in `sim/manip/`. Nobody adds files to the frozen `sim/sunny-isaac-sim/colab/`.
- **Sealed eval.** `sim/contracts/SEALED.txt` lists the eval scripts, split files and thresholds with their sha256 (first entries: `compare_eval.py`, `score_robot.py`, `depth_check.py`, `splat_vs_collider.py`, `check_twin.py`, the task predicate files, the delivery_area train and test lists). These files change only by a lead commit on `main`. `harness/check.py` fails a card whose branch copy of a sealed file differs from `main`.

## 4. Evaluation

### 4.1 Reconstruction

| Component | Metric and bar | Script | Benchmark | Shown evidence |
|---|---|---|---|---|
| Poses | registered at least 90% of images; median centre error at most 3 cm against given poses | `poses.sh`, `frame_check.py` (new) | delivery_area, raw images against ETH3D poses | `poses.json`, `checks.json` |
| Collider | F1 at 2 and 5 cm; within 5 cm of laser at least 0.85; floor holes at most 0.05; max crack at most 3 cm; per-obstacle recall, none under 0.5 | ETH3D evaluator, `splat_vs_collider.py ... SCAN_DIR`, `score_robot.py`, `collider_audit.py` | delivery_area laser scan; synthetic warehouse for walkable IoU | top-down hole map image; an H1 walk video on the collider with `traj_check.py` showing no fall |
| Splat appearance | LPIPS at most 0.20, with PSNR and SSIM beside it | `compare_eval.py` scorer: torchmetrics LPIPS, AlexNet, `normalize=True`, at training resolution | delivery_area, the 38 train and 6 held-out split (every 8th photo) | six real and rendered pairs side by side, native render and Isaac Sim render |
| Splat and collider agreement | share of opaque pixels where they differ by over 10 cm at most 0.20 (today 0.69) | `splat_vs_collider.py` | delivery_area, 38 training views | per-view disagreement heat map sheet |
| Twin at robot viewpoints | no ground truth exists there, so: rendered frames at every camera in `sim/manip/cameras/`, with the distance to the nearest training camera | new `render_robot_views.py` in recon's folder | delivery_area | contact sheet; Sunghwan accepts or rejects it |
| Holdout | the same splat and collider metrics, scored once on day 7 | same scripts | ETH3D `kicker` (indoor, never used for tuning) | same |

One number is not comparable today: the 0.36 came from 3DGRUT's `render.py` and the 0.32 for vid2scene from `compare_eval.py`. Milestone R2 re-scores both with the sealed scorer before anyone claims an improvement.

### 4.2 Manipulation

Tasks, each defined by one file `sim/manip/tasks/<task>.json` (sealed): scene objects, randomization ranges, the success predicate, a time limit and the judge questions.

| Task | Robot | Randomized per seed | Success predicate (from sim state, at the end and held for 1 s) |
|---|---|---|---|
| T1 `pick_place_cube` | Franka Panda | cube pose within a 30 by 30 cm patch, yaw; target zone position | 5 cm cube centre within 5 cm of the target centre, resting on the surface, gripper open and at least 5 cm away, nothing else moved by over 2 cm |
| T2 `lift_box` | UR20, suction | box pose within a 40 by 40 cm patch, yaw | 30 by 20 by 15 cm, 2 kg box held at least 0.20 m above its start for 2 s, tilt under 15 degrees, then set down within 10 cm of the target |

| Component | Metric and bar | Script | Benchmark | Shown evidence |
|---|---|---|---|---|
| Scripted controller | success rate over seeds 0 to 19; pass at 16 of 20 | `sim/manip/run_trials.py` (new) | T1 and T2 on a bare table, then in the twin | one video and one 12-frame contact sheet per trial, 40 files per run |
| VLA on a standard benchmark | success rate, compared with the published number for that checkpoint; pass if within 10 points | LIBERO's own evaluator through `run_trials.py` | LIBERO, 2 tasks by 20 seeds first, then the full suite on CHTC | same, plus the published number written in the card before the run |
| VLA in the twin | success rate over 20 seeds on T1, reported as sim-only | `run_trials.py` with the policy server | T1 in delivery_area | same, plus the robot's own camera frames, so the splat the policy saw is visible |
| Behaviour beside success | collider penetration (any link under the collider by over 1 cm), drops, joint limit hits, time to finish | computed from `traj` in `run_trials.py` | every run | listed per trial in `trials.jsonl` |
| Video judge agreement | judge and predicate agree on at least 18 of 20 trials | section 5.3 | every robot run | `judge.json`, disagreeing trials named in the report |

Sim results stay labelled sim-only until real rollouts exist. The PolaRiS protocol (paired real and sim rollouts, Pearson r per environment) is the check to run then; it needs a real Franka and is not in cycle 1.

### 4.3 R&D

Judged by cards: how many a division accepted and ran, and whether each prediction held. A falsification rate near zero is a warning, not a success (the harness survey reports about three quarters falsified in a healthy loop).

## 5. Research harness

Every attempt in every division is one folder. Four files, one script.

```
experiments/<division>/<YYYYMMDD>-<nn>-<slug>/
  card.json       written and committed BEFORE the run, never edited after
  metrics.json    written only by the eval script
  result.json     written after the run
  evidence/       contact sheets and small images (in git); videos go to $RTOS_ARTIFACTS/evidence/<id>/
harness/check.py  (new, lead-owned) subcommands: card, run, report
```

### 5.1 `card.json` (locked)

| Field | Content |
|---|---|
| `id`, `division`, `date` | folder name, division, date |
| `kind` | `"method"`, `"probe"`, `"benchmark"` or `"task"` |
| `source_card` | R&D card id, or `null` |
| `hypothesis` | one sentence, with the mechanism |
| `change` | the one variable changed against `baseline` |
| `baseline` | card id of the run compared against, and its number |
| `metric` | `{name, script, command, scene, split, n_trials, seeds}` |
| `predicted` | `{value, low, high}` for the metric, and `behaviour`: one sentence on what the image or video will show |
| `decision_rule` | written before the run: "keep if lpips_alex at most X and psnr drop under 1 dB, else drop" |
| `budget` | `{gpu_minutes, where: "colab_l4" or "chtc" or "mac"}` |
| `license` | license of every new dependency; `"NC-internal"` marks a baseline that never ships |
| `sealed_sha256` | sha256 of each sealed file the metric uses |

Lock rule, checked by `harness/check.py card DIR`: `card.json` has exactly one commit in `git log`, that commit is older than `metrics.json`, and `sealed_sha256` matches `main`. A wrong prediction is recorded in `result.json`; the card is never rewritten.

### 5.2 `metrics.json` and `result.json`

`metrics.json` is flat: `{run_id, script, commit, scene, split, n_trials, seeds, <metric>: number, ...}`. Only the eval script writes it. Agents never type a number into it.

`result.json`: `{observed: {<metric>: number}, prediction_error, verdict: "supported", "falsified" or "inconclusive", decision: "keep" or "drop", evidence: [{path, sha256, what}], colab_session, judge: {...}, critic: {before, after}, notes, handoff}`.

**Number check**, `harness/check.py report reports/divisions/<division>.md`: for each `## <card id>` entry, every number in the entry must equal a value in that card's `metrics.json` or `card.json` at the printed precision. Unmatched numbers are listed and the check fails. This is deliberately rule-based: the survey's source found most unsupported numbers are real values from the wrong run, and a rule catches those where a model reviewer does not.

**Critic rule** (standing, recon only): a card with `kind: "method"` needs `critic.before` and `critic.after`, each a path to an Opus critic note in `docs/research/`.

### 5.3 Video judge for robot runs

1. `run_trials.py` saves each trial's video and a 12-frame contact sheet (evenly spaced, last frame included).
2. A fresh Claude subagent with vision gets only the sheet and the task's `judge_questions` (for T1: is the cube in the target zone at the end; did the gripper let go; did the arm pass through the table or scene; did anything else move). It does not see the metrics or the predicate result.
3. Its answers go to `judge.json`: `{seed, answers: {...}, success_by_video}`.
4. `harness/check.py run` compares `success_by_video` with the predicate. Agreement under 18 of 20 blocks a keep, and the disagreeing seeds go in the report. The state log stays the primary record, because a video can be unusable (the overnight run had a camera inside splat floaters).

### 5.4 Fixed-budget probe (end of every R&D round)

An R&D round is: take the top failure from the three division reports, write three structurally different fixes, pick one, and run a probe. A round with no probe does not count, and R&D does not start a reading-only round while the L4 is idle.

- Probe budget: at most 15 GPU minutes on the L4, or at most 20 rollouts.
- Recon probe: 7k-step splat at one third resolution on delivery_area, the 38 and 6 split, scored by the sealed scorer.
- Manipulation probe: 20 rollouts of one policy on one task.
- The probe has its own card with a predicted number. Its result decides whether the idea is handed to a division (section 2.5).

## 6. Cycle 1 milestones

Each line is done only when its check passes and its card is closed.

### Reconstruction

| # | Day | Milestone | Done-check |
|---|---|---|---|
| R1 | 1 | Package what exists: `twins/delivery_area/v0` (existing 3DGRUT USDZ plus the `fill_cracks.py` collider; retrain, 48 min, if the USDZ did not survive the VM) and `twins/ws30/v0` (authored, from `ws30_station.usd`) | `check_twin.py` prints `ok` for both at grade `physics` |
| R2 | 1 to 2 | Render gap diagnosis with the sealed scorer: 3DGRUT native render against Isaac Sim render of the same USDZ at the same six held-out poses | `metrics.json` has both rows; side-by-side sheet; the card predicted the gap |
| R3 | 2 to 3 | 11-26 plan Task 1: one pose solve, `frame_check.py`, `recon.sh` | `checks.json` reproduces the README baseline (collider about 88% within 5 cm, splat about +54 cm); 44 of 44 registered from raw images |
| R4 | 3 to 5 | Prior-filled collider: critic gate, `prior_depth.py`, TSDF with prior fill (plan Tasks 2 to 4) | floor holes at most 0.05, within 5 cm at least 0.85, no obstacle under 0.5 recall; an H1 crosses with no fall |
| R5 | 4 to 6 | Photoreal push: fix whichever side R2 blames, then the depth and normal loss (plan Task 5) | `twins/delivery_area/v1` passes `check_twin.py` at grade `photoreal` |
| R6 | 7 | Holdout scene and robot viewpoints | `kicker` scored once; contact sheet at every camera in `sim/manip/cameras/delivery_area.json` shown to Sunghwan |

### Manipulation

| # | Day | Milestone | Done-check |
|---|---|---|---|
| M1 | 1 | `tasks/`, `run_trials.py`, scripted Panda T1 in MuJoCo on a bare table (skills from `sim/vla_sim.py`, no model in the loop) | 16 of 20; 20 videos; judge agrees on 18 of 20; `check.py run` passes |
| M2 | 2 | pi0.5 LIBERO checkpoint on LIBERO on the L4: peak VRAM, then 2 tasks by 20 seeds | peak VRAM in `metrics.json`; success within 10 points of the published number |
| M3 | 2 to 3 | Isaac Sim headless on the L4: Franka T1 on a bare table with the stock controller and two RTX cameras recording | 16 of 20; VRAM and sim steps per second in `metrics.json` |
| M4 | 3 to 4 | `load_twin.py`: load `delivery_area/v0`, place an authored table inside `free_floor`, run scripted T1 in the twin | a dropped 10 cm cube rests within 2 cm of the floor at 3 points; 16 of 20; robot camera frames show the splat |
| M5 | 4 to 5 | Second robot, only after M4 passes: UR20 T2, bare table then twin | 16 of 20 in each |
| M6 | 5 to 7 | pi0.5 DROID checkpoint, zero-shot, Franka T1 in the twin (v1 if R5 landed, else v0); CHTC array job for the full LIBERO suite | 20 trials reported with videos and judge; no 80% bar for a zero-shot VLA in cycle 1, the card states the predicted rate |

### R&D

| # | Day | Milestone | Done-check |
|---|---|---|---|
| D1 | 1 | License audit of everything on the product path and every checkpoint Manipulation plans to use (section 7 lists the unverified ones) | `docs/research/license_audit_2026-12.md`, each row read from the LICENSE file or model card |
| D2 | 1 to 2 | WS30 splat route: lift IN-camera pixels with metric depth, render the OUT-camera view, score it | probe card closed; a recommendation: a route exists, or a walk-around capture of a station is required |
| D3 | 2 to 4 | The critic's fair test: gsplat 2DGS with the opacity reset off, DN-Splatter-style depth and normal losses, MoGe-2 prior, median depth, TSDF | probe, then one full run; the bar set in advance: F1 at 5 cm at least 0.75 and PSNR within 1 dB of 3DGRUT |
| D4 | 4 to 6 | MapAnything (Apache weights) poses and scale on the ETH3D rig video as a COLMAP start | probe card closed, pose error against ETH3D poses |
| D5 | 6 to 7 | One round driven by the top failure in the division reports at that point | probe card closed and handed over or dropped |

### Risks on a 24 GB L4 with no paid GPU, and the fallback for each

1. **WS30 cannot become a splat from its own video.** CarDA gives two fixed ZED 2 cameras per station. A splat needs many viewpoints. Fallback, already chosen: WS30 stays an authored twin; photoreal manipulation runs in delivery_area; D2 tests the only cheap route. If D2 fails, the product needs a walk-around capture of a real station, and that is a decision for Sunghwan at the review.
2. **LPIPS 0.20 from 38 photos.** The known 0.36 is VGG LPIPS, not the sealed AlexNet scorer (unmeasured, critic estimate 0.25 to 0.31), and 3DGRUT with a depth loss is expected to lose a little appearance, not gain it. This is the bar most likely to be missed. Fallback: R2 first (if the Isaac render path is the main loss, fixing it is cheap), train at full resolution with a higher Gaussian cap, and report the best number with the side-by-side. Do not swap the scorer or the split to reach the bar. **Measured 2026-12-08:** delivery_area v0 scores AlexNet LPIPS 0.245 (PSNR 23.565), so the gap is 0.045; R5 levers are running (recon cards 06 and 07).
3. **Isaac Sim plus a VLA on one L4.** Isaac Sim's documented minimum is 16 GB of VRAM and an RTX 4080, and the L4 is weaker (`docs/isaac-sim-hosting.md`). Headless walking in the delivery_area splat has worked on the L4; closed-loop manipulation with two RTX cameras and a policy on the same GPU has not been tried. M3 measures it before anything depends on it. Fallback order: lower camera resolution and a 1M Gaussian cap; a smaller policy; then MuJoCo physics on the collider proxies (`build_scene.py`) with the background rendered by gsplat and the robot composited by depth, which needs no Isaac Sim. **Measured 2026-12-08 (manip card 13, L40S):** pi0.5 plus Isaac Sim with RTX cameras peaks at 12459 MiB together (policy 8650, Isaac 3157), 77.2 ms p95 per policy call, Isaac 36.0 updates/s with the policy in the loop. That fits a 24 GB L4; the risk is retired for pi0.5.
4. **VLA sizes.** From memory, not verified today: pi0 and pi0.5 inference needs over 8 GB; OpenVLA (7B) needs about 16 GB in bf16; GR00T fits; PolaRiS ran its eval and policy server together on a 24 GB 3090. Fine-tuning pi0 or OpenVLA does not fit and is out of scope. M2 measures peak VRAM first. Fallback: SmolVLA or Octo for the twin, and the large models only on LIBERO through CHTC.
5. **CHTC cannot run Isaac Sim** (assumed: no Vulkan RTX in its containers, untested). So CHTC takes only MuJoCo benchmarks with VLA inference, as array jobs of seeds. Borrow the submit files from `school/PAL/booster-champion-s2/chtc/`. **Wrong, 2026-12-08:** Isaac Sim with RTX cameras runs on CHTC L40S nodes once the driver's glvnd libraries are removed (lesson P47), except on nodes listed in `harness/chtc_bad_nodes.txt`; jobs run a vulkaninfo pre-flight and retry elsewhere.
6. **Colab loses its disk and its units.** Keep `colab/pull_results.sh` running, write `metrics.json` and evidence to `$RTOS_ARTIFACTS` before the session ends, and treat a result that was not pulled as not run. The overnight run burned about 15 units; three divisions share one budget, so the lead assigns L4 time at each meeting: Recon has priority days 1 to 4, Manipulation days 5 to 7.
7. **Two divisions want the L4 at once.** One Colab session per division, named `recon`, `manip`, `rnd`. R&D probes are 15 minutes and yield to the others.

## 7. Licenses

Rule: the product path uses only Apache-2.0, MIT or BSD code and weights. Anything else runs only as an internal baseline: its card says `"license": "NC-internal"`, its code lives only under `sim/rnd/nc/`, that folder is never merged to `main`, and no twin built with it gets `product_ok: true`.

| Item | License | Status |
|---|---|---|
| 3DGRUT, gsplat, DN-Splatter, nvblox, MapAnything code and `map-anything-apache` weights | Apache-2.0 (verified in the splat report) | Product path |
| MoGe-2 code and `moge-2-vitl-normal` weights | MIT (verified) | Product path, the depth prior |
| DA3 Small, Base, Metric-Large | Apache-2.0 (verified) | Allowed, second prior |
| COLMAP, GLOMAP | BSD-3 | Product path |
| Open3D 0.19, MuJoCo, robosuite, LIBERO code, Menagerie Panda and UR models | MIT, Apache or BSD | Product path; D1 confirms each |
| Isaac Sim 6.2 | Source Apache-2.0; Kit SDK, models and textures (incl. the UR20 asset) under NVIDIA's Additional Software and Materials License (audit 2026-12-08) | A tool we run, not code we ship (D40, D44) |
| openpi code; pi0, pi0.5 weights | Code Apache-2.0; weights under the Gemma Terms of Use (audit) | Run, never redistribute, keep the notice (D44) |
| SmolVLA, Octo | Apache-2.0 or MIT (audit) | Product path, preferred VLAs on license |
| OpenVLA, OpenVLA-OFT weights | MIT tag but Llama 2 Community License from the base (audit) | Run, never redistribute (D44) |
| GR00T N1.7 weights | NVIDIA Open Model License, commercial allowed (audit) | Run, never redistribute (D44); the GR00T to use |
| GR00T N1, N1.5, N1.6 weights; ManiSkill assets | Non-commercial (audit) | Internal baselines only |
| ETH3D delivery_area, kicker | CC BY-NC-SA 4.0 from memory | **Scoring only.** Twins built from it get `product_ok: false` and do not appear in customer material |
| CarDA | CC BY 4.0 | Usable with credit (`finish.py` already prints it) |
| Depth Anything V2 Metric Indoor Large | Non-commercial per the 11-26 plan's exclusion list | **Found in the product path today:** `ws30_station/colab_depth.py` measured the WS30 heights with it. Recon replaces it with MoGe-2 or DA3 Metric-Large when it rebuilds `ws30/v1` |
| Geometry-Grounded GS, official 2DGS, PGSR, PolaRiS as shipped, MASt3R, VGGT-Omega, FoundationStereo | Non-commercial | Internal baselines only. PolaRiS: copy the protocol, not the code |
| HoloScene | Apache-2.0 (verified), dependencies unverified | Not in cycle 1; the starting point when movable objects are needed |

## 8. Open items for the lead

- Confirm decision 7 (photoreal manipulation in delivery_area, WS30 authored) or redirect.
- Create `sim/contracts/` and `harness/check.py` before the divisions start; they are about 200 lines together and every done-check above depends on them.
- Pick `$RTOS_ARTIFACTS`. The default `~/rtos-artifacts/` is outside Drive; a folder under the Drive mount would also give Colab a place to pull from.
- `reports/` and `docs/evidence/` are untracked today. `reports/divisions/*.md` and `experiments/**` must be tracked, or the number check has nothing to read.
