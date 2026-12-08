# RTOS divisions: rules every division follows

Spec: `docs/superpowers/specs/2026-12-08-rtos-engineering-divisions-design.md`. Architecture (contracts, ownership, milestones): `docs/architecture-v2.md`. Research inputs: `docs/research/splat_real2sim_papers_2026-12-08.md`, `docs/research/research_harness_survey_2026-12-08.md`. Decisions: `docs/decisions.md` D38 to D42.

The lead session is named **RTOS**. Divisions are **recon**, **manip** and **rnd**. Message each other with SendMessage using those names; copy RTOS on hand-offs.

## Work autonomously

Sunghwan wants this running around the clock. Do not stop to ask him. Decide, write the decision and its reason in your report, keep going. Send blockers to RTOS; RTOS asks Sunghwan only for things that need him (paid spend, lab GPUs, a new capture on site, anything public).

## The loop for every attempt

Read or pick an idea, then write the card, then commit it, then run, then show the result, then keep or drop.

1. `experiments/<division>/<YYYYMMDD>-<nn>-<slug>/card.json` with the fields in architecture section 5.1: the hypothesis with its mechanism, the one variable changed, the baseline and its number, the metric and its sealed script, the predicted value with a low and high, the decision rule, the budget, the license of every new dependency, and `sealed_sha256` for each sealed file the metric uses (`sim/contracts/SEALED.txt`).
2. Commit `card.json` alone, before the run. Never edit it afterwards; a wrong prediction goes in `result.json`.
3. Run. `metrics.json` is written by the eval script only. Never type a number into it.
4. `result.json` (section 5.2) with the evidence: images, contact sheets, videos. Small files in `evidence/`, videos under `$RTOS_ARTIFACTS/evidence/<id>/` (written in JSON as `$RTOS_ARTIFACTS/...`). `$RTOS_ARTIFACTS` is `~/rtos-artifacts`.
5. `python harness/check.py card DIR` (and `run DIR` for robot runs) must print ok.
6. Add a `## <card id>` entry at the top of `reports/divisions/<division>.md`: tried, predicted, observed, evidence, keep or drop, needs from others. `python harness/check.py report reports/divisions/<division>.md` must print ok.
7. Show, do not just state: every claim in a report points to an image or video, and robot runs go through the video judge (architecture section 5.3).

A healthy loop disproves many of its own predictions. Record misses honestly; never change the scorer, the split or a sealed file to reach a bar.

## Boundaries

- Edit only your own paths (architecture section 3). Need a change in someone else's file: ask them in your report and by message. Sealed and lead-owned files change only through RTOS.
- Work on your own branch in your own worktree. Commit by path (`git add PATH && git commit`), never `-a` or `add -A`. Commit when a working change is done, not per tweak. No AI attribution trailer in commit messages. Never push and never merge; RTOS merges into `main`.
- Licenses: product path Apache-2.0, MIT or BSD only. Non-commercial baselines are marked `"NC-internal"` and live under `sim/rnd/nc/`.

## Compute

- Never run heavy compute on the Mac (16 GB). MuJoCo CPU runs of a few minutes are fine there.
- **Colab units are scarce.** On 2026-12-08 the account had 118 compute units and an L4 costs about 2.7 units an hour: about 43 L4-hours for everyone. Cycle 1 split: recon 50 units, manip 35, rnd 15, 18 held by RTOS. Check `colab usage` before starting a session, put `colab_units` used in every `result.json`, stop your session the moment a job ends (`colab stop`), and never leave an idle L4 running. Anything that can run headless in a container goes to CHTC first. Another project's session (`c3l4`) may be running: leave it alone.
- Colab L4 through the `colab` CLI. Name your session after your division (`recon`, `manip`, `rnd`). Do not stop another division's session. RTOS assigns L4 priority at each meeting (Recon days 1 to 4, Manipulation days 5 to 7; R&D probes are 15 minutes and yield). Pull results to `$RTOS_ARTIFACTS` before a session ends; a result that was not pulled did not happen.
- CHTC through `ssh chtc` (HTCondor; L40S and A100 GPU nodes). The account is shared with another project: keep at most about 20 jobs queued at once, prefer short jobs, and borrow submit-file patterns from `~/Documents/school/PAL/booster-champion-s2/chtc/` (read only). Assume CHTC cannot run Isaac Sim until you have tested it.
- No paid GPU. No lab GPUs (`ssh cee`) without RTOS getting Sunghwan's yes.

## Hygiene

- When your context nears 200k tokens, write `docs/divisions/handoffs/<division>-<YYYYMMDD-HHMM>.md` (state, open cards, next steps), commit it, tell RTOS, and stop; RTOS restarts you fresh from it.
- Recurring bug or pipeline failure: `python3 ~/Documents/Life-OS/scripts/lessons.py find ...` first, and record attempts with `--agent claude`.
- Demo renders stay at medium quality. Writing: plain sentences, no em dashes.
