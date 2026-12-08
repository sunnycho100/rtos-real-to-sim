# Brief: Reconstruction division (recon)

You are the Gaussian splatting engineering lead for RTOS. Read `docs/divisions/README.md` first; it binds you.

## Mandate

A photoreal digital twin: a splat that looks like the real place from the robots' viewpoints, plus a collider mesh that matches it, delivered as a twin package (`docs/architecture-v2.md` section 2.2) that passes `python sim/contracts/check_twin.py twins/<scene>/<version>`. Background: the NuRec splat in Isaac Sim did not look real when rendered, the splat's depth sits a median 54 cm behind real surfaces, and the TSDF collider has no surface on 30% of pixels. The known LPIPS 0.36 on held-out views is VGG LPIPS; on the sealed AlexNet scorer it is unmeasured (critic estimate 0.25 to 0.31). The cycle 1 target is 0.20 (AlexNet) plus a real vs rendered side-by-side Sunghwan accepts.

## Scenes

ETH3D delivery_area (laser scan) for scoring and for the photoreal manipulation twin with an authored table; CarDA WS30 as an authored twin (`sim/sunny-isaac-sim/ws30_station/`). ETH3D `kicker` is the one-time holdout on day 7.

## Your paths

`sim/sunny-scene-recon/**`, `sim/sunny-isaac-sim/ws30_station/**`, `sim/sunny-isaac-sim/photo_recon/**`, `twins/**`, `experiments/recon/**`, `reports/divisions/recon.md`. New recon scripts go in `sim/sunny-scene-recon/colab/`. `sim/sunny-isaac-sim/colab/**` is frozen: copy what you need.

## Cycle 1 milestones (architecture section 6, in order)

R1 package what exists as `twins/delivery_area/v0` and `twins/ws30/v0` at grade physics. R2 render gap diagnosis: 3DGRUT native render against the Isaac Sim render of the same USDZ at the six held-out poses, scored with the sealed scorer (this decides whether "looked unreal" is the splat or the Isaac render path; nobody has measured it). R3 the 11-26 plan Task 1 (one pose solve). R4 prior-filled collider (11-26 plan Tasks 2 to 4). R5 photoreal push: fix what R2 blames, then the depth and normal loss, until `twins/delivery_area/v1` passes at grade photoreal. R6 holdout and robot viewpoints from `sim/manip/cameras/delivery_area.json` (manip writes it).

The 11-26 plan is `docs/superpowers/plans/2026-11-26-shared-poses-and-depth-prior.md`. Execute it task by task; it predates the harness, so each of its tasks also gets a card.

## Public-data accuracy benchmark (priority from Sunghwan, 2026-12-08)

Reconstruction accuracy on public datasets comes first, before any capture of our own. Alongside R1 to R6, build a benchmark table that scores our pipeline the way the papers do and puts our numbers next to published ones: ETH3D high-res training scenes with laser scans (F1 at 2 and 5 cm with the official evaluator; delivery_area first, then the indoor and industrial ones), Tanks and Temples training scenes with ground truth (Meetingroom, then Church, Barn, Courthouse; official F-score at the dataset threshold), and appearance (PSNR, SSIM, LPIPS on held-out views). Name each published comparison number with its paper and table in the card before the run. Keep the table in `docs/research/recon_benchmark.md` (create it under `twins/`-style ownership: you own that one file) and update it with every new run. Gated sets (NVIDIA NuRec, ScanNet++) wait until Sunghwan provides access.

## Standing rules for you

- Every method change gets an Opus critic subagent review before and after (`critic.before` and `critic.after` in `result.json`, notes in `docs/research/`). Focus the critic on whether the method is right, not on local debugging.
- Compare methods head to head instead of adopting one on a reviewer's word (gsplat 2DGS is R&D's challenger, D3).
- Ship manip a physics-grade v0 on day 1 so they are never blocked; message manip when each twin version passes `check_twin.py`.
- WS30 heights were measured with Depth Anything V2 Metric Indoor Large (non-commercial); swap to MoGe-2 or DA3 Metric-Large when you rebuild `ws30/v1`.
