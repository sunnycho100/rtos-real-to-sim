# Critic: floor fill under the capture area

## 1. Before the run (2026-12-08)

**Scope.** free_floor needs the cell inside two camera images, so the standing area lies mostly outside it. The roughly 60 m² centre, where a missed pit or bench would be false free, is unscored, so the report below matters more than check_twin.

**1. Prior.** Sound only at the footprint: about 0.5 m around each standpoint, plus the path between phone frames. The connected empty region is shaped by what the collider missed, not by where anyone stood. The prior breaks on stairs and ramps (flat plane across steps), captures from a ledge, vehicle or ladder, and a drain, pit or low planter between standpoints that outward cameras never saw. Ground under a tripod is camera z minus 1.47 m: 43 free height samples.

**Leak, the worst bug.** A camera region is filled even when it touches the raster border, and the empty quadrant at x > 6, y < 5 reaches that border. One ring gap over about 10 cm (one 5 cm closing step, vertex-based occupancy) floods the exterior and grows bbox_m. Never fill a border region; clip to the camera hull dilated 1 m. Self-check it.

**2. Enclosed clause.** Drop it. It floors pits, light wells, basins, and rooms with roofs above 2.5 m: phantom floor over a drop. fill_cracks.py already closes small cracks.

**3. Flat fill.** The ring is the worst floor in the scene (near-field PatchMatch, Poisson skirts) and a flat median steps wherever it tilts. Fit a robust plane to TSDF-only ring cells plus the tripod ground samples; above 2 cm residual, use a harmonic fill or skip. Extend the fill one cell under bordering geometry, 5 mm below it, since 5 cm vertex cells leave seam gaps that 1 cm rays find.

**4. Gaming.** Inputs are our collider, COLMAP poses and level_scene's GT-free frame, so not gaming. It becomes gaming if regions or heights read free_floor or the laser, if parameters are tuned by rerunning check_twin, or if p95 passes by dilution: floor_errors is a per-cell vertex percentile, so new z ≈ 0 cells lower p95 without fixing a bad one. Freeze parameters and rerun on a non-planar scene (ETH3D courtyard).

**5. The 0.051 m p95.** Likely not the hole. fill_cracks adds Poisson triangles only 3 to 50 cm from the TSDF, so any over the floor sit 3 cm or more off z = 0, inside floor_errors' 0.3 m band. Check: p95 on TSDF vertices only, per-cell error against distance to the centre, and a plane fit for tilt. If Poisson explains it, keep floor Poisson triangles within 3 cm of z.

**6. Decision rule.** Keep the fill only if check_twin passes, p95 is at most 0.02 m over cells present before the fill, no region touches the border, and the laser marks at least 95% of filled area flat (within 3 cm) and clear (nothing 5 cm to 1.8 m up), with no contradicted blob over 0.25 m². Report filled m² per region, share inside free_floor, laser confirmed, contradicted and unobserved shares, ring step p99 and max (bars 2 and 5 cm), plane tilt and residual, and an H1 walk across the seam.

## 2. After card 08, before card 09 (2026-12-08)

**1. Reach.** Blind distance is right only if the band lies inside it,. The band is uneven (wide left and lower right, thin top right), which fits outward cameras at different pitch, but also fits ground seen only in the bottom rows of one or two frames, where PatchMatch consistency drops it. Free check first, from poses and intrinsics only: per card 08 band cell, distance to the nearest camera over its blind radius, and how many frames see it more than 5% above the bottom edge. If over 80% of band area is within blind radius plus 0.5 m, run card 09. If most band cells are seen by 2 or more frames, it is a reconstruction failure; define reach as "seen by fewer than 2 frames away from the image edge" instead. Two defects either way: a level or upward frame returns the 6 m cap, so one sky shot floods a 6.5 m disk; and the isotropic disk overreaches behind each camera into unrelated measured floor holes (dilution).

**2. Risk.** Anything shorter than h(1 - d/blind) at distance d stays unseen: kerbs, drains, low planters, a step down. Only the ring guards stop it being floored. Report, for the new band fill alone: laser confirmed, obstacle and unobserved shares, largest contradicted blob, area seen by 2 or more frames, share of cameras at the cap, and fill outside the card 08 band.

