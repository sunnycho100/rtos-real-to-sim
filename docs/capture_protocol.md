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
- **Lanes:** walk straight lanes across the floor, 1.5 m apart, with the phone at chest height tilted about 45 degrees down. Take a photo every step (about 0.7 m). Then walk the lanes again at right angles to the first set.
- **Perimeter:** one loop 1 m in from the walls, phone level, facing the walls. This gives the walls and their feet.
- **Obstacles:** circle each table, shelf or machine at about 1 m with the phone at knee height, so the floor around its feet is in view.
- Video works instead of photos: walk slowly (about 0.5 m per second) and keep 2 frames per second.
- **Scale:** about 300 photos and 25 minutes for a 15 by 20 m space.

## 360 camera

- Hold it on a pole above your head, so you take up the bottom of the sphere and not the floor around you.
- Walk lanes 2 m apart and take a frame every 0.5 m. Each frame sees the floor all around within about 3 m, so one set of lanes is enough.
- Walk every lane in both directions, so the floor under your own feet in one pass is seen by the other.
- Add the perimeter and obstacle loops as for a phone.

## Both

- Keep people and vehicles out of the space, or wait for them to pass.
- Use even light: no direct sun patches moving across the floor during the walk, and no flash.
- Shoot the photos as one continuous walk, so every frame overlaps the one before it.

## Acceptance test

Run this the same day, before leaving the site if possible, so missed areas can be reshot:

1. Solve poses (COLMAP or GLOMAP) and build the collider with the recipe up to TSDF (`recon.sh` with `STOP_AFTER=tsdf`).
2. Level it and get the free floor: `twin_pack.py floor COLLIDER CALIB SCAN_DIR OUT.json`. This takes the free floor from a laser scan (ETH3D's); a phone capture has none, so the free floor there has to come from the collider's own flat ground, which is not built yet.
3. Count views over every free-floor cell: `visibility_check.py COLLIDER images.txt OUT.json VIS.json all`.

**Pass:** `seen_by_3_share` at least 0.95 (the holes bar is 0.05), and no under-3 patch larger than 0.5 m² (the largest gap `floor_fill.py` fills as a crack). On a fail, reshoot the under-3 patches with the lane pattern and run the test again.

**Limit:** `visibility_check.py` counts a view when the point is in frame, at least 5 degrees below the camera and not occluded. It does not yet apply the 3 m and 30 degree parts of the rule. Courtyard shows the gap: 0.786 of its floor passes the count, but 0.47 of it has no surface. A pass is necessary, not sufficient, until the range and angle limits are checked on a new capture. Those limits are not tuned on delivery_area or courtyard, because those are the test scenes.
