# fleet division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/fleet.md`).

## 20261209-49-deliveries-3r2dock-lacam3-nearestfree-pointmass-cpu

Tried: LaCAM3 (Kei18, AAMAS-24), a published MAPF solver, as the path planner for the three robots on two docks, with the nearest_free rule handing out tasks, through a fixed grid bridge (1 m cells, 1.8 s steps, in `sim/fleet/marl/lacam_plan.py`). An independent critic read the draft before the lock; its fixes went in first.

Predicted: 0 collisions, 493 tasks per hour (430 to 560, set from a dev run, not blind).

Observed: 0 collisions, success 1.0 (10 of 10), 499.5375 tasks per hour, mean end 43.24 s, closest approach 1.0 m. Card 48's joint search is faster on 10 of 10 seeds (796.41 tasks per hour). The ten seeds are close to one trial repeated: the 0.15 m start jitter is lost on the grid, so every seed ends at the same time. The judge agrees on 10 of 10 on both views, but the robots hardly came near each other.


Reading (scout's breakdown, `docs/research/scout/lacam_bridge.md`, replayed on this card's bridge floor on 10 of 10 seeds): the gap to card 48 is the 4-way, fixed-step motion model, with conflicts costing little. This card measures the grid bridge, not the solver, and does not claim the joint search beats LaCAM3 as a solver.
Evidence: sheets (whole scene and close-up at the closest pair) in `experiments/fleet/20261209-49-deliveries-3r2dock-lacam3-nearestfree-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261209-49-deliveries-3r2dock-lacam3-nearestfree-pointmass-cpu/`.

Decision: keep as a reference arm. No speed claim: the grid bridge costs time on its own, which card 50 measures.

Needs from others: none.

## 20261208-32-ippo-pipeline-sanity-reach-chtc

Tried: the IPPO training pipeline on a task any PPO setup solves (a point mass reaching a dock, dense progress reward), seed 42, 20000 steps on CHTC.

Predicted: reach rate 0.98 (0.9 to 1.0), mean time to dock 5.0 s (4.268 to 7.0).

Observed: reach rate 1.0 on 200 seeded starts, mean time to dock 4.306 s. The prediction held. The job finished before the CHTC outage and was read after it.

Evidence: `experiments/fleet/20261208-32-ippo-pipeline-sanity-reach-chtc/evidence/train_tail.txt` and `metrics.json`.

Decision: keep. The pipeline works, so the strict potential-based shaping card on the delivery task can go ahead.

Needs from others: none.

## 20261208-33-deliveries-2-ippo-progress1-swept-pointmass-chtc

Tried: card 31's setup (progress weight 1.0, no entropy bonus, IPPO, seed 42, 100000 steps on CHTC) with a swept contact penalty: the closest approach inside each step is charged, not only the end-of-step distance, so the policy cannot slide through the 0.65 m contact threshold between steps.

Predicted: 440 tasks per hour (250 to 520), success 0.8 (0.0 to 1.0), at most 1 collision (0 to 7).

Observed: seed 42 delivers every task on 10 of 10 seeds (tasks_done_share 1.0), 0 collisions, success 1.0, 448.5068 tasks per hour, mean end 48.16 s, closest approach 0.656 m (6 mm clear of contact), 20 near misses. Card 31 without the swept penalty had success 0.3 on the same scene. The trained policy is still slower than scripted nearest-first (faster on 0 of 10 seeds). The close-up judge on the closest-approach sheet, the view the card names for the contact question, agrees on 10 of 10. The whole-scene sheets answer unclear on the contact question on all 10 seeds, because a 6 mm gap is not visible there; that counts as a fail and is not used for the decision. Training seed 43 also delivers every task with 0 collisions and is slower (numbers in `result.json`); seed 44 does not learn the loop (tasks_done_share a third, bar 0.5), so 2 of 3 training seeds do.

Evidence: whole-scene and close-up sheets in `experiments/fleet/20261208-33-deliveries-2-ippo-progress1-swept-pointmass-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-33-deliveries-2-ippo-progress1-swept-pointmass-chtc/`.

Decision: keep the swept penalty for trained fleet cards; scripted nearest-first stays the baseline.

Needs from others: none.

## 20261208-38-deliveries-2-mappo-progress1-swept-pointmass-chtc

Tried: card 33's setup (progress weight 1.0, swept contact penalty, 100000 steps on CHTC) with MAPPO instead of IPPO, training seeds 42, 43 and 44.

Predicted: 440 tasks per hour (0 to 520), success 0.8, 2 of 3 seeds learning the loop (1 to 3).

Observed: 0 of 3 seeds learn the loop. Every seed has tasks_done_share 0.0, 0.0 tasks per hour and 0 collisions over the 180 s cap on all 10 sealed seeds. The checkpoints have NaN weights, so no robot moves. Card 33's IPPO had 2 of 3 seeds learning it. The cause of the NaN is not diagnosed and the first NaN checkpoint was not located.

Decision: drop; IPPO stays for trained fleet cards. Nothing was judged because no robot moves.

Needs from others: none.

## 20261209-51-deliveries-3r2dock-ccbs-jointsplit-pointmass-cpu

Tried: CCBS (Continuous-CBS, Andreychuk et al., IJCAI 2019 and AIJ 2022, MIT), a published solver that plans moves and waits of any duration, on the three robots and two docks, on the task split card 48's joint search chose (so this arm inherits that search), through a roadmap bridge (`sim/fleet/marl/ccbs_plan.py`: one speed, planned separation 0.75 m, a replan at every change of stop). An independent critic read the draft before the lock and its fixes went in first.

Predicted: 0 collisions, 640 tasks per hour (570 to 700) and an end time 1.2 times the CCBS-bridge floor (1.0 to 1.4), set from a dev run, not blind.

Observed: 0 collisions, success 1.0 (10 of 10), 653.7854 tasks per hour, mean end 33.706 s, closest approach 0.704 m, 40 near misses. Card 50's LaCAM3 on the same split (513.48 tasks per hour) is slower on 8 of 10 seeds, so the roadmap bridge removes most of the grid bridge's motion-model cost, and card 48's joint search (796.41) is still faster on every seed: CCBS keeps one speed for all robots and a larger separation. Within 1.4 times the CCBS-bridge floor on 8 of 10 seeds (the floor shares the one-speed model, so the ratio measures conflicts and waiting). The close-up judge agrees on 10 of 10; the whole-scene judge on 8 of 10, unclear on the dock-then-drop question for seeds 2 and 7, which share a split.

