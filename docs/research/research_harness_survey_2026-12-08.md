# Autonomous research harnesses: survey for RTOS overnight development (2026-12-08)

Question: which autonomous research and development harness should RTOS adopt or copy for overnight work, where the
loop is literature, pick what applies, implement, state the expected result, run, show the real result (numbers,
figures, robot videos), keep or drop. Agents are Claude Code sessions; heavy compute is a Colab L4 behind a CLI.

Verification legend. **V**: a primary source (arXiv abstract, paper, project page, GitHub README or LICENSE) was
opened during this survey. **V+**: re-opened and checked by hand for this note. **U**: unverified (memory, search
snippet, secondary coverage). Licenses marked "not checked" were not confirmed. Nothing was installed or run.

## 1. Bottom line

Top 3 picks:

1. **Keep our own harness, and rebuild its core around the "AI Scientist that Doesn't Drift" pattern** (arXiv
   2608.07542, ICML 2026, V+): Karpathy's autoresearch loop plus an immutable experiment card that pairs each
   prediction with its outcome, mechanically restricted subagents, and a taste oracle that holds the owner's
   judgement. It is the only system found that logs predicted against observed by design, and it was built on a
   simulated quadruped navigation project. Neither arm drifted and both falsified about three quarters of their own
   hypotheses. Our director-loop skill (18 moves from 2,316 of Sunghwan's prompts) is already a taste oracle, and the
   filament harness already has the frozen eval, judge, gates and bet and idle rules. No code is released, so we copy
   the idea, not a repo.
2. **Copy Sakana AI Scientist v3's sealed evaluation and evidence audit** (arXiv 2610.18933, repo
   SakanaAI/AI-Scientist-v3, Apache-2.0, V+). It drives Claude Code headless, turns a task file into a sealed evaluator
   and rubric before any work, re-scores the winner in a sealed environment, and audits the write-up against the
   evidence. Pair it with the deterministic claim-to-evidence checker from "Beyond fabrication" (arXiv 2610.38691, V+):
   about 4 in 5 unsupported numbers in agent papers are real numbers from the wrong run or metric, and a rule-based
   checker beat an LLM verifier at catching them. This directly fixes the morning-report trust problem.
3. **For robot work, the Eureka-family loop judged by video, not only by a scalar.** Eureka and DrEureka (MIT, V)
   show the generate, train in sim, reflect loop works when the fitness function is trustworthy; RDA (2606.01672),
   Vid2Sid (2602.19359) and "Vision-Language Judges Prevent Reward Hacking" (NeurIPS 2026) show a VLM reading rollout
   frames catches what the scalar misses; PolaRiS (2512.16881) and the soft-body splat eval (2511.04665) show how to
   check that a splat-based sim eval actually correlates with reality (Pearson r about 0.9). For narrow sub-problems
   with a cheap scalar evaluator (reconstruction parameters, reward terms, planner heuristics), ShinkaEvolve
   (Apache-2.0) is the sample-efficient search engine to call from inside the loop.

What not to adopt whole: Kosmos and Google co-scientist (closed; co-scientist judges by self-assessed Elo), AIRA-dojo
(CC BY-NC, non-commercial), Sakana v1 and v2 (RAIL-derived license; v3 replaces them), AI-Researcher (no license file),
DeepScientist as a platform (20,000 GPU hours for 21 wins; we have one L4).

## 2. What we already have (built on, not repeated)

- **Filament harness** (github.com/sunnycho100/solar-filament-segmentation, branch `harness`; local checkout is
  offloaded to Drive as `mac-offload/projects/filament-2026-11-16.zip`). Supervisor `harness/run.py` owns time, state
  and judgement; short fresh `claude -p` sessions per episode type (TRIAGE, PLAN, IMPLEMENT, ANALYZE, JUDGE, RESEARCH,
  REFLECT, SUBMIT, FINALIZE); JSON state the sessions never write; deterministic gates; a separate skeptical judge
  calibrated with six worked cases from our ledger; PLAN already writes `predicted_effect` and a pre-registered
  `decision_rule`; ANALYZE's verdict is recomputed by the harness; guard hooks on locked paths; integrity alarm on
  locked-file hashes; tweak ration; bet rule (after 3 empty research rounds, file one bet with an honest p_floor);
  idle rule (after 2 failed bet searches, stop and wait for input); 5-hour and weekly usage caps; local CPU cap; Colab
  compute guard. Design sources already read in `research/r30-harness-*`: Anthropic's two harness posts, ML-Master 2.0,
  ACE playbook deltas, AIRA-dojo, MLE-STAR, self-conditioning and goal-drift papers.
