# Design: does twin accuracy change the policy ranking? (H2RBench-style, sim to sim)

Status: design note, not a locked card. Stage 1 needs manip's M4 plus the floor layout flags; stage 2 needs manip's Diffusion Policy arm (SplatSim-style, locked after manip card 19). The card locks, both stages together, once the DP arm exists.

## Source

H2RBench (Xiao ... Held, arXiv 2609.24778, CoRL 2026) extends PolaRiS. It reports sim against real over method-task pairs, with reconstruction accuracy held fixed: Pearson r 0.894, Spearman 0.851, MMRV 0.06. We can do what it does not: vary the reconstruction and watch the ranking. With no real Franka in cycle 1 (`docs/architecture-v2.md`, PolaRiS protocol), the reference is our cleanest twin, so every number here is **sim to sim** and is labelled that way.

## Twins: one axis at a time

A twin is a (collider, splat) pair. The axes are measured separately, so the card varies one with the other fixed, instead of a full grid.

| Twin | Collider | Collider F1 2 cm and 5 cm | Floor holes | Splat | LPIPS (Alex) |
|---|---|---|---|---|---|
| **R (reference)** | card 11 vertex raster | 74.89, 84.18 | 0.0322 | cap-3M (card 07) | 0.2013 |
| C1 | v0 TSDF plus Poisson (card 02) | 71.38, 82.20 | 0.1107 | cap-3M | 0.2013 |
| C2 | v0.3 strip fill (card 10) | 74.82, 84.20 | 0.0418 | cap-3M | 0.2013 |
| C3 | 2DGS mesh (rnd card 16) | 38.97, 58.12 | 0.509 | cap-3M | 0.2013 |
| S1 | card 11 | as R | 0.0322 | v0, 1M cap (card 02) | 0.245 |
| S2 | card 11 | as R | 0.0322 | cap-3M plus MoGe prior (card 13) | 0.2458 |
| S3 | card 11 | as R | 0.0322 | 2DGS (rnd card 16) | 0.2861 |

If card 23 (PPISP) passes, its splat replaces cap-3M in R. F1 is the ETH3D evaluator on 1 cm samples of each collider, as card 02 did (rnd's own sampling gave C3 39.65 and 58.33). Floor holes are the sealed floor_metrics over the laser free floor in one frame (card 21's), so C1 reads 0.1107 there against card 02's packed 0.1109. Evidence: `docs/research/predictivity_evidence/`.

R, C1 and C2 have nearly the same F1 (the floor fills change little of the surface); they differ in floor holes. C3 is the low-F1 collider and also misses half the floor. So the C axis reads as holes for C1 and C2, and as F1 plus holes for C3.

## Two stages, one card

Both stages are locked on one card with one decision rule, so stage 2 is not added after stage 1's result.
- **Stage 1, collider axis:** twins R, R again (second seed), C1, C2 and C3, with the state policies only (stock scripted T1 and the yaw grasp). This stage needs no VLA GPU, and the floor variants are where the collider matters.
- **Stage 2, splat axis:** twins R, R again, S1, S2 and S3, with the vision policies. The main one is a Diffusion Policy trained on scripted demos rendered in R (the SplatSim arm, arXiv 2409.10161, manip's card after 19), so S1 to S3 test a policy trained on the cleanest splat and run on a worse one. SmolVLA joins only if it scores above 0 zero-shot in R (rnd card 05 setup, 2.03 GB peak; the P56 driver check applies). pi0.5 zero-shot scored 0 of 20 on the bare-table Isaac T1 (manip card 13) and is run as a floor reference only, outside the rank statistics. Octo is skipped.
- **Two DP methods:** one DP policy over four tasks gives only four pairs. The card uses two DP checkpoints trained on full and half the demos, giving 8 vision pairs, the same as stage 1. Not two training seeds: two seeds of one recipe give near-identical policies, so their order would be noise. A real quality gap gives the rank statistics something to keep or flip.

## Policies and pairs

Two or three policies give too few points for a correlation. As H2RBench does, the unit is a **policy-task pair**. Four T1 variants give 8 pairs per stage (2 policies times 4 tasks). Seeds, sampler draw order, cube size, mass, friction and predicates are as sealed.
1. **Table, near:** the sealed T1 sampler.
2. **Table, far:** cube 0.65 to 0.70 m ahead of the base (past about 0.70 m a top-down grasp runs out of reach, minilab card 09).
3. **Floor, measured:** manip's floor layout. The table is removed, and the robot base, cube and target all sit on the twin floor, with the same geometry relative to the base as T1. Placed by `load_twin.place` on free_floor (1.0 by 0.8 m work area plus 0.3 m clearance). The predicates' table height becomes floor_z.
4. **Floor, holes:** the same layout at a fixed base pose (`--place x,y,yaw`) that puts the cube and target boxes over v0's hole region, which card 11's collider fills (recon supplies the region). A cube that drops into a hole fails the resting-height predicate; that is the collider signal. Recon's suggestion (`predictivity_evidence/variant4_place.json`): base at x 4.8, y -1.75, yaw 210 degrees in the v0.3 twin frame. There both boxes lie entirely over a 1.36 m2 interior hole that v0 leaves and card 11 fills, and the work area plus clearance lies entirely inside the laser free floor. Per-collider rays under the boxes (`predictivity_evidence/v4_check.txt`): R and C2 have floor at z = 0 over 0.99 or more of both boxes. v0's "hole" is a surface sunk 11.5 cm below the floor (median), not an opening, so the cube drops into a dip and fails the resting-height predicate rather than falling through.

The scripted policies sit near 100% on the table variants, so most of the stage 1 ranking signal comes from variants 3 and 4.

Each pair runs 20 trials per twin, as M4. The score is success rate, plus PolaRiS-style normalized progress, so low success rates do not collapse into ties.

## Metrics

Per twin, against R over its stage's 8 pairs: Pearson r, Spearman rho, and MMRV (SIMPLER's definition: for each pair, the largest reference-score gap among pairs whose order the twin flips, averaged over pairs). These are plotted against collider F1 along the C axis and splat LPIPS along the S axis.

