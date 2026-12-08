# RTOS engineering divisions: design

Date: 2026-12-08. Status: approved by Sunghwan 2026-12-08 ("decide what you think is best and keep working").

## Intent

Presentation work is over. RTOS goes back to building its core: a real site rebuilt as a photoreal digital twin, robots that can do real tasks inside it, and benchmarks that show how far each part works. Sunghwan wants to try many things at once, so the work is split into engineering divisions that run in parallel, talk to each other, and report to this session (the RTOS lead) on `main`.

**"Realistic" means photoreal rendering of the digital twin.** NVIDIA Omniverse (3DGRUT splat exported as NuRec USDZ, loaded in Isaac Sim) gave us a reconstructed factory scene, but it did not look real when rendered. The goal is a Gaussian splat twin that looks like the real place from the robot's viewpoints, with robots composited into it, while physics keeps a separate collider mesh.

## Goals

1. A photoreal splat twin, scored on ETH3D delivery_area (laser scan) and used for work on the CarDA WS30 station, rendered in Isaac Sim from new viewpoints, with robots in it.
2. Robots doing standard manipulation tasks (pick and place, lifting a box) first with predefined code, then with foundation models and VLAs; more robots once one succeeds.
3. Continuous, rigorous research on what is possible, feeding the divisions with ideas that have a stated expected result.
4. Every claim backed by a shown result: a number and a video or image, plus what we expected beforehand.

## Non-goals

- Presentations, decks, scripts, the YC application.
- High-quality demo renders: demos stay medium quality until a rendering phase (standing rule). Rendering *realism of the twin* is a goal; render *polish of demo films* is not.
- Pipeline 2 (line video to robot decision) and Pipeline 3 (trust network), unless a division needs them.

## Anti-goals (failure even if it "works")

- A division reports a proxy metric that improved while the shown result (render, robot video) did not.
- Results kept that were never predicted and checked (no expected vs observed record).
- Divisions overwriting each other's files or merging into `main` without the lead's review.
- Assets or code with non-commercial licenses inside the product pipeline (fine for benchmarking only, and marked).

## Constraints

- Heavy compute off the Mac: Colab L4 via the `colab` CLI; CHTC for batch evaluation (setup exists in `school/PAL/booster-champion-s2/chtc/` to borrow from); lab GPUs (`ssh cee`) only after asking Sunghwan.
- Licenses: Apache-2.0, MIT, BSD for anything shipped (see `docs/research/factory_reconstruction_2026-10-31.md`).
- Every reconstruction method change gets an Opus critic review before and after (standing rule).
- Claude usage is finite: three long-running division sessions plus the lead.
- Commit when a working change is done, not per tweak; no AI trailer in commits.

## Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| A. One session does everything in turn | Cheapest, no coordination; but serial, and the user wants many tries at once | Rejected |
| B. Divisions as separate Claude sessions, each in its own worktree and branch, lead session coordinates and merges | Parallel and each division keeps its own context; costs more usage and needs written hand-offs | **Picked** |
| C. One Workflow script fanning out many short agents | Good for one-shot fan-out; poor for long-lived divisions that must remember and iterate | Kept for R&D fan-outs inside a division |

## Organization

Three divisions plus the lead. Demos are not a division: the lead cuts them from division results.

| Division | Branch | Mandate | First jobs | Judged by |
|---|---|---|---|---|
| **Reconstruction** (Gaussian splatting lead) | `div/recon` | Photoreal splat twin plus a collider that matches it | Execute `docs/superpowers/plans/2026-11-26-shared-poses-and-depth-prior.md`; find why the Isaac Sim render looked unreal and fix it; try the top picks from `docs/research/splat_real2sim_papers_2026-12-08.md` | Held-out view PSNR, SSIM, LPIPS; side-by-side real vs rendered frames; depth error and F1 against the laser scan; collider holes |
| **Manipulation** (scripted and learned, one team, two tracks) | `div/manip` | Robots doing tasks in sim, then in our twin | Track 1: predefined-code pick and place and box lift (UR20, Panda, G1) on standard tasks, then a second robot. Track 2: open VLAs and foundation models (OpenVLA, pi0, GR00T; RoboCasa365 is vendored in `sim/mujoco_houses/third_party/robocasa`) on standard benchmarks, then in the twin | Success rate per task over a fixed number of seeded trials; a video of every reported run |
| **R&D** | `div/rnd` | Continuous rigorous research on whether things are possible | Literature review, feasibility notes, small spikes; each finding handed to a division as a card with an expected result | Cards that a division ran, and whether the prediction held |