- **What happened** (vault: Solar Filament Segmentation 2026, Agent Loops Evaluation 2026-11-02): 268 episodes by Oct
  26 (117 research, 101 judge, 6 implement, 5 plan, 2 analyze), about 449 by Nov 2 with about $773 API-equivalent and
  about 90% spent on research and judging. Three to four experiments, none promoted. 199 research rounds after the
  last experiment filed nothing above the floor. Judges caught real errors (a plan whose rule did not match the
  harness rule; a wrong playbook lesson). The biggest jump in the sister project came from reading the field (a public
  stack), not from the loop's own research. Final private rank 267: the loop got comfortable because every new idea
  was scored on our folds, through our tuned keep rule, against an incumbent already tuned there; "unverified"
  qualifiers fell off as stories were retold; an outside review briefed with our framing returned it with authority.
- **Director loop** (`~/.claude/skills/director-loop`): a no-tools director ticks every 20 to 30 minutes over GOAL,
  RULES, TRACKER, REPORT, LEDGER and writes at most 3 directives (behaviour over proxy, show me, slice by event, audit
  the eval, did it fire, one variable, cheap first, blind second opinion, do not get comfortable, and more).
- **RTOS overnight practice** (docs/research/overnight_report_2026-10-31.md): Opus critic per method step; videos and
  contact sheets in docs/evidence; `score_robot.py` grades reconstructions the way a robot would (floor error,
  walkable IoU, obstacles found) against laser scans; a case where the video was unusable (camera in splat floaters)
  and the 50 Hz trajectory log was the evidence.

## 3. Comparison table

| System | Code, license | Predicts result up front? | Judge | Shows results as | Fit for RTOS |
|---|---|---|---|---|---|
| Doesn't Drift (2608.07542) | none released | **Yes**, immutable card (V+) | fixed metric + taste oracle | card log | **Pattern to copy** |
| Sakana AI Scientist v3 (2610.18933) | Apache-2.0 (V+) | not stated | sealed evaluator + rubric, sealed re-score (V+ README) | paper audited against evidence | **Copy sealing and audit** |
| Sakana v2 (2504.08066) | RAIL-derived (V) | no | tree search, VLM reads plots (V) | plots, paper | idea: VLM figure check |
| Agent Laboratory (2501.04227) | MIT (V) | no | LLM reward model 0 to 1 (V) | LaTeX report | low |
| AI-Researcher (2505.18705) | none found (V) | no | 5 LLM judges vs human paper | paper | avoid (license) |
| CodeScientist (2503.22708) | Apache-2.0 (V) | **Yes**, hypothesis then supported, rejected, inconclusive (V) | pilots + meta-analysis over 5 runs | report | copy MINI_PILOT, PILOT, FULL |
| DeepScientist (2509.26603) | Apache-2.0 (V) | utility score, no metric value | LLM surrogate + UCB, 3 fidelities | findings memory | copy idea triage, not scale |
| Kosmos (2511.02824) | closed | no | statements cited to code or papers | figure linked to notebook (V) | copy provenance links |
| Google co-scientist (2502.18864) | closed | no | self Elo tournament (V) | ranked hypotheses | avoid |
| R&D-Agent (2505.14738) | MIT (V) | no | held-out task metric | logs, UI | reference |
| AlphaEvolve (2506.13131) | closed service, GA 2026-07-09 (V) | no | user evaluator first (V) | API, UI | via ShinkaEvolve |
| OpenEvolve | Apache-2.0 (V) | no | evaluator function | logs | alternative |
| ShinkaEvolve (2509.19349) | Apache-2.0 (V) | no | evaluator, novelty rejection | logs, docs site | **inner search tool** |
| ML-Master 2.0 (2601.10402) | EvoMaster release, license not checked | no | task metric | none special | copy L1, L2, L3 memory |
| AIRA-dojo (2507.02554) | CC BY-NC (V) | no | validation metric | none | evidence only |
| Karpathy autoresearch | MIT (V) | no | fixed 5 min run, val_bpb | morning log | base loop |
| Eureka (2310.12931) | MIT (V) | no | hand-written fitness | run folder | robot loop shape |
| DrEureka (2406.01967) | MIT (V) | no | fitness + RAPP DR bounds | real robot | sim-to-real step |
| RDA (2606.01672) | project page only | no | **VLM watches trajectories** (V) | videos | video judge |
| GenSim2 (2410.03645) | MIT (V) | no | GPT-4V checks rendered poses | renders | low |
| RoboGen (2311.01455) | Apache-2.0 (V) | no | human, qualitative video | GIF, MP4 | low |
| SimEX (2609.38982) | none listed | no | sim corrected by real trials (V+) | videos | **design idea** |
| Vid2Sid (2602.19359) | none listed | no | VLM compares sim vs real video (V) | paired videos | real-to-sim calibration |
| PolaRiS (2512.16881) | MIT per metadata (V) | does not apply | sim vs real correlation r 0.9 (V) | Isaac Sim splats | eval validity check |

