# Floor recapture: a one-page plan

Owner: recon, 2026-12-09. For Sunghwan to approve (morning ask 8).

**The ask.** About an hour on site with a phone, at a space we pick (an indoor room, garage or yard, about 15 by 20 m or smaller, with a floor nobody minds tape on). The aim is a twin whose floor can pass check_twin (holes at most 0.05, max crack at most 0.03 m), which neither ETH3D scene can. Both fail on where their photos were taken from, not on the method (`docs/capture_protocol.md`).

## Device

- **Phone video**, ultra-wide lens (0.5x), landscape, 4K at 30 fps, focus and exposure locked. We keep 2 frames a second, about 3000 frames for 25 minutes, then drop blurred ones. Before the walk, a minute of video of a printed ChArUco board calibrates the lens, and the pose solve keeps that calibration fixed (card 32: self-calibration on a walk got the focal length 7 to 26 percent wrong).
- **iPhone LiDAR, if the phone is a Pro (12 Pro or later):** one extra pass with an ARKit scanning app that exports the mesh as PLY or OBJ. This gives a second floor reference and a second scale check. Without LiDAR the plan still works; the tape survey below carries both.

## On site (about 65 minutes)

1. **Setup (25 min).**
   - Tape the corners of the walkable area.
   - Tape eight printed A4 markers (ArUco or ChArUco) flat on the floor, in pairs, one pair per quarter of the site. The four pairs give four lengths of about 5 m that together cross the long axis.
   - Pull a steel tape flat between the centres of each pair and read it to the millimetre, twice.
   - Add the two diagonals of the area.
   - Measure each fixed obstacle's footprint (table, shelf, machine) to the two nearest markers.
2. **Video walk (25 min), as the capture protocol.**
   - Lanes 1.5 m apart with the phone at chest height tilted 45 degrees down, at about 0.5 m a second.
   - The same lanes again at right angles. One pass per lane is enough with the ultra-wide (0.993 of an empty floor under the rule in simulation); with the main lens, walk each lane both ways.
   - One perimeter loop facing the walls.
   - A knee-height circle around each obstacle.
3. **LiDAR pass (10 min), Pro phones only.** One slow walk with the scanning app over the same area.
4. **Upload** the video, the LiDAR export and a photo of the tape notes. The acceptance check below runs on the AWS box, and its first steps come back in about an hour. A reshoot is then a short second visit to the patches it names.

## Scale and drift

This follows the capture protocol's scale section (scout's scale analysis):
- **Scale:** the mean of the four ratios of taped length over reconstructed length, written to `twin.json` with all four ratios.
- **Drift check:** the four ratios must agree within 0.2 percent (max minus min over mean). Otherwise one uniform scale is the wrong model: the lengths are re-measured, then the poses are re-solved with the markers as constraints, or the area is reshot.
- **Placement:** the twin is placed by its centre.
- **Not a scale source:** the phone's own scale (ARKit or a LiDAR app) never sets the scale. Published phone LiDAR drifts by centimetres to metres over tens of metres.

**Is 0.2 percent achievable with phone poses?** Just, and not with margin.
- **Measurement noise.** Each ratio carries about 0.065 percent from the measurement itself: marker centres at about 2 mm (an A4 marker seen within 2 m in 10 or more frames) and tape at 1 to 2 mm. Four ratios with that noise then disagree by more than 0.2 percent about 1 time in 8, with no drift at all (own Monte Carlo). With 5 mm marker error they would fail almost every time. Hence printed markers, many close views, two tape readings, and re-measuring before rejecting.
- **Drift.** Whether SfM on a crossed-lane phone walk drifts under 0.2 percent over 20 m is not measured anywhere I found. The crossings and global bundle adjustment should hold it, since this is SfM poses, not the phone's own tracking. Rolling shutter on video adds an unmodelled distortion. A drift test on ETH3D's walked sequences with ground-truth poses would settle it before the shoot.

## Free-floor reference without a laser

Check_twin scores holes and cracks over a free-floor region. On ETH3D that region came from the laser scan. Our two laser-free stand-ins failed, for the same reason: a floor built from reconstructed points can't tell where the floor continues past the last point, and that is where the holes sit. That covers both card 21 (from the collider's own points) and card 22 (from the camera path).

So the boundary has to come from a person, not from the reconstruction:
- **Primary:** the hand survey. The walkable boundary and the obstacle footprints are drawn from the tape distances in the marker frame, then shrunk by 10 cm to absorb tape error. The markers detected in the frames place this polygon in the reconstruction frame. It goes into `twin.json` as `free_floor`, the format check_twin and `visibility_check.py` already read.
- **Second reference (Pro phones):** the sealed laser rule applied to the LiDAR export in place of the laser. Scout's check of that rule on phone-like points finds it needs about 1000 points per m² and under about 1.2 cm of height noise, and that a noisy or warped scan marks fewer cells free. A thinner floor makes the twin look better than it is, so this reference reports its own free share against the hand survey and is never the one a twin ships on.
- **Report only:** card 22's camera-path floor. On a lane capture it should reach the edges, which ETH3D's standpoint captures did not, but it failed as a reference once.

## Checks before any training

All of these must pass, or the gaps are reshot:
1. **Poses:** at least 98 percent of kept frames registered, median reprojection error under 1 px.
2. **Scale and drift:** the four ratios agree within 0.2 percent.
3. **Coverage:** `visibility_check.py COLLIDER images.txt twin.json OUT.json all` over the surveyed free floor, counting a view only if it is within 3 m of the floor point and looks down onto it at at least 30 degrees. Pass needs `seen_by_3_share` of at least 0.95 and no under-3 patch over 0.5 m².
   - The 3 m and 30 degree limits are not in the script yet; recon adds them off-GPU before the shoot, with the share also reported at 5, 10 and 15 degrees down.
   - They are not tuned on delivery_area or courtyard, which stay test scenes.

## GPU cost to a twin (AWS L40S)

| Step | GPU time | Basis |
|---|---|---|
| Pose solve (GLOMAP), about 600 kept frames | 10 to 20 min | estimate |
| Collider: PatchMatch and TSDF | 60 to 120 min | estimate; scales with frame count, not measured at this size |
| Coverage check | none (CPU) | |
| Splat: 3DGRUT, cap 3M, 30000 steps | about 30 min | measured: 1818 s and 1843 s (cards 07 and 12) |
| Export and Isaac render check | about 10 min | cards 28 to 31 |

That totals 2 to 3 GPU hours, about 4 to 7 dollars at roughly 2 dollars an hour on demand. A reshoot repeats only the pose solve and the check.

## Decision for Sunghwan

1. Yes or no to the capture.
2. Which space.
3. Whether the phone is a Pro.

Recon then adds the range and angle limits to `visibility_check.py` and the marker ratio check, prints the markers, and locks a card with the bars above before anyone goes on site.