**Noise ceiling, required:** R is run twice with different seeds. Its R-against-R values are the best any twin can reach. A twin counts as changing the ranking only if it falls below that ceiling by more than the seed spread.

## Decision rule (both stages)

For each twin, compute Spearman rho against R over its stage's 8 pairs. The ceiling is R's second seed against R. A twin **changes the ranking** if its rho is below the ceiling by more than 0.2, or its MMRV is above the ceiling's MMRV by more than 0.05.
- **Collider bar supported** if C1 or C3 (the colliders that fail the 0.05 holes bar or have F1 at 5 cm below 0.75) changes the ranking and C2 does not.
- **Splat bar supported** if S3 changes the ranking and S1 and S2 do not. All three are above 0.20 LPIPS, so this tests whether LPIPS orders the damage, not whether the 0.20 bar is the line.
- **Neither:** the twin bars are not shown to matter for the ranking at these accuracies, and the report says so.
- Pearson r is reported but not part of the rule: with 8 pairs, one outlier dominates it.

## What we expect, stated before running

- **State-based policies cannot see the splat.** Scripted T1 and the yaw grasp read the cube pose, not the camera, so stage 2 uses the vision policies only.
- **The collider cannot reach a table task.** Variants 1 and 2 never touch the floor collider, so C-axis effects can only show in variants 3 and 4. Prediction: C1 flips the order on variant 4 and nowhere else; C3's low F1 lowers variants 3 and 4 everywhere.
- **Expected outcome:** stage 1: C1 and C3 change the ranking through the floor tasks, C2 does not. Stage 2: S3 (LPIPS 0.286) changes it; S1 and S2 (about 0.245) stay within the ceiling.

## Cost and timing

Each stage is 5 twin runs times 8 pairs times 20 trials, 800 trials, 1,600 in all, plus pi0.5's reference rows in stage 2. Stage 1 runs on the CHTC Isaac image with no VLA, about 2 hours of results after CHTC is back. Stage 2 adds the DP training in R (manip's card) and one GPU per eval job.

**From manip (agreed):**
- separate paths: `isaac_t1.py --twin twins/delivery_area/<base> --appearance X.usdz --collider Y.ply` (063f7f21). Overrides are in the base twin's recon frame; frame, free floor and placement come from the base twin.json; each file's sha256 goes to metrics.json under twin_files.
- `--layout floor` and `--place x,y,yaw_deg` (5411bb5d). The floor layout lowers the base, cube, target and exterior camera by the 0.75 m table height, keeping their offsets from the base, and sets the predicates' table_top_z to the twin floor_z (0). metrics.json records layout, place and twin_files. Manip checked that with base (4.8, -1.75, 210) all eight corners of the cube and target boxes fall inside the hole hull, with the cube box centre at (4.367, -2.000). Nothing is verified in Isaac yet: a CHTC dev run on stock ground (2 seeds), then variant 4 with v0's collider (2 seeds), comes before any predictivity trial.
- commands per twin (A the appearance, C the collider), RUN as isaac_t1.py's run name:
  - variants 1 and 2: `isaac_t1.py RUN --twin twins/delivery_area/v0.3 --appearance A --collider C`, default table layout (variant 2 with the far sampler);
  - variant 3: `isaac_t1.py RUN --twin twins/delivery_area/v0.3 --layout floor --appearance A --collider C`;
  - variant 4: variant 3 plus `--place 4.8,-1.75,210`.
- the DP arm with two checkpoints, full and half demos.

**From recon:**
- the seven (collider, splat) pairs in the base twin's recon frame (base: v0.3). --appearance must be a NuRec USDZ: Isaac Sim 6 renders Gaussians only through a NuRec volume, and load_twin references any other file as authored USD. The cap-3M and prior splats are exported with 3DGRUT's `export_usd --format nurec --no-transform` on the saved checkpoints (short GPU step under the lock). Always pass --collider: 3DGRUT's export packs no collision mesh;
- S3 (2DGS) needs a representation change, not just a format change: NuRec holds 3D Gaussians, so the surfels become 3D Gaussians with a thin third axis before export. The card states that S3 renders as flattened 3D Gaussians. Before the lock, its render is checked against gsplat's own on a few training views (PSNR), and its LPIPS in the table is re-measured from the converted splat;
- variant 4's hole region as a polygon, with a suggested base pose (done, sent to manip).