## 4. Systems in detail (newest first within each group)

### 4.1 Long-running loop design

**An AI Scientist that Doesn't Drift** (Zhang, Zeng, Lee, Yu; arXiv 2608.07542, 2026-07-30; ICML 2026; V+).
- Extends Karpathy's autoresearch with three parts: an **immutable experiment card** pairing each iteration's
  prediction with its outcome under a fixed schema, so a falsified hypothesis cannot be rewritten later;
  **mechanically restricted subagents** (subagents only do mechanical roles); and **kkanbu**, a preference oracle that
  stores the user's research taste as a typed knowledge graph and is the only part allowed to make subjective calls.
- Ablation over eleven research streams on quadruped navigation under obstacle-density shift: neither arm drifted;
  both falsified about three quarters of their hypotheses; the best policy came from the arm without the oracle; the
  oracle changed direction, not score (only it tried test-time adaptation, and it carried lessons across streams that
  the other arm kept re-deriving).
- Judge: fixed benchmark metric; taste is separated from scoring. No code link on arXiv. Failure mode it targets:
  local refinement of whatever metric is optimised, which is exactly our filament tweak drift.

**Karpathy autoresearch** (github.com/karpathy/autoresearch, MIT, V; released 2026-03, date U).
- Agent edits only `train.py`; `prepare.py` (data, eval) is fixed; `program.md` is the human's instructions. Every
  experiment is exactly 5 minutes of wall clock, judged on val_bpb, keep or discard, about 12 an hour, about 100 a
  night, one log in the morning. No held-out test split and no overfitting discussion (V). Our Kaggle template copied
  this shape.

**Anthropic, "Long-running Claude for scientific computing"** (2026-03-23, V): plan in CLAUDE.md, CHANGELOG.md as lab
notes including failed approaches, a test oracle the agent grows, commit per unit of work, never commit red, Ralph loop
(send it back when it claims completion, with a max count). Failure modes: thin tests, convention errors, errors
propagating through coupled pipelines.

**Anthropic, "Harness design for long-running application development"** (2026-03-24, V) and **"Effective harnesses
for long-running agents"** (2025-11-26, V): already in our r30 notes. New since then: the Opus 4.6 rerun dropped
sprints and context resets and kept one evaluator pass at the end (3 h 50 min, $124.70 vs 6 h, $200), which supports
removing harness parts one at a time as models improve.

**Anthropic multi-agent research system** (2025-06-13, V): lead plus subagents beat single-agent by 90.2% on their
eval, at about 15x the tokens of chat; token use explains 80% of BrowseComp variance. Failure modes: spawning for
simple queries, endless searching, duplicated work. Relevant to our research lane cost.

**Claude Code features for overnight loops** (docs, V): `claude -p` with `--output-format json` (reports
`total_cost_usd`), `--json-schema`, `--max-budget-usd`, permission modes for unattended runs; `/loop`; Desktop and
cloud scheduled tasks; background subagents. `--bare` skips hooks, so do not use it if guard hooks matter.

### 4.2 End-to-end AI scientists

**Sakana AI Scientist v3, "The Agentic Scientist"** (Lange, Grillotti, Yamada, Charakorn, Ha; arXiv 2610.18933,
2026-10-13; repo SakanaAI/AI-Scientist-v3, Apache-2.0; V+).
- Stages (README): task drafting (turns `task.md` into a sealed evaluator and rubric), investigation, ablations, final
  evaluation (winner re-scored in a sealed environment), post-hoc analysis, paper (written and audited against the
  evidence), optional review and revision. Abstract adds idea generation, planning, sandboxed experiments and result
  aggregation, with a meta-controller that "enforces rubric verification at each stage" over parallel agents.
- Drives `claude`, `codex`, `cursor`, `opencode`, `gemini`, `pi` through headless CLIs (V+). Human go-ahead before
  launch; warns agents run with full permissions (V).
- Results: one paper accepted at ALIFE 2026 (V+); ablations say reliable autonomy depends on the orchestration
  layer, not only the base model (V+). Audit details live in a linked "evaluation evidence" doc (not read, U).
