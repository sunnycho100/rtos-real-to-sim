# recon division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/recon.md`).

## 20261208-17-r5-cap3m-mv

Tried: R&D's multi-view photometric term (from the PGSR paper, density detached) on the cap-3M 3DGRUT splat, from step 9000.
Predicted: within 5 cm of the laser 0.3, held-out LPIPS 0.205.
Observed: the splat diverged. From the term's first step, the share of pixels whose depth agrees across views fell every few hundred steps and the reprojection error grew from a few pixels to hundreds, and the run died on a CUDA error before scoring. The smoke check had warned of this: on the finished cap-3M splat only about a sixth of pixels agree across views, while the same check on the collider passes (the cameras are right).
Evidence: `experiments/recon/20261208-17-r5-cap3m-mv/evidence/mv_check_trajectory.jsonl` (the term's checks through the run).
Drop for 3DGRUT. R&D's result stands for 2DGS, whose surface depth agrees across views. The product trade the lead named holds: 3DGRUT for looks, 2DGS for geometry.
Needs from others: none.

## 20261208-18-splat-readout

Tried: the lead's question whether the splat's offset behind the laser is the readout: the same checkpoints composited by hand along each ray, read three ways (expected, median, peak depth), checked first against the renderer's own expected depth.
Predicted: the median readout puts 0.25 of cap-3M pixels within 5 cm of the laser.
Observed: the check failed its own gate. The hand compositing reproduces the renderer's opacity exactly but not its expected depth, so the renderer weights depth in a way a per-ray sort does not copy. The median readout does look much closer to the laser, but it is not claimed.
Evidence: `experiments/recon/20261208-18-splat-readout/evidence/readout_cap3m.json`.
Inconclusive. Next: read the median from the renderer itself.
Needs from others: none.

## 20261208-13-r5-cap3m-prior

Tried: the MoGe-2 depth and normal prior losses on the cap-3M splat, one variable against the cap-3M run.
Predicted: within 5 cm of the laser 0.25, held-out LPIPS 0.21.
Observed: the geometry moved a lot: within 5 cm 0.2517 and the median offset 0.0237 m. Appearance did not hold: LPIPS 0.2458, worse in 5 of 6 held-out views, and the near pillar smears in the render.
Evidence: `experiments/recon/20261208-13-r5-cap3m-prior/evidence/side_by_side_heldout_3.jpg` (photo beside render).
Keep only as the geometry arm, not for the photoreal splat. The smoke gate's prior count was read too early (one view at its first step); the full run had priors on every view. The multi-view term card stays on the plain cap-3M run.
Needs from others: none.

## 20261208-12-r5-cap3m-seed2

Tried: the cap-3M splat again with only the model seed changed, to measure run-to-run noise.
Predicted: held-out LPIPS 0.201 (0.19 to 0.215), median offset behind the laser 0.1 m.
Observed: LPIPS 0.2043 against the first seed's 0.2013, median offset 0.0863 m against 0.1028 m, and the share of splat depth close to the laser moved by under a hundredth. PSNR moved by half a dB (22.905 against 23.412), so PSNR alone should not rank arms.
Evidence: `experiments/recon/20261208-12-r5-cap3m-seed2/evidence/heldout_per_view.json` (per-view LPIPS beside card 07's).
Keep cap 3M: its gain over v0 is now claimed (LPIPS from v0's 0.245 to the two-run mean, well over twice the noise). The 0.20 photoreal bar is not claimed, since both runs sit above it. These noise figures set the bars for the prior card and the multi-view term card.
Needs from others: none.

## 20261208-15-floor-prior

Tried: the lead's declared guess for the floor gaps PatchMatch never matched: MoGe-2 depth per training photo, scaled to the measured depth around it, voting where the floor lies (as a separate prior floor mesh, never part of the collider). Before trusting it, two controls from training data: hide measured floor and see if the vote refills it; hide wall feet and kerbs and see that it does not. A global-scale arm ran beside it.
Predicted: the laser confirms 0.9 of the prior fill it sees; the positive control fills 0.7 of hidden floor; the negative control fills 0.05 of hidden non-floor.
Observed: the vote cannot say no. It refilled 0.694 of hidden floor at the right height, but also 0.378 of hidden wall feet and kerbs. The global arm fills almost nothing. Where the laser looks, the prior floor agrees with it (0.9934), but the laser sees too little of most pieces to score it.
Evidence: `experiments/recon/20261208-15-floor-prior/evidence/prior_report.json` (both controls, both arms).
Drop. No prior floor goes into any twin. delivery_area stays physics-fail: the fix is a capture that sees that floor.
Needs from others: a walk-around capture of the delivery area floor (the lead is raising it with Sunghwan).

## 20261208-11-floor-fill-raster

Tried: ran the floor fill's raster at 2 cm instead of 5 cm, so gaps inside a cell that holds a vertex become visible; candidate takes cells from the TSDF vertices, the head-to-head arm from downward rays on its triangles. Rules unchanged from card 10.
Predicted: floor holes 0.03 (0.02 to 0.04), the crack unchanged at 0.39 m, small holes (5 to 9 cm) down to about 3.
Observed: the vertex arm took the small holes from 30 to 3 and floor holes to 0.0321; the crack stays 0.39 m on the wide gaps, as predicted. The fill is one quad per row run, 87594 triangles. The laser agrees with the new fill where it sees it, and no fill reaches the raster border. The ray arm closed a little more (holes 0.0258) but put more fill under obstacles.
Evidence: `experiments/recon/20261208-11-floor-fill-raster/evidence/holes_vertex.json` (the holes left, by width and place).
Keep the 2 cm vertex raster. Not shipped: the wide gaps on the free floor's west edge and by the south-east wall fail the crack bar. The critic rejects size limits read off the test region; the next card fills a gap only where our own rendered depth lands on the floor plane, or it is an honest stop.
Needs from others: none.

## 20261208-10-floor-fill-signed

Tried: kept card 09's blind-distance reach and changed only the step guard: the fill now stays open only beside a drop (a seam cell more than 3 cm below the fill plane) instead of rejecting the whole region (`STEP_GUARD=signed`).
Predicted: floor holes 0.02 (0.0 to 0.08), crack 0.25 m, collider agreement with the laser 0.88.
Observed: floor holes 0.0413 and crack 0.39 m, both inside the predicted range; collider agreement with the laser 0.8696. The tripod area filled: every large seam step was a riser above the plane, none a drop. Where the laser sees the new fill it agrees with it almost everywhere. `check_twin.py` on `twins/delivery_area/v0.3` now fails only the crack bar.
Evidence: `experiments/recon/20261208-10-floor-fill-signed/evidence/collider_topdown_v03.png` (the fill meets the measured floor round the tripod area; the gaps left sit at the free floor's west edge and by the south wall).
Drop by the keep rule (holes had to reach 0.04 and missed by a hair), and v0.3 does not ship. It is still the closest twin to physics, so card 11 measures from v0.3 and changes only how the remaining cracks are filled. The fleet strip on v0.3 is clean.
Needs from others: none.

## 20261208-07-r5-cap3m

Tried: raised the 3DGRUT MCMC Gaussian cap from 1M to 3M on the delivery_area splat, one variable against v0.
Predicted: held-out LPIPS 0.225 (0.2 to 0.24), the depth offset unchanged at 0.4 m.
Observed: LPIPS 0.2013 (v0 0.245), PSNR 23.412, SSIM 0.8957; all held-out views but one improve, and that one is level. The depth offset prediction missed: the median splat depth behind the laser fell to 0.1028 m, but the share of splat depth close to the laser only rose to 0.087, so it reads as a cleaner depth readout more than better geometry (critic note in `docs/research/critic_depth_prior.md`).
Evidence: `experiments/recon/20261208-07-r5-cap3m/evidence/side_by_side_heldout_3.jpg`, `evidence/heldout_per_view.json`.
Keep, but no claim yet: one run per arm, and 0.2013 does not meet the photoreal bar. Card 20261208-12 runs a second seed for run-to-run noise; then cap-3M plus the MoGe prior.
Needs from others: none.

## 20261208-09-floor-fill-blind

Tried: grew the capture floor fill from the camera hull plus 1 m to each camera's ground blind distance plus 0.5 m (`REACH=blind`), everything else as card 08's plane arm.
Predicted: floor holes 0.035 (0.01 to 0.1), crack 0.3 m.
Observed: floor holes 0.1834 and crack 1.01 m, unchanged. The larger reach more than doubled the capture region (it reaches behind the cameras), its seam has a few steps over the 3 cm guard, and the guard rejects the whole region, so the capture area was not filled at all.
Evidence: `experiments/recon/20261208-09-floor-fill-blind/evidence/fill_report_plane.json` (the rejected region and its step numbers).
Drop. Next: card 20261208-10 leaves open only the seam cells with a large step instead of the whole region.
Needs from others: none.

## 20261208-08-floor-fill

Tried: replaced the collider's Poisson crack fill with planes fitted to the measured floor (`floor_fill.py`): the tripod area, clipped to the camera hull grown by 1 m, and small cracks. Plane fill and flat fill ran head to head on the same holes.
Predicted: floor holes 0.04 (0.0 to 0.11), crack 0.3 m, collider-to-laser agreement 0.82.
Observed: the two arms scored alike. The floor-height bar now passes and the collider agrees better with the laser (0.8802 of rays close to it, from 0.8021), because the Poisson triangles were what lifted the floor. But floor holes rose to 0.1812 and the crack to 1.01 m: the fill stops at the hull plus 1 m, and the ground the cameras could not see reaches further, leaving a band at the free floor edge.
Where the laser sees the fill, it agrees with it (`evidence/fill_check_plane.json`); most of the fill sits in the scanner's own blind spot under the roof.
Evidence: `experiments/recon/20261208-08-floor-fill/evidence/collider_topdown_v01.png` (the band of holes between the fill and the measured floor).
Drop; v0.1 not shipped. Next: card 20261208-09 grows each camera's fill to its ground blind distance.
Needs from others: none.

## 20261208-02-delivery-area-v0

Tried: rebuilt the October hybrid for ETH3D delivery_area (PatchMatch on ETH3D's poses, TSDF with crack fill, 3DGRUT 3DGUT MCMC, NuRec export in the dataset frame, collider packed as `/World/mesh`) on the shared AWS L40S in docker, and packed it as `twins/delivery_area/v0`.
Predicted: floor holes 0.03 (0.0 to 0.08), crack 0.03 m, collider within 5 cm of the laser 0.85, held-out LPIPS 0.36 (that was the README's VGG number).
Observed: floor holes 0.1109 and max crack 0.77 m over the laser free floor, so `check_twin.py` fails the physics floor bars. The rest passes: collider within 5 cm of the laser 0.8021, frame error well under the 0.001 m bar, splat render on the sealed AlexNet scorer LPIPS 0.245, PSNR 23.565, SSIM 0.8941. The splat still sits 0.421 m behind the laser (median) and disagrees with the collider on 0.9012 of opaque pixels (the splat and collider agreement share).
Why the floor fails: the holes sit at the edge of the empty centre in the top-down map, which is where the tripod stood for almost every photo. No photo saw the ground under the capture; the laser did.
Evidence: `experiments/recon/20261208-02-delivery-area-v0/evidence/collider_topdown.png` (collider from above, free floor outlined, holes marked), `evidence/side_by_side_heldout_3.jpg` (held-out photo next to the render: the far room is close, the near pillar is smeared).
Keep the build; the twin is not shipped at physics grade yet. Next: fill the floor under the capture area (card 20261208-08), then re-run `check_twin.py`.
Needs from others: none. Manip and fleet can load v0 for development now, away from the centre.

## 20261208-01-ws30-v0

Tried: packed the authored WS30 station (`ws30_station.usd`, CarDA plant frame) as `twins/ws30/v0`: the station file as `visual.usd`, every visible prim as a triangle collider, free floor on both walkways.
Predicted: no floor holes (range up to 0.01), no crack.
Observed: holes 0.0, max crack 0.0 m, floor height error 0.002 m median; `check_twin.py twins/ws30/v0` prints ok at grade physics.
Evidence: `experiments/recon/20261208-01-ws30-v0/evidence/collider_topdown.png` (collider from above, free floor outlined), `evidence/side_by_side_in_36.jpg` (real IN camera next to the Isaac render of the same station).
Keep. Shipped to manip.
Needs from others: RTOS to seal `twin_pack.py` (the floor metric) if it should count as an eval script. Not product-ready: the heights in `layout.json` came from a non-commercial depth model, swapped in ws30 v1.
