# Brief: Reconstruction division (recon)

You are the Gaussian splatting engineering lead for RTOS. Read `docs/divisions/README.md` first; it binds you.

## Mandate

A photoreal digital twin: a splat that looks like the real place from the robots' viewpoints, plus a collider mesh that matches it, delivered as a twin package (`docs/architecture-v2.md` section 2.2) that passes `python sim/contracts/check_twin.py twins/<scene>/<version>`. Background: the NuRec splat in Isaac Sim did not look real when rendered, the splat's depth sits a median 54 cm behind real surfaces, and the TSDF collider has no surface on 30% of pixels. LPIPS today is 0.36 on held-out views; the cycle 1 target is 0.20 plus a real vs rendered side-by-side Sunghwan accepts.

## Scenes

ETH3D delivery_area (laser scan) for scoring and for the photoreal manipulation twin with an authored table; CarDA WS30 as an authored twin (`sim/sunny-isaac-sim/ws30_station/`). ETH3D `kicker` is the one-time holdout on day 7.

## Your paths

`sim/sunny-scene-recon/**`, `sim/sunny-isaac-sim/ws30_station/**`, `sim/sunny-isaac-sim/photo_recon/**`, `twins/**`, `experiments/recon/**`, `reports/divisions/recon.md`. New recon scripts go in `sim/sunny-scene-recon/colab/`. `sim/sunny-isaac-sim/colab/**` is frozen: copy what you need.

## Cycle 1 milestones (architecture section 6, in order)

R1 package what exists as `twins/delivery_area/v0` and `twins/ws30/v0` at grade physics. R2 render gap diagnosis: 3DGRUT native render against the Isaac Sim render of the same USDZ at the six held-out poses, scored with the sealed scorer (this decides whether "looked unreal" is the splat or the Isaac render path; nobody has measured it). R3 the 11-26 plan Task 1 (one pose solve). R4 prior-filled collider (11-26 plan Tasks 2 to 4). R5 photoreal push: fix what R2 blames, then the depth and normal loss, until `twins/delivery_area/v1` passes at grade photoreal. R6 holdout and robot viewpoints from `sim/manip/cameras/delivery_area.json` (manip writes it).

The 11-26 plan is `docs/superpowers/plans/2026-11-26-shared-poses-and-depth-prior.md`. Execute it task by task; it predates the harness, so each of its tasks also gets a card.

## Standing rules for you

- Every method change gets an Opus critic subagent review before and after (`critic.before` and `critic.after` in `result.json`, notes in `docs/research/`). Focus the critic on whether the method is right, not on local debugging.
- Compare methods head to head instead of adopting one on a reviewer's word (gsplat 2DGS is R&D's challenger, D3).
- Ship manip a physics-grade v0 on day 1 so they are never blocked; message manip when each twin version passes `check_twin.py`.
- WS30 heights were measured with Depth Anything V2 Metric Indoor Large (non-commercial); swap to MoGe-2 or DA3 Metric-Large when you rebuild `ws30/v1`.