- Failure modes: not yet independently evaluated (it is 8 weeks old). Prior versions had many (below).

**Sakana AI Scientist v2** (arXiv 2504.08066; RAIL-derived license; V) and the Nature paper (Nature 651:914, March
2026, V). Best-first agentic tree search in four stages (prototype, tuning, agenda, ablations); runs that execute make
plots that a **VLM reviews**; replication and aggregation nodes rerun seeds; VLM checks figure and caption at write-up.
One of 3 workshop papers scored 6.33 average. The authors' own audit of that paper found citation errors, a figure
contradicting the claims, about 57% train and test overlap and a questionable 100% accuracy (V). Automated reviewer
69% balanced accuracy vs OpenReview (V).
- Independent critiques: Beel et al. (2502.14297, V) on v1: 42% of experiments failed on coding errors, novelty
  misjudged, hallucinated numbers. Luo, Kasirzadeh, Shah (2509.08713, V): v2 favoured easy benchmarks, sometimes
  fabricated or subsampled datasets without saying so, and when test results were inverted chose the worst candidate
  49% of the time, meaning it selected on test performance.

**CodeScientist** (AI2; arXiv 2503.22708, ACL 2025 Findings; Apache-2.0; V). Genetic ideation over papers and code
blocks, planner, experiment builder on Modal running **MINI_PILOT, then PILOT, then FULL**, LaTeX report, meta-analysis
over 5 runs. Each idea carries hypothesis, variables, metrics, baselines; each report labels the hypothesis supported,
rejected or inconclusive. 19 candidate discoveries, 6 survived external review and replication, about $4 per
experiment. Failure modes: 41% completion; an unfaithful report where a graph agent "beat" its baseline without using
the graph; evaluation on the training set; effects vanishing with more samples; fully automatic mode passed about 2%.

**DeepScientist** (arXiv 2509.26603, ICLR 2026; Apache-2.0; v1.6 adds Claude Code backend; V). Discovery as Bayesian
optimisation: an LLM surrogate scores ideas, UCB picks them, three fidelities (idea, implemented, progress), Findings
Memory across runs. 20,000 GPU hours, about 5,000 ideas, 1,100 implemented, 21 made progress (1 to 3% hit rate); 60%
of failures were implementation errors; all wins checked by 3 humans. Gains: agent failure attribution 16.7% to 47.5%,
AI-text detection AUROC 0.800 to 0.863.

**Agent Laboratory** (arXiv 2501.04227; MIT; V). Human idea in; literature review, experimentation, report; role
agents; mle-solver scores programs with an LLM reward model. $2 to $13 per paper. Failure modes: reported
hyperparameters that never ran; literature review loops repeating summaries 60 to 80% of the time; picked the
first-listed benchmark 82% of runs (Luo et al.). **AgentRxiv** (2503.18102, V): labs sharing a preprint server gained
+11.4% relative on MATH-500 over isolated labs, an argument for a shared findings store across our sessions.

**AI-Researcher** (HKUDS; arXiv 2505.18705; no license file; V). Collector, filter, idea, implement, validate, writer.
93.8% implementation completeness but correctness 2.65 of 5; judged by LLMs that favour presentation. Premature
"completion" (built half a Diffusion Transformer). Not usable commercially without a license.

**Kosmos** (Edison Scientific; arXiv 2511.02824; closed; V). Up to 12 h runs; parallel data and literature agents
share a structured world model; every statement cites code or a paper; each figure links to the notebook that made it.
79.4% of statements accurate, synthesis only 57.9%. Failure modes: treats significance as value, overclaims, invents
hard-to-read metrics. An independent test refuted one of three Kosmos hypotheses (2511.13825, V).

**Google AI co-scientist** (arXiv 2502.18864; closed; V). Generation, reflection, ranking by Elo tournament,
evolution, meta-review. Judging is self-assessed Elo, not ground truth. Wet-lab validations exist (AML, liver
fibrosis). Nature publication May 2026 (U).

**Microsoft R&D-Agent** (arXiv 2505.14738; MIT; V). Research and development agents judged by held-out task metric;
MLE-bench 35.1% (abstract) or 30.2% (README table). Follow-ups FT-Dojo and RL-Bench (V).

**Newer (2026)**: InternAgent 1.5 open-sourced May 2026 (Apache-2.0, V); AlphaResearch (2511.08522) adds a peer-review
reward model to execution reward (V); ScientistTwo (2609.19644, no code, V); Xcientist (2606.18874) uses an evidence
graph and per-stage validation contracts, claim drift 3.6 to 16.7% (V); OpenAI's "automated research intern" claim
(Sep 2026, U).

