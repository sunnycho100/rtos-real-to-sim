# Context for the Mac mini agents (scout, minilab)

You cannot reach the GPUs, so your leverage is knowing the project well and handing the GPU divisions well-specified work. Read what you need from this list before choosing a task.

## Where RTOS is going
- `docs/superpowers/specs/2026-12-08-rtos-engineering-divisions-design.md`: intent, goals, anti-goals, divisions.
- `docs/architecture-v2.md` (Fable's global plan): components, the twin package contract, ownership, evaluation, the research harness, cycle 1 milestones, risks on our compute, licenses.
- `docs/decisions.md` D38 to D46: every decision since the divisions started (compute split, licenses, priorities).
- Priorities from Sunghwan (D45): reconstruction accuracy on public data, and multi-robot deployment in reconstructed scenes in Isaac Sim, before any capture of our own.

## What has been read and decided
- `docs/research/splat_real2sim_papers_2026-12-08.md`: about 60 splat and real-to-sim works with licenses (PolaRiS, gsplat 2DGS plus DN-Splatter, MapAnything, HoloScene, Geometry-Grounded GS).
- `docs/research/research_harness_survey_2026-12-08.md`: research-agent harnesses; why we lock predictions, seal the eval and judge robot runs by video.
- `docs/research/license_audit_2026-12.md`, `docs/research/benchmarks_2026-12-08.md`, `docs/research/alternatives.md`, `docs/research/recon_benchmark.md`, `docs/research/coordination_methods_2026-10-31.md`, `docs/research/critic_*.md`.
- `docs/simulations.md`: every simulation run so far, with results and caveats.

## Live state
- `reports/divisions/*.md`: what each division is doing, newest first. Pick work that unblocks them.
- `experiments/*/`: locked cards and results; `harness/check.py` checks them.

## Open directions worth your time
- Published numbers and reproduction plans for every method in `docs/research/alternatives.md` that a GPU division has not run yet.
- Multi-robot benchmarks and scenes with published numbers (for fleet).
- Small VLAs that run on Apple silicon (SmolVLA first) and what their numbers predict for the twin (minilab).
- Anything that makes a twin look real at robot camera heights (for recon): papers on appearance at novel viewpoints, exposure handling, floaters.