Evidence: sheets (whole scene and close-up at the closest pair) in `experiments/fleet/20261209-51-deliveries-3r2dock-ccbs-jointsplit-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261209-51-deliveries-3r2dock-ccbs-jointsplit-pointmass-cpu/`.

Decision: drop by the declared rule (judge agreement of at least 9 of 10 on both views); the other bars hold and the pose-log numbers stand as measured. A denser whole-scene view would need the shared contact-sheet rule changed.

Needs from others: RTOS to say whether the whole-scene dock-visit question should be asked of a denser sheet on dock-queue scenes.

## 20261209-50-deliveries-3r2dock-lacam3-jointsplit-pointmass-cpu

Tried: The same LaCAM3 planner on the task split card 48's joint search chose (read from its raw records, so this arm is not independent), compared with a bridge floor: each robot's queue run alone through the same grid.

Predicted: 0 collisions, 520 tasks per hour (450 to 580) and an end time 1.1 times the floor (1.0 to 1.25), set from a dev run, not blind.

Observed: 0 collisions, success 1.0 (10 of 10), 513.479 tasks per hour, mean end 42.526 s, closest approach 0.707 m, 8 near misses. The bridge floor (per seed in `bridge_floor.json`) sits just below LaCAM3's mean end, and LaCAM3's end time is within 1.25 times the floor on 10 of 10 seeds. Card 48 is faster on 10 of 10 seeds, and most of that gap is the grid bridge, not the conflicts. The judge agrees on 10 of 10 on the close-up and 9 of 10 on the whole scene (seed 9 unclear on the visit question).


Reading (scout's breakdown, `docs/research/scout/lacam_bridge.md`, replayed on this card's bridge floor on 10 of 10 seeds): the gap to card 48 is the 4-way, fixed-step motion model, with conflicts costing little. This card measures the grid bridge, not the solver, and does not claim the joint search beats LaCAM3 as a solver.
Evidence: sheets (whole scene and close-up at the closest pair) in `experiments/fleet/20261209-50-deliveries-3r2dock-lacam3-jointsplit-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261209-50-deliveries-3r2dock-lacam3-jointsplit-pointmass-cpu/`.

Decision: keep as a reference arm. On this scene a published solver through a coarse grid keeps every pair apart and sits near its own floor, so the joint search's lead comes from the finer motion model and the margin-based CBS, not from better conflict handling.

Needs from others: none.

## 20261208-48-deliveries-3r2dock-cbs-joint-pointmass-cpu

Tried: the joint split search (the given nearest_free split plus 200 seeded random splits of six tasks over three robots, each planned with CBS at margin 0.10 m), three robots on the two-dock scene, as a stand-in for Omega-CBSA (arXiv 2607.22020).

Predicted: 750 tasks per hour, 0 collisions, closest approach 0.80 m.

Observed: 796 tasks per hour, 0 collisions, success 1.0, closest approach 0.706 m, 27 near misses, 27.1 s mean end.

Evidence: sheets in `experiments/fleet/20261208-48-deliveries-3r2dock-cbs-joint-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-48-deliveries-3r2dock-cbs-joint-pointmass-cpu/`.

Decision: keep. The fastest arm on this scene with no contact; the judge agrees on 10 of 10 on the whole scene and on the close-up.

Needs from others: none.

## 20261208-47-deliveries-3r2dock-cbs-given-pointmass-cpu

Tried: the CBS planner (margin 0.10 m) on the nearest_free split, three robots on two docks.

Predicted: 710 tasks per hour, 0 collisions, closest approach 0.80 m.

Observed: 734 tasks per hour, 0 collisions, closest approach 0.708 m, 35 near misses on the nine seeds with a plan. Seed 7 had no conflict-free plan within the node budget, so success over the ten sealed seeds is 0.9. The judge agrees on all nine on both the close-up and the whole scene.

Evidence: sheets in `experiments/fleet/20261208-47-deliveries-3r2dock-cbs-given-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-47-deliveries-3r2dock-cbs-given-pointmass-cpu/`.

Decision: keep. The planner keeps the nearest_free split clear on every seed it solves; the joint search (the next arm) solves all ten.

Needs from others: none.

## 20261208-46-deliveries-3r2dock-scripted-nearestfree-pointmass-cpu

Tried: the scripted dock-aware rule (nearest_free), three robots on two docks, as the reference.

Predicted: collisions in at least 1 trial (range 0 to 10); a dev rollout set the throughput.

Observed: 633 tasks per hour, 12 collisions, success 0.2, closest approach 0.452 m, 17 near misses, 34.5 s mean end.

Evidence: sheets in `experiments/fleet/20261208-46-deliveries-3r2dock-scripted-nearestfree-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-46-deliveries-3r2dock-scripted-nearestfree-pointmass-cpu/`.

Decision: keep as a reference arm. The close-up judge agrees with the scorer on 10 of 10 seeds (the whole-scene view agreed on 5 of 10).

Needs from others: none.

## 20261208-45-deliveries-3r2dock-scripted-nearest-pointmass-cpu

Tried: the scripted rule that gives each free robot the task whose first stop is nearest, three robots on two docks, as the reference.

Predicted: collisions in at least 1 trial (range 0 to 10); a dev rollout set the throughput.

Observed: 741 tasks per hour, 8 collisions, success 0.3, closest approach 0.452 m, 21 near misses, 29.1 s mean end.

Evidence: sheets in `experiments/fleet/20261208-45-deliveries-3r2dock-scripted-nearest-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-45-deliveries-3r2dock-scripted-nearest-pointmass-cpu/`.

Decision: keep as a reference arm. The close-up judge agrees with the scorer on 8 of 10 seeds at the first window and on 10 of 10 on a closer view of the same closest pair (the whole-scene view agreed on 6 of 10).

Needs from others: none.

## 20261208-44-deliveries-3r2dock-scripted-order-pointmass-cpu

Tried: the scripted rule that hands tasks out in list order, three robots on two docks, as the reference.

Predicted: collisions in at least 1 trial (range 0 to 10); a dev rollout set the throughput.

Observed: 599 tasks per hour, 13 collisions, success 0.2, closest approach 0.452 m, 18 near misses, 36.2 s mean end.

Evidence: sheets in `experiments/fleet/20261208-44-deliveries-3r2dock-scripted-order-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-44-deliveries-3r2dock-scripted-order-pointmass-cpu/`.

