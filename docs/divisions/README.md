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
   - **Blind judging runs on the Mac mini** (second Claude account, saves the laptop account's usage): copy the rule-built sheets to `macmini:~/jobs/rtos/judge/<card_id>/sheets/`, then `sh harness/mini_task.sh judge "card <id>: sheets in ~/jobs/rtos/judge/<id>/sheets/; questions: <verbatim>; reference image: <path or none>"`. The judge writes `~/jobs/rtos/judge/<id>/judge.json` and reports in `~/jobs/rtos/outbox/judge/`; pull judge.json back with scp. Brief: `docs/divisions/briefs/judge.md`. Literature, license and reading tasks go to scout the same way (`sh harness/mini_task.sh scout "..."`), not to a subagent of your own. Wait for a reply by grepping the outbox for your card id (`ssh macmini 'grep -l <card_id> ~/jobs/rtos/outbox/judge/*.md'`); never run `mini_task.sh read`, which moves the lead's shared read marker (P61).
   - **Contact sheets are event-anchored and built by rule, never picked after seeing the result:** 8 evenly spaced frames, plus 4 frames around the first step where the success predicate turns true (on a failed trial, the last 4 frames); use `harness/contact_sheet.py` (`pick_frames`, `build`). The camera must show the event the judge is asked about (a close view where the event is small, an overhead view where robots can occlude each other); a judge miss from the view is fixed by changing the camera for a rerun, never by relaxing the rule (unclear fails) or by re-judging a hand-chosen sheet.

**Decide from measurements and papers.** Every keep or drop rests on numbers we built and measured ourselves, read next to what the papers report. R&D keeps feeding ideas from the literature; a division that adopts an idea cites the paper in its card.

**Always compare with other methods.** Every `method` card names at least one alternative method from the literature or the other divisions and runs it head to head on the same scene, split and sealed scorer when it fits the budget; if it does not fit, the card says why and cites the alternative's published number. A result reported without a comparison is a demo, not a result. R&D keeps a running list of the alternatives worth testing.

A healthy loop disproves many of its own predictions. Record misses honestly; never change the scorer, the split or a sealed file to reach a bar.

## Boundaries

- Edit only your own paths (architecture section 3). Need a change in someone else's file: ask them in your report and by message. Sealed and lead-owned files change only through RTOS.
- Work on your own branch in your own worktree. Commit by path (`git add PATH && git commit`), never `-a` or `add -A`. Commit when a working change is done, not per tweak. No AI attribution trailer in commit messages. Message style (from 2026-12-08): subject `area: lowercase imperative summary`, area being the folder or component (`sim/manip: open the gripper on arrival`), about 50 characters, 72 at most, no trailing period, naming the specific change; a blank line and a short why-body wrapped at 72 only when the subject is not enough; no `feat:`-style keywords, no emojis. Never push and never merge; RTOS merges into `main`. **Main stays readable (from 2026-12-08):** commit freely on your branch; each division lands on main as one squash merge per finished work block, about 1-2 per division per day (5-8 main commits a day in total). Findings, reports and status updates are never main commits by themselves; meeting notes and morning asks go in one end-of-day commit; direct commits to main only for rules or harness changes other agents need at once.
- Licenses: product path Apache-2.0, MIT or BSD only. Non-commercial baselines are marked `"NC-internal"` and live under `sim/rnd/nc/`.

## Compute

- **The laptop only orchestrates.** No simulation, rendering, video encoding, contact sheets, builds or batch jobs on the laptop (it runs every Claude session and overheats). CPU work goes to the Mac mini (`ssh macmini`), GPU work to CHTC or the shared AWS L40S. Background waits poll at most once a minute. The lead watches the laptop's load and stops any division job that runs here.
- **Compute split (D43, agreed with the ECM project 2026-12-08):**
  - **CHTC is RTOS's main GPU** (`ssh chtc`, HTCondor; RTX PRO 6000 96 GB, L40S and A100 nodes; the NVIDIA Vulkan driver was present on the probe node, so headless Isaac Sim in an Apptainer container may work: manip tests that first in M3). Isaac Sim jobs exclude the nodes in `harness/chtc_bad_nodes.txt` (Vulkan fails there with the extracted driver; tell RTOS when you find a new one) and stop with an error if cameras give no frame. ECM keeps at most 2 GPU jobs there and has about 150 held jobs (leave them alone). Keep at most about 20 RTOS jobs queued at once, prefer short jobs, record each cluster id in `result.json`, and borrow submit-file patterns from `~/Documents/school/PAL/booster-champion-s2/chtc/` (read only).
  - **Colab belongs to ECM** through Dec 30 (the account allows one GPU session, `c3l4`). Do not start Colab GPU sessions.
  - **AWS, from credits, cheapest machine that fits.** CHTC (free) comes first; AWS is for what CHTC cannot do. The GPU quota is 8 vCPUs across G instances, so it can be one g6e.2xlarge (L40S, 64 GiB), two g6e.xlarge (L40S, 32 GiB each, the Isaac Sim floor) or a g5 or g6 for lighter GPU work. CPU quota is 200 vCPUs on-demand. Ask RTOS with the job, hours and the smallest instance you think fits; RTOS launches it and terminates it after (Isaac AMI disks are 512 GB and bill even when stopped).
  - **Mac mini** (`ssh macmini`, M4, 16 GB, no GPU) is shared with ECM for CPU work: MuJoCo batches, video encoding, contact sheets. Check its load before starting and keep to 4 processes. Drive it from your own Bash tool with `ssh macmini '...'`: start each command with `export PATH=/opt/homebrew/bin:$PATH` (non-login shells have no node or brew tools), run long jobs as `nohup caffeinate -i ... &`, keep job folders under `~/jobs/rtos/<division>/` (never `~/Documents` or `~/Desktop`, which Remote Login cannot read), pull results back with scp, and leave `~/jobs/ecm` alone.
- No GPU spend beyond the AWS credits. No lab GPUs (`ssh cee`) without RTOS getting Sunghwan's yes.

## Hygiene

- Never end a turn while one of your jobs runs without a background wait on it (Bash `run_in_background` with an until-loop on `condor_q` or the output file), so you are woken when it finishes. While a job runs, work the next thing that does not depend on it.

- When your context nears 200k tokens, write `docs/divisions/handoffs/<division>-<YYYYMMDD-HHMM>.md` (state, open cards, next steps), commit it, tell RTOS, and stop; RTOS restarts you fresh from it.
- Recurring bug or pipeline failure: `python3 ~/Documents/Life-OS/scripts/lessons.py find ...` first, and record attempts with `--agent claude`.
- Demo renders stay at medium quality. Writing: plain sentences, no em dashes.
