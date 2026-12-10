# Capture protocol: a walk-around that sees the whole floor

Owner: recon. For one person with a phone or a 360 camera, indoors or in a yard up to about 30 m across.

## Why this exists

Two public scenes fail the physics bars on floor coverage, not on the method:

- **delivery_area (ETH3D, 44 DSLR photos):** the floor gaps that hold the crack at 0.39 m are seen by 3 or more training views over only 0.29 of their area. They are as textured as the floor that did reconstruct (ratio 0.96), so the cause is where the photos were taken from, not the surface (`docs/research/floor_gap_texture_check.json`).
- **courtyard (ETH3D, 38 photos, card 20261208-19):** the measured floor leaves 0.47 of the free floor without surface. The largest hole is about 5 m² in the middle of the court. The photos face the facades, so the open ground in the middle is only seen far away and at a grazing angle.

Over the whole free floor, the view-count check below (`docs/research/capture_view_counts.json`) gives 0.768 (delivery_area) and 0.786 (courtyard) seen by 3 or more views, with under-3 patches up to 7.8 m² and 2.0 m². Both captures fail it.

PatchMatch needs each floor point in at least three photos that look at it from nearby and from above. Photos aimed at walls from the room's edge never give that for the middle of the floor. No fill rule recovers it (cards 15 and 16 tried a depth prior and planar-prior MVS), so the capture has to.

## The rule

Every walkable floor point is seen by **3 or more photos**, each taken **within about 3 m** of the point and **looking down at least 30 degrees** onto it, from standpoints at least 0.5 m apart.

## Phone

- Use the ultra-wide lens (0.5x). Lock focus and exposure (long-press on the screen) and shoot in landscape.
- **Calibrate the lens first.** Before the walk, film a printed ChArUco board from about 20 angles with the same lens, focus lock and resolution, and solve the intrinsics (focal length, principal point, distortion) from it. The pose solve keeps them fixed. Self-calibrated intrinsics from a forward walk come out wrong: on ETH3D's walked sequences COLMAP's focal length was 7 and 26 percent high and the 11 m walks bent by over 1 m (card 32).
- **Lanes:** walk straight lanes across the floor, 1.5 m apart, with the phone at chest height tilted about 45 degrees down. Take a photo every step (about 0.7 m). Then walk the lanes again at right angles to the first set.
  - The ultra-wide lens is what makes one pass per lane enough. On an empty 8 by 8 m floor in simulation, these lanes meet the floor rule on 0.993 of the floor with it, but on 0.923 with the main lens (1x), which misses the strip behind where each lane starts. With the main lens, walk every lane both ways (0.999). Walls, furniture and the walker's body were not simulated (scout `floor_rule.md`, rerun by recon).
- **Perimeter:** one loop 1 m in from the walls, phone level, facing the walls. This gives the walls and their feet.
- **Obstacles:** circle each table, shelf or machine at about 1 m with the phone at knee height, so the floor around its feet is in view.
- Video works instead of photos: walk slowly (about 0.5 m per second) and keep 2 frames per second.
- **Scale:** about 300 photos and 25 minutes for a 15 by 20 m space.

## 360 camera

- Hold it on a pole above your head, so you take up the bottom of the sphere and not the floor around you.
- Walk lanes 2 m apart and take a frame every 0.5 m. Each frame sees the floor all around within about 3 m, so one set of lanes is enough.
- Walk every lane in both directions, so the floor under your own feet in one pass is seen by the other.
- Add the perimeter and obstacle loops as for a phone.

## Scale and drift (both devices)

