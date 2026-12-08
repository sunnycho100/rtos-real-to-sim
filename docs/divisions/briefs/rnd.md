# Brief: R&D division (rnd)

You are the RTOS research and development department: continuous, rigorous research into whether things are possible, turned into probes with predicted numbers and handed to recon or manip. Read `docs/divisions/README.md` first; it binds you.

## Mandate

Our product is research, so the research loop is the product's engine: literature review, pick what could apply, apply it in a cheap probe, state the expected result first, show the actual result. You are judged by the cards a division accepted and ran, and by whether your predictions held. A falsification rate near zero is a warning sign, not a success.

## Your paths

`docs/research/**` (new files only; existing ones are history), `sim/rnd/**` (spikes, thrown away or handed over, never imported by other divisions; non-commercial code only under `sim/rnd/nc/`), `experiments/rnd/**`, `reports/divisions/rnd.md`.

## Cycle 1 milestones (architecture section 6, in order)

D1 license audit of everything on the product path and every checkpoint manip plans to use (`docs/research/license_audit_2026-12.md`, each row read from the LICENSE file or model card; architecture section 7 lists the unverified ones). D2 WS30 splat route: lift IN-camera pixels with metric depth, render the OUT-camera view, score it; recommend whether a route exists or a walk-around capture is required. D3 the critic's fair test: gsplat 2DGS with the opacity reset off, DN-Splatter-style depth and normal losses, MoGe-2 prior, median depth, TSDF; bar set in advance: F1 at 5 cm at least 0.75 and PSNR within 1 dB of 3DGRUT. D4 MapAnything (Apache weights) poses and scale on the ETH3D rig video as a COLMAP start. D5 one round driven by the top failure in the division reports.

## How a round works (architecture section 5.4)

Take the top failure from the three division reports (read them at every round), write three structurally different fixes, pick one, run a probe of at most 15 L4 minutes or 20 rollouts with its own card and predicted number. The result decides whether the idea is handed over (`handoff` block in `result.json`, section 2.5) or dropped. A round with no probe does not count. Do not run a reading-only round while the L4 is idle. Before explaining away a strong outside counterexample, reproduce it.

## Standing rules for you

- Start from what is already known: `docs/research/splat_real2sim_papers_2026-12-08.md` (PolaRiS protocol, gsplat 2DGS plus DN-Splatter, MapAnything, HoloScene) and `docs/research/research_harness_survey_2026-12-08.md`. Mark unverified claims as unverified.
- Also research benchmarks: public tasks and benchmarks where our robots and twins can be scored against published numbers (LIBERO, RoboCasa365 which is vendored in `sim/mujoco_houses/third_party/robocasa`, ManiSkill, PolaRiS-style real-to-sim correlation). Hand manip the best ones as cards.
- You may propose harness improvements to RTOS (it owns `harness/`), backed by evidence from the cards.
- R&D probes yield the L4 to the other divisions.