**3. Cracks.** Separate card. First split card 08's holes and the 1.01 m crack into band and elsewhere; a crack in the band belongs to card 09. The 267 skipped crack regions are a guard question for card 10.

**4. Decision rule.** Keep REACH=blind if holes are at most 0.04, max crack at most 0.30 m, floor p95 at most 0.02 m, laser agreement at least 0.875, the laser marks at least 95% of the new band fill flat and clear with no contradicted blob over 0.25 m², no capped camera adds fill, and no region touches the border. Then rerun frozen on the ETH3D courtyard.

## 3. Before card 10 (2026-12-08)

**1. The open strip is wrong.** A 0.25 m gap is a hole a foot drops through, and on free_floor a crack eight times the 0.03 m bar: card 10 fails check_twin wherever a bad seam cell is seen. The guard is also unsigned (`abs(fz - pz)`). A seam cell 3 to 14 cm above the plane is an obstacle foot inside the 15 cm band (the 0.139 m max); plane fill up to it is the lower side and the true riser. Only a seam below the plane is a drop that should stay open. Free check: count bad seam cells by sign and inside free_floor. If all are above, run STEP_GUARD=signed instead.

**2. Reach report.** Split the new capture fill into card 08 band, hull plus 1 m outside the band, and outside both (behind cameras, open quadrant). Per zone: m², laser flat and clear, contradicted and unobserved shares, largest contradicted blob. Capture regions skip the border test and 6.3 m disks reach the raster edge: report border-touching cells. Report band holes separately so outside fill cannot dilute them.

**3. Decision rule.** Keep only if check_twin passes, floor p95 is at most 0.02 m on pre-fill cells, no fill touches the border, the laser marks at least 95% of each zone flat and clear with no contradicted blob over 0.25 m², and every open strip borders a below-plane step. If only the outside zone fails, clip reach to hull plus 1 m.

## 4. Before card 11 (2026-12-08)

**Free check.** Measure each 5 to 7 cm hole's distance to the nearest v0.3 fill cell first. The skirt goes only under floor cells, never under wall feet or box edges; if most small holes sit on a fill edge, a skirt under every occupied neighbour at 5 cm is the whole fix. (Measured: 15 of the 30 small holes touch the fill edge, 15 sit away from any fill, so the raster card goes ahead.)

**1. Arms.** The small holes must close: one 5 cm hole already scores 0.05 m against the 0.03 bar. Vertex raster at 2 cm is the smaller change, so it is the candidate; the ray raster is the alternative. Report the vertex arm's spurious crack regions (empty 2 cm cells inside measured triangles get planes over real floor). A 2 cm centre-ray raster resolves every gap that can fail the bar.

**2. Risks.** Start rays at 1.85 m, the scorer's top, so a floater between 1.85 and 2.5 m cannot block fill over a hole the scorer counts. Tabletops are occupied, never floor. "First hit within 15 cm" admits wall-foot cells the vertex `above` test dropped, so report ring residual and tilt per region against card 10. More small regions qualify as cracks, and a pit with unreconstructed sides shows no drop at the seam. At 2 cm one quad per cell is about 650k triangles: emit one quad per row run (a plane is linear, so it is exact).

**3. The crack card.** Area limits and closing radii are size guesses read off the sealed points: reject them. free_floor only holds ground two training cameras saw, so every hole inside it was photographed but not reconstructed (an MVS failure, not unseen ground). Fill an empty region only where our own rendered depth or unfused MVS points land on the ring plane (within 3 cm, scaled by range) in at least 2 views; a pit renders beyond the plane. Without that evidence the exterior gaps are an honest stop. Freeze the rule and run it on courtyard before trusting delivery_area.

**4. Decision rule.** Keep an arm only if small holes fall from 25 to 5 or fewer, holes are at most 0.037, the crack is not above 0.39 m, floor p95 is at most 0.02 m, the 5 cm laser agreement stays at least 0.865, no fill touches the border, the laser marks at least 0.95 of the new fill flat and clear with no contradicted blob over 0.25 m², and fill triangles stay under 300k. Vertex arm if it passes; ray arm only if it passes and the vertex arm does not.

## 5. Before card 14 (2026-12-08)