The two manipulation tracks share one session because they share the scene, robots and success metric; if the session gets overloaded, Track 2 splits out as its own session.

## How the divisions work

**Research loop for every attempt** (from the Booster and filament harnesses): literature or idea, then pick one, then write the expected result, then implement, then run, then show the result (number plus image or video), then keep or drop. Each attempt is one entry in the division's log with predicted and observed fields.

**Reports and meetings.**
- Each division keeps `reports/divisions/<division>.md`: newest first, each entry with what was tried, predicted, observed, evidence path, keep or drop, and what it needs from others.
- The lead holds a meeting every few hours: reads the three reports, writes `docs/meetings/YYYY-MM-DD-HHMM.md` (decisions, hand-offs, blockers), and messages each division its items.
- Divisions message each other directly for hand-offs (recon to manipulation: a twin ready to load) and copy the lead.

**Merging.** Divisions commit on their own branch. Only the lead merges into `main`, after the division's checks pass and the lead has looked at the evidence.

## Sequence

1. The two background research reports land: `docs/research/splat_real2sim_papers_2026-12-08.md` and `docs/research/research_harness_survey_2026-12-08.md`.
2. Fable plans the overall architecture from the current pipeline and those reports: component boundaries and the hand-off contracts between divisions (e.g. what file and frame a twin is delivered in). Output: `docs/architecture-v2.md`.
3. The lead turns this design plus the architecture into an implementation plan (writing-plans), then starts the three division sessions with their briefs.
4. First meeting a few hours after start.

## Calls made by the lead (check these)

- **Simulators.** Standard benchmarks run in their native simulator (RoboCasa365 and LIBERO in MuJoCo, ManiSkill in SAPIEN). Tasks "in the twin" run in Isaac Sim with the NuRec splat as what the robot's camera sees and the collider mesh for physics. Recon makes the twin look real at the heights the robots' cameras sit (tabletop for arms, about 1.2 m head height for the G1).
- **Hosting.** Divisions are Claude desktop sessions in their own worktrees, messaging each other through session messages. The lead runs meetings on a timer, so the loop runs unattended overnight. An app restart stops the sessions; the lead restarts them from the briefs.
- **First cycle: one week**, then a review with Sunghwan to resize or retarget the divisions.
- **Targets for cycle 1.** Photoreal: LPIPS at most 0.20 on held-out views, and a real vs rendered side-by-side that Sunghwan accepts as looking real. A task "succeeds" at 80% or more over 20 seeded trials; then a second robot is added.

## Decided by Sunghwan (2026-12-08)

- **Two scenes.** ETH3D delivery_area scores realism and geometry against its laser scan. The CarDA WS30 station (`sim/sunny-isaac-sim/ws30_station/`) is the twin the robots work in.
- **Compute: Colab and CHTC only, no paid GPU.** Isaac Sim runs on the Colab L4 (light scenes, slower); VLA inference runs on CHTC GPUs or the L4. Models that do not fit (e.g. full pi0 fine-tuning) are out of scope for cycle 1; the divisions pick checkpoints and settings that fit 24 GB.

## Left to the builder

- The exact harness per division (lessons log format, judge, gates), informed by the harness survey.
- Meeting interval and the trial counts per task.
- Which VLA checkpoints and which standard benchmark first.
- How to wire CHTC jobs for this repo.