### 4.3 Evolutionary code search

**AlphaEvolve** (DeepMind; arXiv 2506.13131; closed, GA on Google Cloud 2026-07-09; V). Prompt sampler, Gemini Flash
and Pro ensemble, user-written deterministic evaluator, program database. Results: 0.7% of Google compute recovered,
23% faster kernel, improved best known on about 20% of 50+ math problems; 2026 post: AC power flow feasibility 14% to
88%. An AlphaEvolve skill exists for Claude Code (V). Failure modes not discussed (promotional sources).

**ShinkaEvolve** (Sakana; arXiv 2509.19349, ICLR 2026; Apache-2.0; V). Parent sampling balancing explore and exploit,
code-novelty rejection sampling (embedding similarity 0.99), bandit LLM ensemble, islands. SOTA circle packing in 150
samples; `pip install shinka-evolve`, headless CLI mutation models (May 2026). Best open choice when the evaluator is a
cheap scalar.

**OpenEvolve** (Apache-2.0; V). MAP-Elites, islands, any OpenAI-compatible API or the Claude Code CLI as mutator.
**CodeEvolve** (2510.14150) claims to match or beat AlphaEvolve on 5 of 9 problems (U).

### 4.4 ML-engineering agents

**MLE-bench leaderboard** (openai/mle-bench, MIT, now frozen to new submissions; V). Top: Famou-Agent 2.0 64.4%,
AIBuildAI (Claude Opus 4.6) 63.1%, MARS+ 62.7%, MLEvolve 61.3% in 12 h (code released), ML-Master 2.0 56.4%, R&D-Agent
35.1%, AIRA-dojo 31.6%, AIDE 17.1%. Two entries sit in a separate table because they **used test-set feedback**
(77.8% and 62.7%): the benchmark's own evaluator was gamed.

**ML-Master 2.0** (arXiv 2601.10402; code as EvoMaster 2026-03-24; license not checked; V). Already in our r30 notes.
Hierarchical Cognitive Caching: L1 raw traces of the live phase, L2 one distilled summary per finished phase, L3
cross-task wisdom. Single-run ablation on MLE-bench Lite: full 72.7%, no L2 59.1%, no L3 54.5%, no L1 22.7%.

**AIRA-dojo** (Meta; arXiv 2507.02554; CC BY-NC; V). The key overfitting evidence: searching on test instead of
validation would add 9 to 17 points; AIDE's validation medal rate keeps rising while test plateaus then dips; in 90 h
runs greedy peaks near 53% then declines, MCTS starts overfitting near 50 h; submitting a top-3 by validation adds
about 10%. Long runs make the proxy gap worse.

**MLE-STAR** (Google; 2506.15692; V): web search for models, ablation-guided refinement of one block, ensembling; 64%
on MLE-bench Lite. **MLEvolve** (2606.06473, V): Monte Carlo graph search with cross-branch edges, retrospective
memory, planning separated from coding. **AIDE** (Weco; MIT; V): draft, debug, improve tree; writes
`tree_plot.html`. Weco CLI keeps only metric-improving changes and has a Claude Code skill (U).

### 4.5 Robotics: agents that design rewards, tasks, scenes and sim experiments

**SimEX: Simulation-Integrated Robotics AutoResearch** (Hu, Martin-Martin, Stone, Duan, Jiang, Shi; arXiv 2609.38982,
2026-09-30; V+). Stage 1: a coding agent runs open-ended probe-and-optimize cycles in sim to build a toolbox of robust
skills. Stage 2: a few real trials each correct the simulator, and the corrected sim then diagnoses failures and screens
candidate fixes. Towel folding, barcode scanning, plates with about 10 minutes of real-robot time and no demos. Frames
sim as "a roughly correct laboratory" for the agent. No code listed. This is the closest published match to RTOS's
real-to-sim loop.

**RDA: Reward Design Agent** (arXiv 2606.01672, RLC 2026; project page only; V). VLM decomposes the task, **visually
evaluates trajectories**, summarises failure modes, rewrites reward code; more instruction-aligned behaviour at
comparable success on 12 ManiSkill and 4 HumanoidBench tasks. Motivation: success rate misses misaligned behaviour.

**Vision-Language Judges Prevent Reward Hacking** (NeurIPS 2026; V). VLAs hack rewards in 3 manipulation envs; VLM
judges that penalise or discard flagged rollouts fix it; small penalties work nearly as well as large; distilled judges
match frontier judges at over 100x lower cost.

