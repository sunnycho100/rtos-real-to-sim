# delivery_area twin

ETH3D's delivery_area (an indoor loading area with a roofed section), rebuilt as a photoreal splat plus a collision mesh. **It is not shipped.** The floor fails the physics crack bar on a few gaps the photos never reconstructed, and only a new capture fixes that. One straight strip of floor is clean and usable for driving and carrying tests.

**License:** ETH3D is CC BY-NC-SA 4.0, so this twin is for internal tests and scoring only, never customer material (`product_ok: false`).

## Versions

| Version | Collider | Floor holes | Max crack | Collider within 5 cm of laser | Splat LPIPS | check_twin |
|---|---|---|---|---|---|---|
| v0 | TSDF with Poisson crack fill | 0.1109 | 0.77 m | 0.8021 | 0.245 | fails holes and crack |
| v0.3 (current) | TSDF with floor filled from the measured floor | 0.0413 | 0.39 m | 0.8696 | 0.245 | fails crack only |

Physics bars: holes at most 0.05, crack at most 0.03 m, collider within 5 cm at least 0.75, frame error at most 0.001 m, floor height 95th percentile at most 0.02 m. Photoreal adds LPIPS at most 0.20.

v0.3 passes every physics bar except the crack: frame error 0.000011 m, floor height 95th percentile 0.0139 m.

## The clean strip (use this now)

On v0.3 the longest straight free strip runs 8.9 m at heading 5 degrees, centre line from (-3.63, -3.42) to (5.24, -2.65) in twin metres, half-width 0.6 m. Over that rectangle the sealed floor metrics give holes 0.0023 and max crack 0.03 m (at the bar). The rectangle's corners are about (-3.58, -4.02), (5.29, -3.25), (5.19, -2.05) and (-3.68, -2.82). A body centred on the line can reach 0.6 m to each side, with its centre between the two endpoints. Fleet uses it for F4b. `sim/sunny-scene-recon/colab/floor_report.py` finds a strip for any other width.

## Why the floor fails

The remaining holes are places with no surface at all, mostly on the free floor's west edge (x about -4, y 3.4 to 9.7) and by the south-east wall (around 5.5, -3.7). The widest is 0.39 m.

- Two or more training photos see 0.828 of that area, but only 0.29 is seen by three or more, at long range and low angles.
- The gaps are as textured as the floor around them, so this is viewing geometry, not texture.
- PatchMatch produced depth there in no view, so stereo cannot recover it.

What was tried, each recorded as an experiment card in `experiments/recon/`:

- Floor fill from the measured floor (cards 08 to 11): closed the camera's own blind area and the small gaps (holes 0.1109 to 0.0321 on the newest collider, not yet packed).
- MoGe-2 depth as a declared guess (card 15): rejected, because it filled hidden wall feet and kerbs as readily as floor.
- A low-texture stereo method: not run, because the free checks showed texture is not the cause.

**The fix is a capture that sees that floor:** at least three standpoints within about 3 m of each area, looking down. The areas are:

- the west edge, x about -4, y 3.4 to 9.7;
- around (5.5, -3.7);
- x 0.3 to 1.8 at y about -4.7, and x -2.9 to -1.7 at y about -5.4;
- around (4.8, 10.9).

## Appearance

The packed splat (1M Gaussians) scores LPIPS 0.245 on 6 held-out photos. Raising the cap to 3M Gaussians gives 0.2028 (mean of two seeds, run-to-run noise 0.003), just above the 0.20 bar and not yet packed. Two ways to pull the splat's depth onto real surfaces cost too much. A MoGe-2 depth prior put 0.25 of pixels within 5 cm of the laser but raised LPIPS to 0.2458. R&D's multi-view photometric term made the splat diverge. For geometry agreement R&D's 2DGS route is better (0.52 within 5 cm), at LPIPS 0.286.

**The splat is for looks; the collider is the surface a robot touches.** The packed splat's depth sits a median 0.42 m behind the laser (about 0.1 m at the 3M cap).

## Loading

Binaries are in `$RTOS_ARTIFACTS/twins/delivery_area/<version>/`: `splat.usdz` (NuRec, collider embedded), `collider.ply` and `eval/`. In the USDZ the collider is the invisible collision prim `/World/gauss/mesh` in v0.3 (`/World/mesh` in v0). The twin frame is +Z up, metres, floor at z = 0; `T_twin_from_recon` in `twin.json` maps the reconstruction frame into it. `free_floor` in `twin.json` is the laser-checked flat floor, the area the floor bars are scored on. The roofed area has no laser ground, so it is left out.

Check a version with `RTOS_ARTIFACTS=... python sim/contracts/check_twin.py twins/delivery_area/v0.3`.