Decision: keep as a reference arm. The close-up judge agrees with the scorer on 10 of 10 seeds (the whole-scene view agreed on 5 of 10).

Needs from others: none.

## 20261208-43-deliveries-2dock-cbs-joint-pointmass-cpu

Tried: card 42's planner with the task split searched too (every split of the six tasks planned, margin 0.10 m), on the two-dock point-mass scene with two robots; a brute-force stand-in for Omega-CBSA (arXiv 2607.22020).

Predicted: 575 tasks per hour, 0 collisions, closest approach 0.80 m.

Observed: 575 tasks per hour, 0 collisions, success 10 of 10, closest approach 1.79 m, no near misses. Fewer near misses than the dock-aware rule (card 41) and faster than it on 10 of 10 seeds. The judge agrees on 10 of 10 on the whole scene and 9 of 10 on the close-up (unclear on seed 3).

Evidence: sheets in `experiments/fleet/20261208-43-deliveries-2dock-cbs-joint-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-43-deliveries-2dock-cbs-joint-pointmass-cpu/`.

Decision: keep. With two robots the scene still does not separate the planner from the plain list order (which interleaves the two docks), so the next cards add a third robot.

Needs from others: none.

## 20261208-42-deliveries-2dock-cbs-given-pointmass-cpu

Tried: the CBS planner (margin 0.10 m) on the dock-aware rule's task split, two robots on two docks.

Predicted: 546 tasks per hour, 0 collisions, closest approach 0.78 m.

Observed: 0 collisions, success 10 of 10, closest approach 0.754 m, throughput above card 41's, but fewer near misses than the rule on only 2 of 10 seeds (bar 7). The judge agrees on 10 of 10 on the close-up and 7 of 10 on the whole scene (bar 9).

Evidence: sheets in `experiments/fleet/20261208-42-deliveries-2dock-cbs-given-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-42-deliveries-2dock-cbs-given-pointmass-cpu/`.

Decision: drop. The planner on the rule's split does not remove the near misses; the split search does.

Needs from others: none.

## 20261208-41-deliveries-2dock-nearestfree-pointmass-cpu

Tried: the scripted dock-aware rule (nearest_free) on the two-dock point-mass scene, with plain nearest and the list order run beside it as reference rows (same seeds).

Predicted: 546 tasks per hour (set after a dev rollout), 0 collisions.

Observed: 0 collisions, success 10 of 10, 16 near misses, closest approach 0.679 m. The rule is faster than plain nearest on 8 of 10 seeds, which keeps the ordering Isaac showed. The list order beats both rules on this scene because the tasks alternate between the two docks. The whole-scene judge agreed on only 1 of 10 seeds (a robot queuing at a dock reads as hovering). Rejudged on a closer view of the closest pair, it agrees on 9 of 10 seeds (one unclear, counted as a fail).

Evidence: sheets in `experiments/fleet/20261208-41-deliveries-2dock-nearestfree-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-41-deliveries-2dock-nearestfree-pointmass-cpu/`.

Decision: keep as the reference card. The first close-up view left the judge unclear on seven seeds; a closer rule-built view of the same closest pair brought it to 9 of 10.

Needs from others: none.

## 20261208-40-deliveries-2-cbs-joint-margin10-pointmass-cpu

Tried: card 37's joint split search with the planner's clearance margin raised from 0.02 m to 0.10 m, so the closest approach is a gap a judge can see.

Predicted: 575 tasks per hour, 0 collisions, closest approach 0.77 m.

Observed: 582 tasks per hour, 0 collisions, success 10 of 10, closest approach 0.753 m, 11 near misses. Throughput is within 3 percent of card 37's. The judge agrees on 10 of 10 seeds on the whole-scene sheets and on 10 of 10 on a close-up centred on the pair at the closest approach.

Evidence: sheets in `experiments/fleet/20261208-40-deliveries-2-cbs-joint-margin10-pointmass-cpu/evidence/` (seed_NN_sheet.jpg whole scene, seed_NN_top_sheet.jpg close-up), videos under `$RTOS_ARTIFACTS/evidence/20261208-40-deliveries-2-cbs-joint-margin10-pointmass-cpu/`.

Decision: keep; supersedes card 37 (held pending on the close-up judge).

Needs from others: none.

## 20261208-39-deliveries-2-cbs-given-margin10-pointmass-cpu

Tried: card 36's planner (scripted's task split) with the clearance margin raised to 0.10 m.

Predicted: 520 tasks per hour, 0 collisions, closest approach 0.77 m.

Observed: 524 tasks per hour, 0 collisions, success 10 of 10, closest approach 0.753 m, 20 near misses. Within 3 percent of card 36's. The judge agrees on 10 of 10 on both views.

Evidence: sheets in `experiments/fleet/20261208-39-deliveries-2-cbs-given-margin10-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-39-deliveries-2-cbs-given-margin10-pointmass-cpu/`.

Decision: keep; supersedes card 36.

Needs from others: none.

## 20261208-37-deliveries-2-cbs-joint-pointmass-cpu

Tried: the same planner as card 36 with the task split searched too (every split of the six tasks planned, best end time kept), the idea of Omega-CBSA (arXiv 2607.22020) as a brute-force stand-in on the single-dock point-mass scene.

Predicted: 570 tasks per hour (520 to 620), 0 collisions, closest approach 0.68 m.

Observed: 586 tasks per hour, 0 collisions, success 1.0 (10 of 10), closest approach 0.671 m, 36.9 s mean end. That is above scripted nearest-first and above card 36, faster than both on 10 of 10 seeds; near misses 10, fewer than card 36's. The judge agrees on 7 of 10 seeds: it answered unclear on contact for seeds 1, 8 and 9, where the closest approach is well clear of contact.

Evidence: one top-down sheet per seed in `experiments/fleet/20261208-37-deliveries-2-cbs-joint-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-37-deliveries-2-cbs-joint-pointmass-cpu/`.

Decision: drop. The judge did not reach the bar in any round: 7 of 10 on the sparse sheets, 5 of 10 on the first close-up and 8 of 10 on a closer one (unclear counts as a fail). The throughput and collision numbers stand as measured. A later card reruns the planner with a larger margin and passes the judge on every seed. `check.py run` still reports the disagreement, recorded and not relaxed.

Needs from others: none.

## 20261208-36-deliveries-2-cbs-given-pointmass-cpu