**1. Circularity.** The collider is not the fused cloud: recon.sh feeds the same geometric maps into the TSDF (clipped at 60 m, then depth_trunc 12 m). A hole means no geometric depth there in any view, depth past 12 m, or depth the TSDF carved away; the rule can only recover the last two. Free check first: on the wide holes, count confirming, beyond and front votes, split at 12 m. If most confirmations come from past 12 m, the card is a hidden depth_trunc change with a weaker test. If fewer than 2 views confirm almost everywhere, stop honestly; the photometric arm must not rescue it.

**2. Failure modes.** A depth tolerance of 1% admits that much horizontal offset along a grazing ray: at 15 m a hit on the far lip of a drain confirms the drain. Back-project the pixel and require the hit within one cell (xy) and 2 cm (height). Photometric maps spread the ground plane into textureless and occluded pixels, so they confirm floor over a pit: diagnostic arm only. A car underside or a low wall top gives front hits (no fill), which is safe. Ten floor cells in a 51 x 51 window is 0.4% coverage and one-sided at an edge: fit a plane and require a quarter of the window measured. Drop views under about 5 degrees of elevation. Assert T is rigid. Reproject fused.ply into the maps first: median error under 1 cm proves the 3200 px scaling.

**3. Votes.** Geometric pixels already passed 2-view consistency, so one hit beyond the cell by more than 10 cm is a real drop and vetoes it. For smaller beyond hits keep at least 2 confirming and more confirming than beyond. Report the area the veto costs.

**4. Courtyard.** Required before shipping, parameters frozen now; not needed before scoring delivery_area.

**5. Decision rule.** Run only if the free check gives 2 or more confirming views on at least half of the wide-hole area and the reprojection check passes. Keep the geometric arm only if the crack is at most 0.19 m, holes at most 0.0321, small holes at most 3, p95 at most 0.02 m, the laser marks at least 0.95 of the evidence fill flat and clear with height error p95 at most 2 cm, no contradicted blob over 0.25 m², no evidence cell over a laser-measured drop of more than 5 cm, no fill on the border, and under 300k triangles. The photometric arm is never kept. Repack and ship only if the crack is at most 0.03 m and the frozen courtyard run passes the same laser checks.

Measured before card 14 (`sim/sunny-scene-recon/colab/evidence_check.py`, output `docs/research/floor_evidence_check.json`): reprojection median 0.0029 m, so the maps are read right. On the 2.013 m² of wide holes only 0.04 of the area has 2 or more confirming geometric views (0.039 kept by the rule, none of it from past 12 m), against the gate of one half. These holes have no PatchMatch depth in any training view: an MVS failure the photos cannot repair. Card 14 is not run; the crack on delivery_area is an honest stop until another evidence source exists.

## 6. Before card 15, the MoGe-2 floor as a declared guess (2026-12-08)

**1. Acceptable only as a labelled guess that cannot change the physics grade,** and only after two controls show the vote can say no. As written the confirmation is circular: inside a 0.25 to 0.39 m gap the local log scale takes the scale of the nearest anchored cell, and those anchors are the ring floor that `local_planes` fits, so the prior is rescaled onto that plane and then "confirms" it. Votes from the same network scaled to the same anchors are one opinion counted many times.

**2. The 2 cm test** is really a depth test of about one cell, 0.2 to 1.7% at 3 to 10 m: the global scale alone will almost never pass and the local scale will almost always pass on flat-looking pixels. Two controls from training data decide whether the vote means anything. Positive: hide PatchMatch anchors in 0.25 to 0.4 m strips of measured floor at the same range, rescale, vote; report fill rate and height error against PatchMatch. Negative: hide anchors over measured non-plane cells inside candidate windows (kerbs, wall feet, steps), vote; the false-fill rate is the share filled. Free check first: views that see each wide-hole cell in frame, 5 degrees down, not occluded by the collider; stop if fewer than 2 see most of it.

**3. Laser coverage.** At 13% seen about 0.2 m² is scored, under the 0.25 m² blob bar: it cannot fail, so it cannot pass. A verdict needs at least 0.5 m² laser-seen, 25% of the prior fill seen, and 20% seen in each component that holds 80% of the fill; below that, "unscored", not "agrees".

