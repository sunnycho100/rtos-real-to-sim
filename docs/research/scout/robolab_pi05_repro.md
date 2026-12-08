# RoboLab pi0.5 DROID: reproduction plan

Date 2026-12-08. Goal: match the published pi0.5 number on RoboLab-120 (28.0%, 336 of 1200, 10 episodes per task, `pi05_droid_jointpos`; leaderboard, as recorded in `docs/research/benchmarks_2026-12-08.md`, not reopened here, the leaderboard page is unverified by me). Everything below was read from the NVlabs/RoboLab README and `policies/pi0_family` README on 2026-12-08 unless marked unverified.

## Setup

- License: Apache-2.0 framework; third-party terms in `THIRD_PARTY_NOTICES.md` (not read). Pi0.5 weight license unverified.
- Stack: default `isaac50` (Isaac Sim 5.0, Isaac Lab 2.2.0, Python 3.11). `isaac51` and `isaac60` (beta) exist but are mutually exclusive in one venv. Use `isaac50`: the README warns outcomes are not invariant across simulator versions (PhysX contact differences), so compare on the same stack as the leaderboard (which stack the leaderboard used is unverified).
- Install: `sudo apt install ffmpeg`, `uv venv --python 3.11`, `uv sync --extra isaac50`, `uv run pytest tests/` (verification suite, headless), `export OMNI_KIT_ACCEPT_EULA=Y`. Needs an RTX GPU, 48 GB+ recommended, about 8 GB disk. Driver version not stated.
- Policy server runs in a separate venv (README: never the same venv as RoboLab): clone `github.com/xuningy/openpi` (a fork, not upstream openpi), then
  `XLA_PYTHON_CLIENT_MEM_FRACTION=0.5 uv run scripts/serve_policy.py policy:checkpoint --policy.config=pi05_droid_jointpos --policy.dir=gs://openpi-assets-simeval/pi05_droid_jointpos`
  Install the client into the RoboLab venv: `uv pip install -e ../openpi/packages/openpi-client`.
- Client: `uv run python policies/pi0_family/run.py --policy pi05 --headless` (defaults to `localhost:8000`; `--remote-host`, `--remote-port`, `--remote-uri` override). Smoke: `--task BananaInBowlTask --num-envs 10`. Resume with `--output-folder-name`.

## Expected number and cost

- Target 28.0% (336 of 1200). With 1200 episodes the binomial standard error is about 1.3 points, so within 3 points of 28 is a match.
- Cost: README says 30 GPU hours per 100 tasks at 1.4 it/s (about 200 ms per inference step). RoboLab-120 at 10 episodes is then roughly 36 GPU hours if the figure counts one episode per task; whether it already counts the 10 episodes, and how much `--num-envs` parallelism saves, is unclear. Treat 36 hours as an upper bound, to be checked by the smoke run.
- Fit: the README recommends 48 GB, and the server takes up to half the GPU by JAX fraction. One 96 GB RTX PRO 6000 on CHTC holds both; a 48 GB L40S probably does (unverified). The AWS floor of 32 GB g6e.xlarge is likely too small.

## Pitfalls

1. Use `pi05_droid_jointpos`, not `pi05_droid` (velocity). The leaderboard entry is the joint-position one.
2. The `gs://` checkpoint path: the README does not say how to authenticate. Public openpi-assets buckets allow anonymous reads; whether `openpi-assets-simeval` does is unverified. Pre-download on a login node and point `--policy.dir` at the local copy; CHTC compute nodes may lack outbound access.
3. Server port is not stated in the README; match client default 8000.
4. Isaac Sim in Apptainer on CHTC is untested (manip's M3). The first gate is `uv run pytest tests/` inside the container, then the 10-env BananaInBowl smoke.
5. Subtask progress is on by default and adds a score and reason; the headline number is success only, so record both.
6. `--init-pose-noise` is off by default; leave it off to match the leaderboard.
7. Episodes per task for the 28.0% entry is from the leaderboard (10), but the README does not state a default; set it explicitly and log it.

## Cheap staging (each gate is a card candidate)

1. `pytest tests/` passes in the container (CPU of the job, one GPU, about 10 minutes, unverified).
2. BananaInBowlTask, 10 envs: records time per episode and verifies the server link.
3. A 10-task slice, then the full 120.

Division to act: manip, after M3 shows headless Isaac runs on CHTC. Draft card: `docs/research/scout/cards/pi05-robolab-120.json`.

## Addendum 2026-12-08: leaderboard reopened, target confirmed

Source: research.nvidia.com/labs/srl/projects/robolab/leaderboard.html?family=all (fetched through a page summarizer, rows unverified verbatim). The pi0.5 row reads 28.0%, 336 episodes, rank 12 tied with VoLo (28.2%, 339). The "Episodes" column prints "120010 eps/task", which I read as 120 tasks at 10 episodes per task (336 of 1200 matches 28.0%). Other pi-family rows on the same board: pi0-FAST 15.5%, pi0 5.0%, GR00T N1.6 7.2%, paligemma-binning 3.4%. Top rows (AMP1 86.0%, TG-WGI-RSI 61.0%, Lakeside 51.0%) use a different size, "300025 eps/task", read as 300 tasks at 25 per task, so they are not comparable to the 120-task rows. The page marks some policies as verified, closed-weight or trained on simulation data, but the text does not show which rows carry which marker. The project page lists the leaderboard as coming soon and one page says submissions are paused (search snippet, not opened), so the numbers may change.
The paper (arXiv 2604.09860) abstract names no per-model number; a search snippet quotes about 30% for pi0.5 on RoboLab-120 (not opened in full). The 28.0% target stands.

## Addendum 2026-12-08: leaderboard row quoted, license split read

Sources: the leaderboard page (fetched through a summarizer, which quoted the pi0.5 row verbatim), GitHub API and raw `LICENSE`, `README.md` and `THIRD_PARTY_NOTICES.md` of NVlabs/RoboLab (read directly).

- The pi0.5 row reads "12-TIE | π0.5 | VLA | 336 / 120010 eps/task | 28.0% | Score 43.4 | 3.3B | 8 GB | RGBP". Difficulty split: Simple 29.7% (190 of 640), Moderate 31.5% (123 of 390), Complex 13.5% (23 of 170). Capability split: Relational 33.8%, Visual 23.8%, Procedural 21.8%. A second paper (arXiv 2611.18562 Table 5, via search snippet, unopened) lists 28.0% and 29.7% too. The paper abstract's "about 30%" is the Simple column or a rounding, not a different run. The 28.0% target stands.
- A search snippet said the repo is CC-BY-NC-4.0. That is wrong for the code: `LICENSE` is Apache-2.0 and the API reports Apache-2.0.
- But the bundled assets are mostly non-commercial: scenes, fixtures, materials, robots and the handal, hope, basic, fruits_veggies and objaverse object folders are CC BY-NC-SA 4.0; hot3d is CC BY-SA 4.0 with a non-sale restriction; ycb is MIT; vomp CC BY 4.0; backgrounds CC0. So RoboLab is a measurement benchmark (NC-internal), and no RoboLab scene, object or robot asset may enter a product-path twin.