Tried: a conflict-based search planner (the CBS family of VAMP-MR / CBS-MP, arXiv 2607.13478, and the LoRR planners) on the sealed delivery scene, taking the tasks the scripted rule gave the robots and planning conflict-free timed paths.

Predicted: 0 collisions, success 1.0, 520 tasks per hour, closest approach 0.67 m.

Observed: 0 collisions, success 1.0 (10 of 10), 526 tasks per hour, closest approach 0.672 m, faster than scripted nearest-first on 10 of 10 seeds (41.1 s mean end), 20 near misses against scripted's 4. Card 31's IPPO policy had 7 of 10 trials with a contact at 440 tasks per hour. The judge agrees on 9 of 10 seeds; seed 0 it read as contact.

Evidence: one top-down sheet per seed in `experiments/fleet/20261208-36-deliveries-2-cbs-given-pointmass-cpu/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-36-deliveries-2-cbs-given-pointmass-cpu/`.

Decision: pending, not keep. The whole-scene judge passed 9 of 10, but the close-up of the closest approach (a window centred on the pair) passed 8 of 10 (unclear on seeds 1 and 8, where the closest approach is 0.672 m, a 2 cm gap), so the card waits for a judge pass; the result is held in `result_pending.json`. The planner knows the dynamics and start jitter and replays open loop; my own window-constraint CBS, not the published code.

Needs from others: none.

## 20261208-28-coohoi-pair-strip-flat-aws

Tried: the CooHOI pair carry laid out along one line (the shape of the delivery_area strip) on flat floor, 20 seeds, as the control for the twin strip run.

Predicted: success 0.8, 2 early terminations, 8 seeds with a humanoid beyond 0.6 m of the centreline.

Observed: success 0.8 (16 of 20), 1 early termination, 6 seeds beyond 0.6 m of the centreline (seeds 0, 5, 10, 11, 12 and 18). The judge agrees on 15 of 20 seeds (bar 18); seeds 1, 10 and 17 are unclear answers from the sheet view, seeds 3 and 4 are real disagreements.

Evidence: one sheet per seed in `experiments/fleet/20261208-28-coohoi-pair-strip-flat-aws/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-28-coohoi-pair-strip-flat-aws/`.

Decision: drop as the keep-rule control (judge agreement below the bar); success matches card 21's layout, so the axial layout changes nothing measurable at 20 seeds. The twin strip run reports off-strip seeds separately.

Needs from others: none.

## 20261208-21-coohoi-pair-flat-home4p2-aws

Tried: the flat-floor CooHOI pair carry with the box start 4.2 m from the target, 20 seeds.

Predicted: see the card.

Observed: success 0.8 (16 of 20), 1 early termination. The judge agrees on 10 of 20 seeds (bar 18): nine unclear answers from the sheet view and one real disagreement (seed 8).

Evidence: sheets in `experiments/fleet/20261208-21-coohoi-pair-flat-home4p2-aws/evidence/`.

Decision: drop as the flat control (view-limited judge, rule not relaxed).

Needs from others: RTOS to copy this card's videos from the laptop's rtos-artifacts.

## 20261208-31-deliveries-2-ippo-progress1-pointmass-chtc

Tried: progress weight 1.0 (up from 0.1) with no entropy bonus, three training seeds on CHTC, seed 42 locked.

Predicted: the seed 42 policy makes at least half the deliveries.

Observed: seed 42 makes all deliveries on 10 of 10 seeds (tasks_done_share 1.0), the first working policy in the trained line. It is slower than scripted nearest-first (mean end 49.1 s, 440 tasks per hour against scripted nearest-first, slower on all 10 seeds) and 7 of 10 trials have a collision entry at 0.649 m separation, 1 mm inside the contact threshold, so success is 0.3. Training seed 43 finishes every task with no collisions (success 1.0) but is slower; seed 44 is still training. The sparse sheets let the judge miss the 1 mm contacts (6 of 10 agreement), so the card was rejudged on close-up views at the closest approach. There the judge read the discs as touching on seven seeds and unclear on three (counted as a fail), which agrees with the scorer on 7 of 10 trials and disagrees on seeds 5, 7 and 9, where the scorer found no contact. The sparse view had called circling or hovering unclear on seeds 3, 4 and 8 (blue overshoots dropB and settles). This is overshoot, not sustained circling. A non-potential progress term can change the optimal policy, so the next card tests strict potential-based shaping.

Evidence: one top-down sheet and one close-up sheet per seed in `experiments/fleet/20261208-31-deliveries-2-ippo-progress1-pointmass-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-31-deliveries-2-ippo-progress1-pointmass-chtc/`.

Decision: drop. The result is not backed by the video at the judge bar, and the policy is slower than scripted nearest-first. `check.py run` still reports the judge disagreement (7 of 10), recorded and not relaxed. Progress weight 1.0 stays the setting for later trained cards.

Needs from others: none.

## 20261208-30-deliveries-2-ippo-entropyp003-pointmass-chtc