**4. Marking.** A separate mesh and prim `prior_floor`, never merged into plane runs; twin.json `prior_filled` with m², cells file, model and weights, scale arm, controls, laser-seen share and verdict. check_twin's grade, holes, crack and p95 use the collider without the prior (a gap closed only by the prior still counts as open); a "with prior" line is informational. Manip and fleet loaders exclude `prior_floor` by default.

**5. Decision rule.** Run only if the free check finds 2 or more views on at least half the wide-hole area. Keep the local arm as prior_filled only if the positive control fills at least 0.8 of hidden floor with height error p95 at most 2 cm, the negative control false-fills at most 0.05, the global arm is reported beside it, laser coverage meets item 3, the laser marks at least 0.95 of seen prior fill flat and clear, no contradicted blob over 0.25 m², no prior cell over a laser drop of more than 5 cm, and no fill on the border. Otherwise reject. delivery_area stays physics-fail either way.

Measured before card 15 (`visibility_check.py`): 0.828 of the 2.013 m² of wide holes is seen by 2 or more unoccluded training views (median 2 to 3), so the free check passes: the floor was photographed and PatchMatch did not match it.

After card 15: the controls did their job. The local-scale vote refilled 0.694 of hidden floor at the right height but also 0.378 of hidden wall feet and kerbs, so it cannot tell floor from non-floor; the global scale fills almost nothing. The laser agrees with the prior fill where it looks (0.9934) but sees too little to score it. Rejected; no prior floor in any twin.

## 7. Before card 16, planar-prior MVS on the gaps (2026-12-08)

Candidates: APD-MVS (CVPR 2023) and ACMMP (TPAMI 2022), both MIT-labelled; ACMMP credits GPL-3.0 Gipuma and APD-MVS descends from the same line, so both are NC-internal baselines until the R&D division audits the code. A pass shows the floor is recoverable, not a product path.

**1. The card 15 controls cannot fail here.** Emptying raster cells hides nothing from an MVS, and the hidden strips and kerbs are already matched, textured surfaces; the height check is circular too (the plane comes from the ring a planar prior also uses). Use texture-matched controls: score pixels by gradient energy or reference-view NCC at matched range and elevation; positive strips and negative non-floor cells must sit in the gap pixels' texture quantile. Report a harsher negative arm: blank kerb and wall-foot pixels to their mean colour in every view, then run the MVS (mostly matters for ACMMP's planar prior). Free check first: if the gap pixels are not lower texture than measured floor at the same range, the failure is viewing geometry (3 to 10 m, low elevation, 2 to 3 views) and the card tests the wrong hypothesis. Also check PatchMatch's photometric maps over the gaps: depth on the plane that failed consistency points to geometry, not texture.

**2. Filter the depth maps** with one fusion check for both repos (1 px reprojection, 1% depth, at least 2 consistent sources), or the veto is invalid. That needs 3 views: report the gap area seen by 3 or more first; under half, stop.

**3. Fairness.** A zero arm: COLMAP PatchMatch rerun with the same 38 views, resolution, reference views, pair.txt and depth range. Published defaults for both repos, the same pair.txt and depth range, no tuning on the controls.

**4. Decision rule.** Run only if the gaps are lower texture than measured floor and 3 or more views cover at least half the gap area. Keep an arm only if the zero arm reproduces about 4%, the arm confirms at least half the wide-hole area, the texture-matched positive control fills at least 0.8 with height error p95 at most 2 cm, the texture-matched negative control false-fills at most 0.05 (blanked arm beside it), laser coverage meets section 6 item 3 with at least 0.95 flat and clear, no blob over 0.25 m² and no cell over a laser drop, and crack and holes meet card 14's bars. If both pass, keep the lower negative false-fill. Neither passes: the floor is capture-only.

Measured before card 16 (`gap_texture_check.py`, output `docs/research/floor_gap_texture_check.json`): 3 or more unoccluded training views see only 0.29 of the wide-hole area (gate: one half); the gap pixels are not lower texture than measured floor in the same range and elevation bin (median ratio 0.96; 0.308 under the bin's 25th percentile, near the 0.25 of equal texture); PatchMatch's unfiltered photometric depth lands on the floor plane in 2 or more views over only 0.079 of it. The failure is viewing geometry (2 views, far and low), not texture, so a low-texture MVS tests the wrong hypothesis. Card 16 is not run; the delivery_area floor is capture-only.
