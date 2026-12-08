# UR20 stand-in against the Universal Robots published data

Question: does manip's MuJoCo UR20 (`sim/manip/controllers/scripted_ur20.py`) match the real arm well enough that "20 of 20" on T2 `lift_box` means something, in particular the fast profile (card 12, every move at 0.4 of nominal time)?

## Kinematics: match
UR's DH page (universal-robots.com/articles/ur/application-installation/dh-parameters-for-calculations-of-kinematics-and-dynamics, read) lists UR20 a2 -0.8620, a3 -0.7287, d1 0.2363, d4 0.2010, d5 0.1593, d6 0.1543 m, alpha pi/2, 0, 0, pi/2, -pi/2, 0. The stand-in's `DH` table is identical, so reach is the real 1.75 m.

## Mass: close
Same page: link masses 16.343, 29.632, 7.879, 3.054, 3.126, 0.846 kg, sum 60.9 kg (my sum). Datasheet total with no cable: 64 kg. Stand-in `MASS` sums to 53 kg of capsules plus 0.5 kg cup. Joints use gravity compensation, so the mass split only matters for dynamics under load, which a 2 kg box does not stress (payload 20 kg, datasheet).

## Joint limits and speeds
Datasheet (UR20 techsheet PDF, "Updated November 2026", read): every joint plus or minus 360 degrees; max speed base 120, shoulder 120, elbow 150, wrists 210 deg/s; TCP 5 m/s; payload 20 kg (25 with conditions). The stand-in allows plus or minus 360 on all joints except the elbow (plus or minus 180), which is tighter than real and never reached by the task.

Peak commanded joint speed of the scripted lift (cosine blend, peak = pi/2 x dq / T), seeds 0 to 19, worst over seeds, deg/s (`docs/research/scout/scripts/ur20_speed_check.py`, kinematic only):

| joint | limit | nominal (move 1.0) | fast (move 0.4) |
|---|---|---|---|
| base | 120 | 24.5 | 61.2 |
| shoulder | 120 | 24.0 | 59.9 |
| elbow | 150 | 30.8 | 77.1 |
| wrist 1 | 210 | 34.8 | 87.0 |
| wrist 2 | 210 | 0.0 | 0.0 |
| wrist 3 | 210 | 87.2 | 218.0 |

So nominal is far inside the real limits. The fast profile is inside on five joints (41 to 51 percent) and **over on wrist 3 by 4 percent (218 against 210)**, the joint that follows box yaw. That is a peak of a smooth profile, so a real controller would stretch that one segment slightly; success and the 8.6 s mean would barely move, but the claim "real-arm feasible" for card 12 needs that one segment slowed.

## Suction
Not checked against a real gripper. The stand-in uses an adhesion force of 150 N on a 16 x 10 cm pad for a 2 kg box (19.6 N weight). Real vacuum force is pressure difference times sealed area; a 16 x 10 cm sealed pad at 20 kPa would give about 32 N, at 60 kPa about 96 N (my arithmetic, no vendor data read). A pad that holds 2 kg with margin 2 needs at least about 40 N, so the stand-in is generous but not unrealistic only if the pad seals on the box top.

## Not done
Isaac Sim UR20 asset (joint limits, drive gains, whether a suction tool exists) was not opened. Cross-check it when the twin half of M5 runs.

## Addendum: suction sizing against vendor formulas (2026-12-08)
Correction first: the Suction section above says a 16 x 10 cm pad gives about 32 N at 20 kPa and 96 N at 60 kPa. That is a factor of 10 low. The area is 0.016 m2, so F = dp x A is 320 N at 20 kPa and 960 N at 60 kPa (theoretical, fully sealed).

Vendor method (Schmalz vacuum know-how pages, search excerpts, not read verbatim): F = dp x A; pull on the top face of a lifted load needs F >= m (g + a) S; safety factor S at least 1.5 for smooth dense parts, 2 or more for porous or rough ones (cardboard), 2.5 or more when the part is swivelled. OnRobot VGC10 datasheet (v1.7, excerpt): cup count x cup area (mm2) = 14700 x payload (kg) / vacuum (kPa), which includes 1.5 g acceleration.

For the 2 kg box (my arithmetic, script-free):

| a (m/s2) | S | force needed (N) | dp needed on 160 cm2 (kPa) |
|---|---|---|---|
| 2 | 2 | 47 | 2.9 |
| 5 | 2 | 59 | 3.7 |
| 10 | 2.5 | 99 | 6.2 |

OnRobot formula for 2 kg: 490 mm2 of cup at 60 kPa, 1470 mm2 at 20 kPa (one 30 mm cup is 707 mm2). So the stand-in's 150 N is above even the a = 10, S = 2.5 case (99 N), and a real pad needs only a few kPa over its sealed area, far under what a vacuum generator gives (about 80 percent, VGC10). The open risk is not force but seal: cardboard is porous and Schmalz says to run suction tests for porous parts. Not read: any UR20 specific tool, real leak rates for corrugated board, the Isaac UR20 asset. Caveat: search excerpts only, formulas should be confirmed on the Schmalz pages before a card cites them.