Tried: the higher dose of the entropy dose pair, a bonus of 0.003 (between card 27's 0.01 and none), three training seeds in parallel on CHTC, seed 42 locked.

Predicted: a third of the deliveries made (0 to all of them), success 0.1.

Observed: the locked seed 42 policy makes no deliveries (0 of 10): both discs drive to the dock and park side by side, closest approach 0.543 m. The training seeds split: seed 42's action spread blows up toward the cap, one seed holds, one collapses; the seed that holds makes a third of the deliveries. The blind judge agreed on 10 of 10. The prediction failed.

Evidence: one top-down sheet per seed in `experiments/fleet/20261208-30-deliveries-2-ippo-entropyp003-pointmass-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-30-deliveries-2-ippo-entropyp003-pointmass-chtc/`, curves in `result.json`.

Decision: drop. Neither dose passes, so the next card is reward density, then walls.

Needs from others: none.

## 20261208-29-deliveries-2-ippo-entropyp001-pointmass-chtc

Tried: the lower dose, an entropy bonus of 0.001, same setup.

Predicted: half the deliveries made, success 0.2.

Observed: the locked seed 42 policy makes no deliveries (0 of 10): the action spread collapses as with no bonus, and both discs park by about half a minute without visiting a drop-off. The other two seeds make a sixth to a fifth of the deliveries. The blind judge agreed on 10 of 10. The prediction failed: across no bonus and 0.001, 0.003 and 0.01, the bonus is a knife-edge on this sparse reward.

Evidence: one top-down sheet per seed in `experiments/fleet/20261208-29-deliveries-2-ippo-entropyp001-pointmass-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-29-deliveries-2-ippo-entropyp001-pointmass-chtc/`, curves in `result.json`.

Decision: drop. Next: a dense progress reward toward each agent's next stop, with no bonus (`20261208-31-*`).

Needs from others: none.

## 20261208-27-deliveries-2-ippo-entropy-pointmass-chtc

Tried: card 23 with one change, an entropy bonus of 0.01 on the IPPO loss. Same env, reward, budget, training seeds, evaluation and scorer.

Predicted: 250 deliveries per hour (0 to 500), success 0.5, at least half the deliveries made.

Observed: the locked seed 42 policy makes no deliveries on any sealed seed (0 of 10, tasks done share 0.0, 2 collisions): both discs walk off the map within the first half-minute. The bonus overshot: the action spread climbs to skrl's cap within the first quarter of training on every training seed, the mirror image of card 23's collapse. Training seed 43's mean action still learned most of the loop (most deliveries made, never all six inside 180 s). The blind judge agreed on 10 of 10. The prediction failed.

Evidence: one top-down sheet per seed in `experiments/fleet/20261208-27-deliveries-2-ippo-entropy-pointmass-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-27-deliveries-2-ippo-entropy-pointmass-chtc/`, curves and the other seeds in `result.json`.

Decision: drop. The card named walls next; that yields to the measured mechanism (lead ruling): a dose card on the bonus comes first (`20261208-29-*` and `20261208-30-*`), then reward density, then walls.

Needs from others: none.

## 20261208-23-deliveries-2-ippo-pointmass-chtc

Tried: the trained arm of the first scripted vs trained comparison. IPPO with the accepted handover settings (Isaac Lab's two-agent skrl config, unchanged), 2048 envs, 100000 timesteps on a CHTC GPU, training seed 42 locked (43 and 44 trained beside it), evaluated with deterministic actions on the same env and sealed seeds as card 22, scored by the sealed scorer. The env is batched torch with Isaac Lab's DirectMARLEnv interface through skrl's multi-agent wrapper, not a PhysX scene: point masses need no physics engine.

Predicted: 460 deliveries per hour (350 to 530), success 0.9 (0.6 to 1.0), closer passes than scripted.

Observed: 0 of 10, no deliveries at all, 0 collisions, closest approach 1.448 m, idle share 0.7695. The other two training seeds also delivered nothing. In training the mean reward stays at the time cost from early on, every episode runs to the 180 s limit, and the policy's action spread collapses well before any delivery is found: with no entropy bonus and a sparse delivery reward, exploration stopped. On video the H1 walks off the south edge (the env has no walls) and the Go2 parks near the dock. The blind judge agreed on 10 of 10. The prediction failed: scripted nearest-first (card 22, 10 of 10) wins on every seed.

Evidence: one top-down sheet per seed in `experiments/fleet/20261208-23-deliveries-2-ippo-pointmass-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-23-deliveries-2-ippo-pointmass-chtc/`, training curves and checkpoints in the CHTC output (`result.json`).

Decision: drop. Scripted nearest-first stays. The handover settings do not carry over to a sparse delivery reward; the next trained card changes one thing, an entropy bonus.

Needs from others: none.

## 20261208-26-deliveries-2dock-3-nearestfree-chtc

Tried: three robots on the sealed two-dock scenario with the dock-aware rule, head to head with card 25's two robots on the same seeds.

Predicted: 396 deliveries per hour (330 to 460): with two docks a third robot helps, so the dock set the one-dock ceiling.

Observed (pose log): 10 of 10 at 420.5 per hour, below two robots on the same rule (card 25), closest approach 1.073 m, no contact. With six tasks the third robot, an H1, takes deliveries the faster Go2 would have done and the last one finishes later. The hypothesis is falsified for this job size: a third robot adds nothing at two docks either. The blind judge read the Go2 as lying on the ground in every seed, so agreement is 0 of 10.

Evidence: angled and overhead sheets per seed in `experiments/fleet/20261208-26-deliveries-2dock-3-nearestfree-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-26-deliveries-2dock-3-nearestfree-chtc/`.

Decision: drop on judge, pose-log numbers kept (lead ruling on the earlier arc-turn card's precedent). Rerun as a new card after the Go2 posture check.

Needs from others: none.

## 20261208-25-deliveries-2dock-2-nearestfree-chtc

Tried: occupancy-aware nearest-first (skip open tasks whose dock another robot holds) against plain nearest-first (card 24), two robots, sealed two-dock scenario, same seeds.

Predicted: 341 deliveries per hour (290 to 390), from the kinematic dev run times the one-dock Isaac-to-kinematic ratio.

Observed (pose log): 10 of 10 at 443.0 per hour, against plain nearest on the same seeds (card 24) and 345.4 at one dock: the dock-aware rule is the gain that a second dock unlocks. Closest approach 1.058 m, no contact, no stall. Above the prediction: the kinematic run hands out the same tasks in the same order but stalls where the last two deliveries cross, which the legged run clears in about 3 s. The blind judge read the Go2 as sprawled on the ground in every seed, so agreement is 0 of 10. The Go2 base rides low in every fleet Isaac card, both Isaac versions (heights in `result.json`); whether that is the stock policy's gait or a scene bug is being checked against Isaac Lab's own Go2 flat-velocity play.

Evidence: angled and overhead sheets per seed in `experiments/fleet/20261208-25-deliveries-2dock-2-nearestfree-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-25-deliveries-2dock-2-nearestfree-chtc/`.

Decision: drop on judge, pose-log numbers kept (lead ruling on the earlier arc-turn card's precedent). The dock-aware rule is in `run_fleet.py` as `nearest_free`; it is identical to plain nearest at one dock, so the one-dock cards stand. Rerun as a new card after the posture check.

Needs from others: none.

## 20261208-24-deliveries-2dock-2-nearest-chtc

Tried: plain nearest-first with two robots on the sealed two-dock scenario (second dock as far west of the drop-offs as the first is east), card 18's controller and runner unchanged.

Predicted: 256 deliveries per hour (200 to 320), slower than one dock.

Observed: 10 of 10 at 259.0 per hour (mean end 83.41 s), below one dock: a robot is handed the task whose dock the other robot holds and waits or backs off while the free dock sits idle. Closest approach 1.073 m, no contact. The blind judge agreed on 10 of 10. The prediction held.

Evidence: angled and overhead sheets per seed in `experiments/fleet/20261208-24-deliveries-2dock-2-nearest-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-24-deliveries-2dock-2-nearest-chtc/`, judge answers in `judge.json`.

Decision: keep as the plain-nearest arm.

Needs from others: none.

## 20261208-15-deliveries-3-nearest-arc-chtc

Tried: F3 with three robots (H1, Go2, H1), nearest-first, arc turns, two-camera runner, seeds 0 to 9 on CHTC.

Predicted: 345 deliveries per hour (250 to 440), success 0.9 (0.6 to 1.0), idle share 0.5. Scout's dock-contention model, written before the run, is scored in `result.json`.

Observed: 10 of 10 at 346.4 per hour, closest approach 1.041 m, 0 collisions, 0 near misses, idle share 0.5562, mean end 62.362 s. The blind judge agreed on 10 of 10 with the overhead view. Two robots did 345.4 per hour on the same seeds (`20261208-18-deliveries-2-arcturn-overhead-chtc`), so the third robot adds nothing here: the one dock is the bottleneck and the extra H1 waits. Throughput falls inside the scout's range; the closest approach is lower than the scout predicted. The prediction held.

Evidence: angled and overhead contact sheets per seed in `experiments/fleet/20261208-15-deliveries-3-nearest-arc-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-15-deliveries-3-nearest-arc-chtc/`, judge answers in `judge.json`. This card's runner predates the per-frame sim times, so the sheets' success frame is the finish time's share of the video's frames, rebuilt on the Mac mini by `harness/contact_sheet.py`.

Decision: keep. For this job a third robot is not worth buying.

Needs from others: none.

## 20261208-16-deliveries-3-auction-arc-chtc

Tried: the same three robots with the sequential auction, head to head with card 15 on the same seeds.

Predicted: 300 deliveries per hour (200 to 400), success 0.9 (0.6 to 1.0); the auction trails nearest-first.

Observed: 8 of 10 at 289.9 per hour, below nearest-first on the same seeds (card 15), 3 collisions, 31 near misses, closest approach 0.548 m, mean end 77.166 s. The auction trails again, as with two robots. The scout's model overestimated both the auction's throughput and its spacing (values in `result.json`). The pose-log collisions are the two H1s passing 0.548 m apart in seed 1 and closer than their two 0.3 m body radii in seed 2; both happen between the sheet's frames, so the blind judge saw no contact there. In seed 8 the judge called contact where the pose log keeps every pair well clear (closest per seed in `trials.jsonl`). Judge agreement is 7 of 10, so `check.py run` fails on it, as for card 12. The decision rests on the pose log.

Evidence: angled and overhead sheets per seed in `experiments/fleet/20261208-16-deliveries-3-auction-arc-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-16-deliveries-3-auction-arc-chtc/`, judge answers in `judge.json`.

Decision: drop. Nearest-first stays the fleet's allocation.

Needs from others: none.

## 20261208-22-deliveries-2-scripted-pointmass

Tried: the scripted arm for the first scripted vs trained comparison. The grid_deliveries job (H1 and Go2, six deliveries, sealed seeds and start jitter) as two point masses in `sim/fleet/marl/delivery_env.py`, with run_fleet's task rules (one robot at the dock, 3 s load, 1 s drop) and scripted nearest-first: straight to the next stop at top speed, wait for a dock the other robot holds, the Go2 steps right of an H1 ahead. Exported in run_fleet's raw and trajectory format and scored by the sealed scorer, on the Mac mini.

Predicted: 515 deliveries per hour (500 to 530), 10 of 10, closest approach 0.8 m (0.7 to 0.95), no contact. The prediction used a dev run on seeds 0 to 2 while building the env (513.2 per hour, 3 of 3).

Observed: 10 of 10 at 513.1 deliveries per hour (mean end 42.1 s), closest approach 0.799 m, 0 collisions, 4 near misses. The blind judge agreed on 10 of 10. The prediction held. The legged run of the same job in Isaac Sim did 345.4 per hour: turning, gait and the arc-turn rule are what this abstraction leaves out.

Evidence: one top-down contact sheet per seed in `experiments/fleet/20261208-22-deliveries-2-scripted-pointmass/evidence/`, videos and trajectories under `$RTOS_ARTIFACTS/evidence/20261208-22-deliveries-2-scripted-pointmass/`, judge answers in `judge.json`.

Decision: keep as the scripted arm. The trained arm (`20261208-23-deliveries-2-ippo-pointmass-chtc`, IPPO with the accepted handover settings) is training on CHTC; it is scored on the same seeds and env.

Needs from others: none.

## 20261208-20-ippo-handover-repro-ruled

Tried: card 19 rerun with R&D's updated job (the object-to-goal distance logged on every play step), and the contact sheet built by `harness/contact_sheet.py` anchored on the first frame under 0.1 m. Training, seed 42 and iterations as card 19.

Predicted: 0.1 m reached at timestep 2000 (1800 to 2400), final distance 0.0203 m (0.015 to 0.03), and a blind judge yes on the rule-built sheet.

Observed: 0.1 m at timestep 2000, final 0.0203 m. Card 19 and R&D's two runs gave the same numbers to the last digit. The object first comes within 0.1 m of the goal at video frame 19. On the sheet anchored there, the blind judge answered yes: the right hand passes the ball and the left hand holds it to the end. The prediction held.

Evidence: `experiments/fleet/20261208-20-ippo-handover-repro-ruled/evidence/play_seed42_sheet.jpg`, the rollout video and per-step distance log under `$RTOS_ARTIFACTS/evidence/20261208-20-ippo-handover-repro-ruled/`, judge answer in `judge.json`.

Decision: keep. IPPO in Isaac Lab is accepted as fleet's trained-coordination scaffold. Next is a scripted vs IPPO-trained comparison on the delivery job.

Needs from others: none.

## 20261208-19-ippo-handover-repro

Tried: fleet's acceptance of R&D's IPPO hand-off. R&D's job, copied into `sim/fleet/ippo/`, trains IPPO on Isaac Lab's two-hand Shadow Hand handover, seed 42, on CHTC.

Predicted: 0.1 m reached at timestep 2000 (1800 to 2400), final distance 0.0203 m (0.015 to 0.03).

Observed: 0.1 m at timestep 2000, final 0.0203 m, matching R&D to the last digit. The blind video judge said no. My sheet anchored its four end frames on the rollout's last frame, but the pass is over in under a second and the rollout runs on after the catch, so the judge saw only the ball sitting in the receiving hand.

Evidence: `experiments/fleet/20261208-19-ippo-handover-repro/evidence/play_seed42_sheet.jpg` and the rollout video under `$RTOS_ARTIFACTS/evidence/20261208-19-ippo-handover-repro/`.

Decision: drop on the judge, numbers kept. Rerun as the next card with the sheet anchored on the success frame. Fleet now builds every sheet with `harness/contact_sheet.py`.

Needs from others: none.

## 20261208-14-deliveries-2-auction-arc-chtc

Tried: the allocation head-to-head for two robots. Same job, team (H1 + Go2), seeds, arc turns and CHTC image as card 12, but tasks are assigned by a sequential single-item auction at t=0 (each round, the task and robot with the earliest straight-line finish time) instead of nearest-first. Two cameras, as in the overhead rerun of card 12.

Predicted: throughput 300 tasks per hour (220 to 380), success rate 0.9; keep the auction only if it beats card 12 by 5% or more.

Observed: 10 of 10 succeeded, but throughput was 285.5 tasks per hour (142.7 per robot) against nearest-first's 345.4 on the same seeds. Mean finish was 75.7 s, later than nearest-first. The auction gives the faster Go2 more trips but ignores the queue at the single dock, so the robots wait there longer. They also pass closer: 5 near misses, closest approach 0.822 m, no collision; nearest-first had neither. The blind video judge agreed on 10 of 10, judging contact from the overhead view. The throughput prediction held; the auction lost the head-to-head.

Evidence: an angled and an overhead contact sheet per seed in `experiments/fleet/20261208-14-deliveries-2-auction-arc-chtc/evidence/`, both videos per seed under `$RTOS_ARTIFACTS/evidence/20261208-14-deliveries-2-auction-arc-chtc/`, judge answers in `judge.json`.

Decision: drop the auction. Nearest-first stays the fleet's allocation rule. The scout's no-GPU model also caps any plan's gain over nearest-first near 12% for two robots.

Needs from others: none.

## 20261208-18-deliveries-2-arcturn-overhead-chtc

Tried: card 12 rerun exactly (H1 + Go2, nearest-first, arc turns, seeds 0 to 9, CHTC Isaac Sim 6.0.1), plus a second rendered camera straight overhead whose contact sheet the judge also sees. This is the lead's fix for card 12, where the judge could not rule out contact through the angled view.

Predicted: success rate 1.0 (0.8 to 1.0), throughput 345 tasks per hour, judge agreement 10 of 10 (at least 9).

Observed: 10 of 10 succeeded, throughput 345.4 tasks per hour (172.7 per robot), closest approach 1.041 m, 0 collisions, 0 falls, mean finish 62.5 s. Every number matches card 12, so the run is deterministic on these seeds. The blind video judge agreed on 10 of 10, judging contact from the overhead view. The prediction held. Arc turns are now the fleet's turn rule with video evidence.

Evidence: an angled and an overhead contact sheet per seed in `experiments/fleet/20261208-18-deliveries-2-arcturn-overhead-chtc/evidence/`, both videos per seed under `$RTOS_ARTIFACTS/evidence/20261208-18-deliveries-2-arcturn-overhead-chtc/`, judge answers in `judge.json`.

Decision: keep.

Needs from others: none.

## 20261208-17-coohoi-pair-flat-aws

Tried: F4's flat-floor baseline. CooHOI's published two-humanoid box carry (the `TwoAgent.pth` checkpoint, no retraining) through the coohoi_lab port, now on Isaac Sim 6.1 with Isaac Lab v3.0.0 on the AWS L40S (the Isaac Lab in the CHTC image is a beta without the launcher the port needs). 20 seeds, one episode each, with a video and contact sheet per seed, scored by the sealed `sim/fleet/score_coohoi.py` with CooHOI's own rule (box within 0.2 m of the target).

Predicted: success rate 0.85 (0.65 to 1.0), mean box-to-target distance 0.1 m. Baseline: the Brev port's 0.88 over 32 episodes on Isaac Sim 6.2.

Observed: 17 of 20 succeeded (success rate 0.85), mean box-to-target 0.0959 m, mean lift 1.035 m, 1 early termination. The prediction held, and the port lost nothing moving to Isaac Sim 6.1. All three failures are near misses: the box ended just past the threshold, tilted with one end still held. The blind video judge agreed on 18 of 20 and caught all three of those. It disagreed on seed 7 (inside the threshold, but one humanoid lifts its end again after setting it down) and seed 12 (box on target, but a humanoid fell). CooHOI's rule ignores falls, so its success rate counts seed 12; fleet should report falls beside it.

Evidence: one contact sheet per seed in `experiments/fleet/20261208-17-coohoi-pair-flat-aws/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-17-coohoi-pair-flat-aws/` (seeds 7 and 12 are the disagreements), judge answers in `judge.json`. The frame capture used here dropped frames to black on this box. The packer held the previous frame, so some sheets repeat a frame; counts per seed are in `result.json`. Later cards take frames from a replicator annotator, and the packer refuses a seed above 1% black.

Decision: keep. Next is the same carry in the delivery_area twin, with a floor marker at the target that only the camera sees.

Needs from others: recon, `twins/delivery_area/v0` and its longest straight free strip.

## 20261208-12-deliveries-2-arcturn-chtc

Tried: the fix for card 08's Go2 lock, head to head with card 13 on the same seeds. Same job and team (H1 + Go2, nearest-first, CHTC Isaac Sim 6.0.1), but quadrupeds turn in an arc, keeping at least 0.3 m/s forward while turning, instead of pivoting in place.

Predicted: success rate 0.9 (0.6 to 1.0), throughput 330 tasks per hour.

Observed: 10 of 10 succeeded, throughput 345.4 tasks per hour (172.7 per robot), mean finish 62.5 s, closest approach 1.041 m, 0 collisions, 0 falls, idle share 0.33. The stall detector never fired. The prediction held. Arc turns are the fleet's turn rule from now on. The blind video judge agreed on 7 of 10: for seeds 1, 3 and 5 it could not rule out contact, because from this fixed camera the Go2 passes behind the H1's legs in one sampled frame. The pose log puts the two robots more than a metre apart there, and the scorer counts no collision or near miss. `check.py run` fails on judge agreement, so by the lead's rule this card is dropped and rerun with a second, overhead camera. The arc-turn finding stands as the pose-log result.

Evidence: one contact sheet per seed in `experiments/fleet/20261208-12-deliveries-2-arcturn-chtc/evidence/`, videos under `$RTOS_ARTIFACTS/evidence/20261208-12-deliveries-2-arcturn-chtc/`, judge answers in `judge.json`.

Decision: drop (judge agreement under the bar from occlusion; the pose log shows no contact). Rerun with the overhead camera as a new card.

Needs from others: none. The lead ruled on the occlusion: a second rendered camera straight overhead, in the runner, not in the sealed scenarios.

## 20261208-13-deliveries-2-slowturn-chtc

Tried: the alternative fix, head to head with card 12. Same setup as card 08, but every robot turns in place at most 0.5 rad/s.

Predicted: success rate 0.5 (0.0 to 1.0).

Observed: 0 of 10 succeeded. Every seed made 3 of 6 deliveries and timed out at 180 s (throughput 60.0 tasks per hour), the same Go2 lock as card 08. The stall detector flagged the Go2 in every seed, and the blind judge agreed on 10 of 10. The prediction failed. Slower pivots do not save the 6.0.1 Go2 policy, and arc turns do. Lesson P50 is closed: never ask the Isaac Sim 6.0.1 Go2 flat policy for a large turn in place.

Evidence: one contact sheet per seed in `experiments/fleet/20261208-13-deliveries-2-slowturn-chtc/evidence/` (the Go2 parked on the far blue disc from the fourth frame on), videos under `$RTOS_ARTIFACTS/evidence/20261208-13-deliveries-2-slowturn-chtc/`.

Decision: drop.

Needs from others: none.

## 20261208-07-deliveries-1-nearest-chtc

Tried: F3's team-size baseline. One H1 alone does the six deliveries (3 s load at the dock, 1 s drop at one of three drop-offs) on the grid in Isaac Sim 6.0.1 on CHTC, 10 seeds, one seed per job.

Predicted: throughput 220 tasks per hour (170 to 280), success rate 1.0.

Observed: 10 of 10 succeeded, throughput 216.5 tasks per hour per robot, mean finish 99.8 s, idle share 0.19, no falls. The blind video judge agreed on 10 of 10. The prediction held. This is the per-robot ceiling the 2- and 3-robot teams get compared against.

Evidence: one contact sheet per seed in `experiments/fleet/20261208-07-deliveries-1-nearest-chtc/evidence/`, videos and trajectories under `$RTOS_ARTIFACTS/evidence/20261208-07-deliveries-1-nearest-chtc/`, judge answers in `judge.json`. Four seeds first landed on nodes that cannot render and were rerun on good nodes (`result.json`).

Decision: keep.

Needs from others: none.

## 20261208-08-deliveries-2-nearest-chtc

Tried: F3, the delivery job (six deliveries through one dock) with an H1 and a Go2, nearest-first, on CHTC in Isaac Sim 6.0.1, one seed per job.

Predicted: success rate 0.95, throughput 340 tasks per hour.

Observed: 0 of 7 seeds succeeded. Every seed made 3 of 6 deliveries (tasks done share 0.5) and timed out at 180 s, throughput 60.0 tasks per hour. Seeds 5, 7 and 9 landed on nodes that cannot start Vulkan (nodes on the newer CUDA driver, and one node that reports the older one) and wrote no trial. The prediction failed, and not because of team size: a harness defect. In every seed the Go2 delivers once, then pivots in place toward the dock after its dwell at drop-off B and locks in a splayed stance for the rest of the trial while it holds the dock, so the H1 waits forever. A dev run with PhysX sleep switched off froze the same way, so it is the stock Go2 policy failing on a large turn in place, not sleep.

Evidence: one contact sheet per seed in `experiments/fleet/20261208-08-deliveries-2-nearest-chtc/evidence/` (the Go2 parked on the far blue disc from the third frame on), and the seed 0 video under `$RTOS_ARTIFACTS/evidence/20261208-08-deliveries-2-nearest-chtc/`.

Decision: drop. The runner now flags a robot commanded to move whose pose does not change, refuses a trial without camera frames, and CHTC jobs stay on the older driver. Replacements: arc turns (`20261208-12-deliveries-2-arcturn-chtc`) against slower turns (`20261208-13-deliveries-2-slowturn-chtc`), head to head on the same seeds.

Needs from others: none.

## 20261208-02-deliveries-1-nearest

Superseded before any seed ran, as were `20261208-03-deliveries-2-nearest`, `20261208-04-deliveries-2-auction`, `20261208-05-deliveries-3-nearest` and `20261208-06-deliveries-3-auction`: the lead moved F3 from the paid AWS box to free CHTC, and these cards named the AWS backend. Each has a `result.json` with verdict inconclusive, decision drop and `superseded_by`. Replacements: the `-chtc` cards of the same names.

## 20261208-01-grid-handoff

Tried: F1's harness check and the no-scan control for F2. The 2026-10-31 hand-off (two H1s and a Go2 take the yellow spot in turn for 2 s, then walk to their own exits) as 20 seeds on NVIDIA's flat grid in Isaac Sim 6.1 on the AWS L40S, starts jittered 0.15 m and 10 degrees, scored by the sealed `sim/fleet/score_fleet.py` from poses only.

Predicted: success rate 0.95 (0.85 to 1.0), mean finish 19.0 s, closest approach 0.95 m.

Observed: 20 of 20 succeeded (success rate 1.0). Mean finish 18.7 s, closest approach 1.015 m (mean per-seed closest 1.06 m), 0 collisions, 0 near misses, 0 falls, throughput 576.7 tasks per hour, idle share 0.21. The blind video judge, seeing only the sheets, agreed on 20 of 20. The prediction held. The October single run in the scan ended at 22.2 s with a closest approach of 1.09 m; this is on a flat floor, so it is the control the scan will be compared against, not a better result.

Evidence: one contact sheet per seed in `experiments/fleet/20261208-01-grid-handoff/evidence/`, videos and trajectories under `$RTOS_ARTIFACTS/evidence/20261208-01-grid-handoff/`, judge answers in `judge.json`. Every seed ran with the shared user site switched off and records the same pip freeze hash. A first pass of 13 seeds, run while another division's Isaac Lab packages sat in the shared user site, was stopped, kept on the AWS box and not used (`result.json`, rerun).

Decision: keep. The harness works end to end: seeded trials, videos, contact sheets, judge, pose-only scoring.

Needs from others: recon, `twins/delivery_area/v0` for F2 (same layout in the scan).

## 