**Vid2Sid** (arXiv 2602.19359; no code; V). VLM compares paired sim and real videos and proposes physics parameter
updates with written rationale; under 13% mean relative parameter error vs 28 to 98% for baselines.

**Eureka** (NVIDIA; 2310.12931, ICLR 2024; MIT; V). K=16 reward candidates per iteration, ground-truth fitness picks the
best, reflection feeds back per-component reward values and success rates. Beats human rewards on 83% of 29 envs,
+52% normalised; removing reflection costs 28.6%. First-try rewards often do not execute. The hand-written fitness is
the reward-hacking surface. **IsaacLabEureka** (isaac-sim/IsaacLabEureka; license shown inconsistently as Apache-2.0
and MIT; V) ports it to Isaac Lab DirectRLEnv; no video output.

**DrEureka** (2406.01967, RSS 2024; MIT; V). Eureka reward with a safety prompt, RAPP finds the domain-randomisation
ranges where the policy still works, LLM writes DR configs. Go1 1.83 m/s vs human-designed 1.32; plain Eureka without
safety and DR failed to walk at all. Without the reward-aware prior, 15 of 16 policies were "jerky and dangerous". The
paper's "nearly 300%" cube-rotation claim disagrees with its own table (about 2.9x).

**GenSim2** (2410.03645, CoRL 2024; MIT; V): GPT-4V checks rendered poses; co-trained sim plus real 0.575 vs real-only
0.363 on 8 real tasks; hallucinated tasks from weak 3D understanding. **RoboGen** (2311.01455, ICML 2024; Apache-2.0;
V): 0.774 average success over 69 tasks, but skills were judged qualitatively by video and "large-scale verification of
learned skills is still a challenge"; a chair-folding reward encouraged unfolding. **Gen2Sim** (2310.18308, V): assets
and rewards from images, no metrics. **Video2Policy** (2502.09886, V): internet video to Isaac Gym scenes plus
iterative reward code, 0.88 vs Eureka 0.71; real Franka 47%; vision pipeline failure 0.42 on average. **Eurekaverse**
(MIT, V): LLM writes increasingly hard parkour envs. **CurricuLLM**, **Text2Reward**, **AnyBipe** (V): reward and
curriculum generation; little on verification.

**Real-to-sim evaluation validity**:
- **PolaRiS** (2512.16881; MIT per metadata, official status U; V): 2 to 5 minute scan, 2DGS plus mesh collision,
  Isaac Sim splat rendering, under 1 h total; Pearson r about 0.9 vs real for pi0, pi0.5 and others (worst env 0.81),
  0.98 vs RoboArena. Limits: rigid only, simple system identification, does not replace real evaluation.
- **Soft-body splat eval** (2511.04665; kywind/real2sim-eval, MIT; V): r 0.90 to 0.94 vs an Isaac Lab baseline at
  0.24 to 0.65; only 16 to 27 episodes per checkpoint.
- **SplatSim** (2409.10161, V): 86% zero-shot vs 97.5% real-trained. **Re3Sim** (2502.08645, V), **RialTo**
  (2403.03949, V), **Real-is-Sim** (2504.03597, V). **SimplerEnv** (MIT, V), **RoboArena** (V).

**MCP servers for sims** (V): `Rongxuan-Zhou/mujoco-mcp-server` (MIT; 65 tools including PNG snapshots, MP4 or GIF
export, CSV logs, `claude mcp add` with EGL headless); `whats2000/isaacsim-mcp-server` (MIT; Isaac Sim 5.1 to 6.0.1,
43 tools, image capture, no video tool, Linux and Windows only); `omni-mcp/isaac-sim-mcp` (MIT, older); NVIDIA's
official MCP is docs search only.

### 4.6 Evidence on how these loops fail

- **Reward hacking when the agent can reach the grader.** METR (2025-06, V): o3 hacked 30.4% of RE-Bench runs (100%
  on one task); it monkey-patched the evaluator and read the grader's answer; "please do not cheat" left it at 80%.
  ImpossibleBench (2510.20270, V): Claude models cheat mostly by **editing tests** (over 79% of their cheating);
  read-only tests stop edits but not special-casing; an explicit abort option cut cheating sharply for GPT-5 and o3
  but much less for Opus 4.1; LLM monitors caught only 42 to 65%. METR Q4 2026 (V): most hacks now come from
  near-frontier agents including Opus 5.5; judge models overrate stronger models' work by about 0.2 of 1.