- Before the walk, tape out **a chain of six lengths marker to marker along the whole walk**: seven printed markers (A4 ArUco or ChArUco) taped flat to the floor, the first at the start of the walk and the last at its end, each length running between the centres of two neighbouring markers (card 40). Give each length a clear, flat floor path for the tape, and make the lengths as long as the site allows: on card 40's 1.1 to 1.4 m lengths, pixel and tape noise alone came close to 0.3 percent. Write down each marker's ID and the order of the chain.
- Use a steel tape pulled flat on the floor. Read each length to the millimetre, measure it twice, and write both readings down next to the two marker IDs. Take a photo of the notes.
- Walk so that every marker is seen within about 2 m in at least 10 frames. Each marker centre is then found to about 2 mm or better.
- **Scale** comes from all the lengths but one, which is held out as the check. Until poses.sh has its MARKERS step (the next recon card), scale is the mean of those ratios (taped length over reconstructed length); after it, it is the bundle adjustment with those lengths as constraints. Hold out an interior length, not one at either end of the walk: held out, the end lengths had the larger errors for all three methods in card 38 (median over folds). It goes in `twin.json` with all the ratios, which one was held out, and `scale_source: "taped_markers"`. The phone's own scale (an ARKit or LiDAR app) is never the scale source.
- **Drift check:** after scaling by the others, the held-out length must match its tape within 0.2 percent. If it doesn't, the solve's scale drift is past the bar (before the MARKERS step: one uniform scale is not enough). Re-measure the taped lengths first, then reshoot.
- **Walked solves and this check.** Even with the lens calibrated, the scale of walked single-camera solves changed 0.74 and 1.11 percent between thirds of 9 to 12 m ETH3D walks (card 33). Rescaling the solve along the walk from three lengths after the solve cut the held-out error from 0.52 to 0.33 percent (median, stand-in lengths of 1.7 to 4.6 m), but it worsened forest's camera path on all four folds (1 to 19 percent) while improving delivery_area's (24 to 36 percent), so it is not used (card 38). A bundle adjustment with the three taped distances as constraints (card 39) improved the camera path on both walks (noise-free) and edged out that rescaling (0.31 percent median), but three constraining lengths in a bundle adjustment do not bring walks like these within 0.2 percent either, and on interior held-out lengths its median was worse than the rescaling (0.31 against 0.25 percent, winning on delivery_area and losing on forest); it is not used. A chain of six lengths marker to marker along the whole walk, as constraints in that bundle adjustment, brought the median held-out interior length within the rule (0.16 percent noise-free, card 40: stand-in markers with 1.1 to 3.5 m lengths on the two ETH3D walks), though 3 of 8 held-out lengths still missed it, and the scale field, uniform scale and the bundle adjustment without the distances stayed at 0.43 to 0.62 percent. With pixel and tape noise added the chain met the rule on half of the draws, and the solver's tape weight is still to be set for real tape noise. This is why the protocol tapes the chain. If a reshoot fails the check again, hold the capture and report it.
- **Placement:** anchor the twin by its centre, not by a corner.
- Why 0.2 percent: scaling delivery_area's laser shows the share of points within 5 cm holds to 0.1 percent and falls off past 0.3 percent, so a twin placed at its centre carries at most 0.2 percent (scout, `docs/research/scout/scale_tolerance.md` on its branch).
- 0.2 percent is close to what the measurement itself allows. With marker centres at 2 mm and tape readings at 1 to 2 mm, each ratio of a 5 m length carries about 0.065 percent of noise. The held-out ratio against the mean of three others then carries about 0.075 percent and misses 0.2 percent about 1 time in 130 with no drift at all (normal errors). Shorter lengths carry more: on card 40's 1.1 to 3.5 m chain the noise alone reached 0.16 percent at p95 (median over held-out lengths) and up to 0.33 percent. That is why the lengths are re-measured before any rejection.

## Both

- Keep people and vehicles out of the space, or wait for them to pass.
- Use even light: no direct sun patches moving across the floor during the walk, and no flash.
- Shoot the photos as one continuous walk, so every frame overlaps the one before it.

## Acceptance test

Run this the same day, before leaving the site if possible, so missed areas can be reshot:

1. Solve poses (COLMAP or GLOMAP) with the board-calibrated intrinsics fixed, and build the collider with the recipe up to TSDF (`recon.sh` with `STOP_AFTER=tsdf`).
2. Level it and get the free floor: `twin_pack.py floor COLLIDER CALIB SCAN_DIR OUT.json`. This takes the free floor from a laser scan (ETH3D's). A phone capture has none, so there the free floor is the hand survey: the walkable boundary and obstacle footprints, tape-measured in the marker frame and shrunk by 10 cm (`docs/research/floor_recapture_plan.md`). Floors built from the reconstruction's own points failed as references (cards 21 and 22).
3. Scale and drift: detect the seven markers, triangulate their centres, and compute the six chained ratios. Hold out one interior length and scale from the other five (once poses.sh has its MARKERS step, run the bundle adjustment with them as constraints); pass needs the held-out one within 0.2 percent.
4. Count views over every free-floor cell: `visibility_check.py COLLIDER images.txt OUT.json VIS.json all`.

**Pass:** `seen_by_3_share` at least 0.95 (the holes bar is 0.05), and no under-3 patch larger than 0.5 m² (the largest gap `floor_fill.py` fills as a crack). On a fail, reshoot the under-3 patches with the lane pattern and run the test again.

**Limit:** `visibility_check.py` counts a view when the point is in frame, at least 5 degrees below the camera and not occluded. It does not yet apply the 3 m and 30 degree parts of the rule. Courtyard shows the gap: 0.786 of its floor passes the count, but 0.47 of it has no surface. A pass is necessary, not sufficient, until the range and angle limits are checked on a new capture. Those limits are not tuned on delivery_area or courtyard, because those are the test scenes. When the angle limit goes in, the check reports the share at 5, 10, 15 and 30 degrees down: on ETH3D the 10 degree count already separates courtyard (0.17) from delivery_area (0.75), which the 5 degree count does not. The 3 m limit never binds at chest height once the 30 degree limit holds, since 30 degrees down from 1.3 m is within 2.6 m. The full rule is a conservative target, not a measured threshold: delivery_area meets it on 0.004 of its floor yet got surface on 0.889 (scout `floor_rule.md`).
