# Critic: free floor without a laser (card 20261208-21)

## Before (scout, mini, 2026-12-08; full text on div/scout as docs/research/scout/critic_collider_floor.md)

- **Circular, and worse as the collider gets worse.** The first draft graded one collider per scene on a floor built from that same collider. Any defect that is not a clean hole removes its own cell from the scored area: a floater counts as an obstacle, a bumpy patch fails the 1.5 cm median, an edge hole is never enclosed. A worse collider gets a smaller, cleaner floor, and lost edge holes can cancel against roofed floor the laser never scored.
- **No crack bar** in the decision rule, though losing edge holes hits the widest crack first.
- **"Same thresholds" is not the same test:** at 1 cm samples a 25 cm cell holds 625 points, so "30 floor points" and "at most 2 points up" mean something else than at laser density.
- **The cells-only arm is an ablation, not an alternative.** A fair head-to-head is a floor from points every capture has that do not depend on the collider.
- **Change:** grade all the existing colliders under both floors; keep the rule only if pass or fail on the 0.05 holes and 0.03 m crack bars matches the laser for every collider, and at least 0.9 of the laser floor's hole rays fall inside the new floor.

## Response (card revised before any run)

- Candidate arm is now the fused PatchMatch points (every capture has them; independent of the collider graded). The collider's own surface is the head-to-head.
- Graded colliders: seven on delivery_area (v0, v0.1, v0.2, v0.3, card 11's two arms, the measured TSDF floor) and three on courtyard (measured floor, Poisson crack fill, seeded floor fill), all in one frame per scene so the laser floor is the same for each.
- Bars: same pass or fail on holes and crack for every collider, at least 0.90 of laser hole rays inside, plus laser recall at least 0.90 and obstacle share at most 0.02.
- Points are thinned to one per 1 cm voxel, so thresholds are areas: floor at least 30 cm2, blocked above 25 cm2 between 5 cm and 1.8 m. A small floater no longer blocks a cell (self-check).

## After (measured)

- The critic's main point held. The collider arm turned v0's laser fail on holes (0.1107) into a pass (0.0323): its floaters and Poisson patches removed their own cells.
- The fused arm removed that circularity and matched the laser's pass or fail on all 10 colliders. But the match is weak evidence: every collider fails the crack bar under the laser, and the arm still loses the edge holes the critic named. Only 0.35 to 0.81 of the laser's hole rays fall inside it, so its readings sit well below the laser's.
- What is left: a floor from reconstructed points cannot tell where the floor continues past its last point. The next source has to be independent of the reconstruction, such as the walk the operator took during capture.

## Card 22 before (recon, applying the card 21 critique)

- The camera path is independent of the collider and of the points, so the circularity above does not apply to its extent; blocking still uses the fused points, as in card 21.
- Edge holes are the target: card 21 lost them because points stop there. The path reaches the edge only where the operator walked, and ETH3D's operators shot from standpoints, not lanes. A fail here can mean the signal is weak or that this capture never walked the floor; the card reports per-collider hole coverage so the two can be told apart by where the missed holes sit.
- Same bars as card 21, declared before the run; the union arm is graded by the same bars, so it cannot win by covering more ground the laser calls blocked (obstacle share at most 0.02).

## Card 22 after (measured)

- Where the operator walked to the floor's edge the path carries the signal: on courtyard the union covers 0.26 to 0.38 more of the laser's hole rays than the fused floor.
- It also takes in ground the laser rule leaves out: 0.1855 of the courtyard union has laser points 5 cm to 1.8 m up. Slope and kerbs are the likely cause; not checked.
- On delivery_area the path sits in the roofed area, which has no laser ground, so the laser reference cannot judge it there.
- ETH3D was shot from standpoints. Only a capture walked in the protocol's lanes can settle whether the path closes the edge gap, so nothing was added to capture_protocol.md.