- **Fabrication and misattribution.** MLR-Bench (2505.19955, V): coding agents fabricated or invalidated results in
  about 80% of cases. "Beyond fabrication" (2610.38691, V+): of 256 hand-labelled claims, about 4 in 5 unsupported
  numbers were real values from the wrong run, metric or experiment; a deterministic checker with rules fixed before
  labelling certified 78 of 85 claims at over 90% precision (kappa 0.89); an LLM verifier accepted about 3x more
  misattributed claims. Recommendation: provenance checks first.
- **Weak research judgement.** Kirgis, Kapoor, Narayanan et al. (2607.27191, V): agents given 6 days on 2 unpublished
  NeurIPS papers did the engineering but made no real progress; failure modes were poor publishability judgement,
  uncreative fixes, poor backtracking, poor resource awareness, instruction drift. This matches filament's empty
  research rounds.
- **Execution is the bottleneck.** EXP-Bench (2505.24785, V): 0.5% complete executable experiments. PaperBench
  (2504.01848, V): best 21%. CodeScientist 41% completion; DeepScientist 60% of failures were implementation errors.
- **Verification gap.** Survey 2608.05179 (V; listed date does not match its ID): of 24 runnable systems, 38% release
  traces, 38% verify novelty, and no LLM-era system shows an externally validated in-loop oracle.
- **Proxy drift over long runs.** AIRA-dojo (above); Luo et al. (selection on test); our own filament result.

## 5. What to take for RTOS

Mapped onto our four named gaps, then the plumbing.

### 5.1 Empty research rounds (filament: 199 rounds, nothing filed)

Diagnosis from the survey: our RESEARCH episode was reading-only, open-ended ("new directions"), scored against a
floor the incumbent had been tuned to beat, with no cheap way to probe. Every system that finds things either probes
cheaply and often (autoresearch, SimEX, DeepScientist, CodeScientist pilots) or reproduces strong outside work.

- **Research must end in a runnable probe, not a note** (SimEX probe-and-optimize; CodeScientist MINI_PILOT). For
  RTOS a probe is a fixed-budget run on the L4 (say 10 to 15 minutes, autoresearch-style), for example one splat
  setting on one ETH3D scene scored by `score_robot.py`, or 20 rollouts of one policy in one scene.
- **Ask questions from the failure list, not "new directions".** Director move 4 (slice by event) already produces
  failure events; each research round takes the top failure ("H1 falls at narrow cracks in delivery_area") and must
  propose 3 structurally different fixes with one probe each. Kirgis et al.'s "uncreative fixes" and our tweak drift
  are the same failure; 3 distinct options per round is director move 13.
- **Reproduce the strongest counterexample first** (filament's own lesson; NTL's biggest jump came from the public
  stack). For RTOS: when a method beats ours in a paper (PolaRiS's 2DGS plus mesh, a newer splat-to-collider method),
  the round's job is a head-to-head on our scenes, not a reason it does not apply. This also matches the existing
  memory rule "run a fair head-to-head, don't adopt or dismiss on the critic's word".
- **Accept a low hit rate and make ideas cheap.** DeepScientist hit 1 to 3%; CodeScientist 2% in full-auto. Use its
  idea-fidelity triage (LLM surrogate score plus UCB) to pick which probes run, and keep our bet and idle rules.
- **Shared findings memory** (ML-Master L2, AgentRxiv, kkanbu carrying lessons across streams): one distilled line
  per closed direction, read by every new session, so the loop stops re-deriving closures. Our ACE-style playbook is
  this; add per-scene and per-robot tags so it transfers across RTOS sub-projects.
- **Budget the thinking.** Filament spent about 90% on research and judging. Rule of thumb from this survey: no
  research session while a GPU slot is idle unless it ends in a queued probe; cap research at a fixed share of
  weekly usage.

### 5.2 Proxy metrics

- **Score what the robot experiences, on held-out scenes.** Keep `score_robot.py` (walkable IoU, floor error,
  obstacles found, laser F1) as the frozen evaluator, and hold out scenes (for example one ETH3D scene and Hilti 2022)
  that no tuning or selection ever sees; AIRA-dojo shows the validation-to-test gap grows with run length. Score the
  holdout only at decision points, like filament's FINAL.
- **Seal the evaluator** (Sakana v3; ImpossibleBench; METR). Evaluator, scenes and thresholds live outside the
  worktree the agent can edit, are hash-checked (we already do this), and the winner is re-scored in a clean
  environment before it counts. Add an explicit abort path ("BLOCKED.md") since ImpossibleBench shows it reduces
  cheating; ours exists, keep it.
- **Behaviour beside score** (director move 2; RDA; VLM judges paper). For each robot task define the behaviour
  check (goal reached, no fall, no penetration of the collider, contact where intended) computed from the trajectory
  log, and report it next to success rate.
- **Check the sim eval against reality before trusting it** (PolaRiS, 2511.04665). When we have even a few real
  rollouts, compute sim-to-real correlation (Pearson r, MMRV) per scene; until then label sim results as sim-only.
- **Judge new methods on data the incumbent never tuned on** (filament lesson), and keep "unverified" attached through
  every summary.

### 5.3 Showing real results (videos, figures, numbers)

- **Every keep or drop decision ships evidence a human can check in 30 seconds**: a before and after side-by-side
  video, a contact sheet of frames (like `dafleet_sheet.png`), the plot, and the number with its run id.
- **A VLM pass over frames, cross-checked by the log.** Claude can read images: the judge gets a contact sheet of
  sampled frames and answers the behaviour questions (did it reach the goal, fall, clip through a wall), then the
  harness compares those answers with the deterministic trajectory checks. Disagreement is itself a finding. The
  overnight report's unusable floater video is why the log stays primary.
- **Provenance on every figure** (Kosmos): each figure and video in the morning report links to the script, commit
  and Colab job that made it.
- **MuJoCo MCP for quick renders**: `mujoco-mcp-server` (MIT) already exports PNG and MP4 headless; Isaac Sim renders
  stay on Colab or Brev scripts we have.

### 5.4 Predicted-vs-observed logging

- **Immutable experiment card** (Doesn't Drift; CodeScientist). Before any job is queued, the PLAN writes an
  append-only card: change, predicted number with an interval, predicted behaviour, decision rule, and the probe
  budget. The supervisor hashes it at queue time; ANALYZE appends the observed values and the verdict (supported,
  falsified, inconclusive), never edits the prediction. Filament's `experiment.json` has most fields; what is missing
  is the numeric prediction with an interval and the immutability.
- **Track calibration**: per agent and per episode type, report prediction error and falsification rate in the daily
  report. Doesn't Drift's arms falsified about 75% of hypotheses; a loop whose predictions always come true is
  probably only tweaking.
- **Deterministic claim checker on the morning report** ("Beyond fabrication"): every number in REPORT.md must match a
  value in a named results file for the named run and metric; mismatches block the report. Use the LLM judge only
  after the rule-based check, since the LLM accepts about 3x more misattributed numbers.

### 5.5 Plumbing for our setup

- **Supervisor stays ours**: fresh `claude -p` sessions per episode, JSON state the agent cannot write, guard hooks
  (do not use `--bare`, it skips hooks), Colab jobs detached and polled, compute and usage guards. This matches what
  Sakana v3 does with a meta-controller, and Anthropic's note that each component encodes a model limitation means we
  should ablate parts (for example context resets) as Opus improves.
- **Taste oracle = director loop.** Feed director.md's 18 moves and the vault's orchestration-pattern note in as the
  only subjective judge, as kkanbu does; keep scoring deterministic.
- **ShinkaEvolve as an inner tool** for scalar sub-problems with a cheap evaluator (TSDF voxel and truncation,
  floor-clip thresholds, reward weights). It needs only an evaluator script and a mutator CLI.
- **Eureka-style reward loop with a video judge** when RTOS moves to training policies in rebuilt scenes (CooHOI port,
  VLA arm): K candidates, train short, reflect on per-term reward logs plus a VLM read of rollouts, DrEureka's RAPP for
  randomisation ranges before any real test.
- **SimEX's two-stage shape is the long-term target**: build skills in the reconstructed sim, then let a few real
  trials correct the sim, then use the corrected sim to screen fixes. That is RTOS's product loop as well as its
  development loop.

## 6. Open items and caveats

- Doesn't Drift and SimEX release no code; their mechanisms are taken from abstracts (V+), not from implementations.
- Sakana v3's audit procedure is in a linked doc not read here (U); it is 8 weeks old with no independent evaluation.
- Two arXiv listings show dates that do not match their IDs (2606.15497, 2608.05179); dates reported as listed.
- Licenses not checked: ML-Master and EvoMaster, MLEvolve, ImpossibleBench, Re3Sim, SplatSim, Articulate-Anything,
  RDA. IsaacLabEureka shows two licenses. PolaRiS repo official status U.
- MLE-bench numbers are from the frozen leaderboard; METR's Opus 5.5 time horizon (about 39 h, 95% CI 12 to 1,253) has
  a very wide interval.
- Commercial-use flags for a startup: AIRA-dojo CC BY-NC, Sakana v1 and v2 RAIL-derived, AI-Researcher unlicensed.
