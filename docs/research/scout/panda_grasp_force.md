# Franka Panda grasp force limits in MuJoCo and Isaac Sim, and fixes for drops above about 0.25 kg

Scout, 2026-12-08. For manip. Task from the lead: why a scripted grasp drops objects heavier than about 0.25 kg, and the usual fixes.

## Answer in one paragraph

In the Menagerie Panda the gripper is not force limited at 100 N as the `forcerange` suggests. It is a position servo with kp = 100 N/m on the tendon, and the `ctrlrange` stops the target at 0 (closed). So the squeeze force when you command "closed" on an object of width w is only about 100 N/m times the finger travel, which works out to **about 2 N total (1 N per finger) on a 4 cm cube and 2.5 N on a 5 cm cube**. The real Franka Hand's continuous grasping force is adjustable from 30 to 70 N (Franka manual, see "Real hand versus the models"). That caps the payload by friction at roughly m < mu N_total / g, which is about 0.2 to 0.3 kg at mu 1.0 to 1.5. Measured here: stock model holds 0.1 kg and drops 0.25 kg at mu 1.0, and holds 0.25 kg but drops 0.5 kg at mu 1.5. Raising the gripper kp by 10x holds 1.0 kg at mu 1.0 with 19.9 N total squeeze (`scripts/grasp_sweep_output.txt`).

## MuJoCo Menagerie franka_emika_panda (repo file evidence)

Source: `mujoco_menagerie/franka_emika_panda/hand.xml` and `panda.xml` at commit 526cc497 (local copy `wt-minilab/sim/menagerie`), Apache-2.0 (LICENSE).

- Gripper actuator (`panda.xml` line 275, same in `hand.xml` line 111): `general name=actuator8 tendon=split forcerange=-100 100 ctrlrange=0 255 gainprm=0.01568627451 0 0 biasprm=0 -100 -10`.
- Force on the tendon: `F = 0.01568627 * ctrl - 100 * L - 10 * Ldot`, clipped to +-100 N. The tendon `split` is `0.5*q1 + 0.5*q2`, so L equals the mean finger slide position (0 closed, 0.04 m open). ctrl 255 maps to target 0.04 m. kp = 100 N/m on L, kd = 10.
- Each finger receives coef 0.5 of F, so with the tendon at width w per finger (q = w/2 for an object of width w), F = 100 * q at ctrl 0, and each finger pushes with 0.5 F.
- Consequence: the largest squeeze you can ask for is at ctrl 0 with q = 0.04 (fully open, F = 4 N). For a 4 cm cube q = 0.02, F = 2 N, 1 N per finger. The 100 N `forcerange` is never reached. Nothing lets ctrl go below 0, so a "squeeze harder" command needs a stiffer actuator, not a lower target.
- Fingers: slide joints, range 0 to 0.04, armature 0.1, damping 1 (`hand.xml` default class). An equality constraint ties the two fingers (solimp 0.95 0.99 0.001, solref 0.005 1).
- Finger contact geoms: one mesh plus five tiny boxes, default friction (1, 0.005, 0.0001), condim 3, no pad-specific friction. Contact combines with the object by max of the two frictions. The `mjx_*` variants set pad `condim=3 friction="1 0.005 0.0001" solimp 0.99 0.995 0.01 solref 0.01 1`, so MJX gives the same friction.
- Arm joints: kp 4500/4500/3500/3500/2000/2000/2000, forcerange 87 for joints 1 to 4 and 12 for joints 5 to 7. So wrist joints saturate at 12 Nm. A heavy object far from the wrist can hit this, but it shows as sag, not slip.
- Repo state: `sim/vla_sim.py` line 96 uses blocks with friction 1.5 and mass 0.05; `sim/manip/tasks/pick_place_cube.json` uses a 5 cm cube, 0.1 kg, friction 1.0 (about 2.5 N total squeeze, margin about 2.5x); `lift_box.json` is a 2 kg box with friction 0.8 which needs a different approach (see below). I did not open manip's own model XML; check whether it overrides actuator8.

## Measured here (MuJoCo 4.1.0 on the mini, CPU, seconds)

Script `docs/research/scout/scripts/grasp_sweep.py`, output `scripts/grasp_sweep_output.txt`. Hand only on a stiff vertical slide, fingers down, 4 cm cube on the floor, close at ctrl 0 for 1.3 s, lift 15 cm, hold 1 s, held if the cube stays within 2 cm of the TCP and above 10 cm. Sum of finger normal forces measured from contacts.

| variant | 0.05 kg | 0.1 kg | 0.25 kg | 0.5 kg | 1.0 kg | squeeze |
|---|---|---|---|---|---|---|
| stock, mu 1.0 | held | held | **drop** | drop | drop | 2.0 N |
| stock, mu 1.5 | held | held | held | **drop** | drop | 2.0 N |
| kp x10 (bias -1000), mu 1.0 | held | held | held | held | held | 19.8 N |
| kp x30 (bias -3000), mu 1.0 | held | held | held | held | held | 58 N |

The stock failure threshold matches the lead's report (drops above about 0.25 kg). Limits of this test: a straight lift with no arm dynamics, one cube size, one seed per cell (the sim is deterministic), no sideways acceleration. The friction bound m < mu N_total / g gives 0.20 kg at mu 1.0 and 0.31 kg at mu 1.5 for N_total = 2 N, consistent with the table.

## Fixes, in the order I would try them

1. **Stiffen the gripper actuator (fix the cause).** Set `biasprm="0 -K -10*K/100"` with K = 1000 N/m (x10), keep `gainprm` = 0.01568627 so ctrl 255 still means open at 0.04 m, and keep `forcerange` 100. At ctrl 0 the squeeze is K*q: 20 N for a 4 cm object, 40 N at fully open. The manual gives no peak; 70 N is the top of the continuous range. Stay at or below about 70 N to match hardware; K of 1000 to 3000 matches 20 to 60 N. Raise kd with K (10 per 100 here) so the finger does not ring. Edit through an override in manip's own file, not in `sim/menagerie`. Alternative with no model edit: build the model with `mujoco.MjSpec` and set `actuator_biasprm[a,1]` after compiling, as the sweep script does.
2. **Friction.** Object friction 1.5 and pad friction raise the limit linearly (stock table: 0.1 to 0.25 kg). MuJoCo uses the max of the two geoms' coefficients, so raise the object or the finger geoms. Cheap, but it lies about the object when the real one is slippery; do it only after step 1 as margin.
3. **Condim.** Default condim 3 (one tangent plane) is enough to hold against weight. condim 4 or 6 adds torsional and rolling friction, which matters for a lifted object that rotates around the finger axis. From my memory of the MuJoCo docs (condim 1 frictionless, 3 regular, 4 torsional, 6 rolling; page not opened, unverified); not needed for the cube. Costs speed. Not tested here.
4. **Squeeze before lift and slow lift.** Close, wait until finger velocity is 0 (0.3 to 0.6 s), then lift with a smooth ramp. The sweep closes for 1.3 s and lifts over 1.2 s. Fast lift adds m*a to the load. With N_total = 2 N and mu 1.0 the limit is 2 / (g + a) kg: 0.20 kg at rest and 0.16 kg at a = 3 m/s^2 (arithmetic, not measured).
5. **Contact softness.** Default solref 0.02 1 is fine; the `mjx_*` pads use 0.01 for stiffer contact. If the object creeps while held, shorten timestep (0.002 default in hand.xml, option `implicitfast`) or raise `impratio` (from memory of the MuJoCo docs that it makes friction cones harder; unverified). Elliptic cones (`cone=elliptic`) vs pyramidal: I did not check the scene defaults; not tested here.
6. **Impedance and arm compliance.** The arm actuators are stiff position servos (kp 2000 to 4500) with small forcerange on wrist joints (12 Nm). For objects above 1 kg check wrist joints 5 to 7 are not at forcerange while holding; if so the load moves, which looks like a slip. The hand payload spec is 3 kg (unverified third party), so objects of 2 kg like `lift_box.json` need a two-handed or a bimanual approach or a bigger gripper, not just kp.
7. **Pre-grasp squeeze, finger width.** Grasp across the short dimension; at ctrl 0 the squeeze scales with q, so a 4 cm object gets half of what an 8 cm object gets at the same kp. Closing onto narrow objects is the worst case for stock gains.

## Isaac Sim and Isaac Lab

- Isaac Lab Franka config, `isaaclab_assets/robots/franka.py`: `FRANKA_PANDA_CFG` gripper actuator `panda_hand` has `effort_limit=200` and the drive stiffness and damping come from the USD (`stiffness=None, damping=None`, USD `Robots/FrankaEmika/franka_panda.usda`, variants physx and primitives colliders). The `LEGACY` config (`Legacy/panda_instanceable.usd`) sets `effort_limit=200, stiffness=2e3, damping=1e2`. So the same trap exists in principle: grip force is stiffness x position error, bounded by the effort limit, here 200 N per finger joint. With stiffness 2e3 N/m and the target at 0, a 4 cm cube gives 2e3 x 0.02 = 40 N per finger, about 40x the Menagerie stock value. I did not run Isaac and could not open the USD, so the USD drive gains of the non-legacy asset are **unverified**.
- Friction in PhysX is set by the physics material on both finger and object (static and dynamic coefficients, combine mode default average, unlike MuJoCo's max). Community fixes for slipping Franka grasps in Isaac Sim: friction to 1.0 on both sides plus solver position and velocity iteration counts of 16 each (NVIDIA developer forum threads "Stable grasping in Isaac Sim" and "Object Falling During Manipulation", titles from a search, pages not opened: **unverified details**); reduce physics timestep if the cube slips on fast lifts; one user found the grasp breaks again for a slightly different mass, which fits a force limited gripper. NVIDIA staff suggest OmniPVD for contact debugging.
- Hardware spec to match: see "Real hand versus the models" below (verified from the Franka manual).

## Literature

I found no paper that reports the Menagerie gripper gain issue directly. Related sources that I only saw as search results and did not open: RoboCasa, robosuite and ManiSkill all replace the Panda gripper with their own controllers, which hides it. Treat the repo evidence above as the primary source. If manip wants a published reference for the claim, the Franka datasheet numbers above plus the measured sweep are enough.

## Real hand versus the models (added 2026-12-08)

**Franka's own number.** Product Manual Franka Hand, R50010 v1.2 (January 2025), chapter 5.1 Mechanical Data, page 11 of the PDF (https://franka.de/hubfs/Product%20Manual%20Franka%20Hand_R50010_1.2_EN.pdf), text extracted from the PDF itself: "Grasping (continuous) force adjustable [N] 30-70", travel range 80 mm, travel speed 50 mm/s per finger, weight 730 g. The manual has no row for a peak or maximum force (searched the whole text for "maximum", "peak", "140"). The FR3 datasheet (R02212 v2.6, https://franka.de/hubfs/Datasheet%20Franka%20Research%203_R02212_2.6_EN_July%202026.pdf) covers only the arm (rated payload 3 kg for the arm) and does not list the hand. The FR3 uses the same Franka Hand.

**The 140 N peak is not Franka's.** It comes only from a GlobalSpec listing of the older Franka Emika datasheet (search snippet: "continuous force: 70 N, Maximum force: 140 N, Travel 80 mm, Weight 0,7 kg"; page returned 403 when I tried to open it, so **unverified**). Treat 140 N as a possible short-burst figure, not a spec to design to. libfranka's `grasp()` takes a force in N and its docs state no maximum (pylibfranka gripper API page). The manual does not say whether 70 N is the sum over both fingers or per finger. Parallel grippers normally quote total grasp force; I assume total, **unverified**.

**Comparison** (squeeze = sum of both finger normal forces; the tendon force equals the total squeeze: my sweep at kp 1000 and q = 0.02 gave 19.9 N measured against 1000 x 0.02 = 20 N, and kp 3000 gave 58 N against 60 N, `scripts/grasp_sweep_output.txt`):

| Model | Setting | Squeeze on a 4 cm object | Fully open (q = 0.04) | Against 30 to 70 N continuous |
|---|---|---|---|---|
| Real Franka Hand | adjustable | 30 to 70 N | 30 to 70 N | reference |
| Menagerie stock | kp 100, forcerange 100 | 2 N | 4 N | 15 to 35 times too weak |
| manip fix | kp 4000, forcerange 100 | 80 N (4000 x 0.02), capped at 100 N | 100 N (cap; 4000 x 0.04 = 160 N) | 1.1 to 2.7 times above |

The "about 50 N" in the lead's note for manip's fix I could not find in the repo (no manip branch or file with kp 4000 exists on the mini, so I could not read their object width). By the formula 50 N is what kp 4000 gives at q = 0.0125, an object about 2.5 cm wide; on the 4 cm cube it should be about 80 N. Check against their measured contact force.

**Is kp 4000 physically realistic?** Only just, and not for a continuous grasp.
- 50 N sits inside the real 30 to 70 N range, so for a narrow object it is realistic.
- On a 4 cm object kp 4000 asks for about 80 N and up to 100 N on wide ones. That is above the 70 N continuous limit and inside the unverified 140 N peak. The real hand would not hold it continuously.
- Stiffness is the second problem: a real hand regulates force with a current loop, so squeeze does not depend on how far the target lies behind the object. kp 4000 makes the squeeze scale with object width (about 2x between 2.5 and 5 cm), where the hardware would give a flat 30 to 70 N. A fixed-force model (`forcerange` clamp with a very stiff kp and the target just past closed, or a `motor` actuator with ctrl in N) matches the hand better.
- Practical choice: kp 1500 to 2500 keeps a 4 cm object at 30 to 50 N total (1500 x 0.02 = 30 N, 2500 x 0.02 = 50 N) and stays inside the continuous range for widths up to 8 cm (2500 x 0.04 = 100 N is the cap, so also set `forcerange` to 70 to enforce it). Setting `forcerange="-70 70"` with kp 4000 is the one-line way to keep manip's fix and stay at the hardware continuous limit. Neither was run; arithmetic from the Menagerie bias formula only.
- Payload consequence: with the formula used above (m < mu N_total / g), 70 N at mu 1.0 holds about 7 kg, well above the 3 kg arm rating. On the real hand the arm payload, not grip force, is the limit for heavy objects.

## Draft card

`docs/research/scout/cards/panda-gripper-kp-payload.json`. One variable: gripper bias kp x10. Baseline: stock holds 0.1 kg and drops 0.25 kg at mu 1.0 in the sweep. Needs manip to run it on its own task (`pick_place_cube` with heavier cube masses) with a sealed scorer.

## Unverified

- Isaac USD drive gains for the non-legacy Franka asset.
- Whether the 140 N peak exists: only a third-party listing says so (see below).
- Forum threads for Isaac (titles only).
- Whether manip's own scene overrides `actuator8`.

## Addendum 2026-12-08: what manip's tasks actually use, and the Isaac config re-read

- No override of the Panda gripper gains anywhere in manip's code. `grep -rn "bias\|gainprm\|actuator\|friction" sim/manip sim/vla_sim.py` finds no actuator change; `sim/vla_sim.py` loads stock `menagerie/franka_emika_panda/scene.xml` and sets `ctrl[7]` to 255 or 0. So the stock 2 N squeeze applies.
- `sim/manip/tasks/pick_place_cube.json`: cube 0.1 kg, friction 1.0. That is the edge of the sweep above (stock model at mu 1.0 holds 0.1 kg, drops 0.25 kg), which fits the 20 of 20 in manip's first run. There is no margin: a heavier or slicker cube would drop. The cube is 0.05 m wide in the task file, inside the 0.08 m opening.
- `sim/manip/tasks/lift_box.json` uses robot `ur20_suction`, a 2.0 kg box of 0.30 x 0.20 x 0.15 m. A Panda hand (0.08 m opening) could not grasp it at all, so my earlier line "2 kg `lift_box` needs more than gripper gain" does not apply: that task is a suction tool and the gripper card does not cover it. Suction capacity was not checked.
- Isaac Lab `franka.py` re-read through a page summarizer (fetch of the raw file, quotes unverified verbatim): `panda_hand` is an `ImplicitActuatorCfg` on `panda_finger_joint1` only, effort limit 200, stiffness and damping `None` (taken from the USD); `panda_finger2_passive` has stiffness 0 and damping 0 and follows through an authored mimic constraint. `FRANKA_PANDA_HIGH_PD_CFG` changes only the arm (stiffness 400, damping 80), not the hand. The USD drive gains are still unread.

## Addendum 2: Isaac Lab Franka USD finger drive gains read (2026-12-08)

Read from the asset files themselves, not a summarizer. `franka.py` on Isaac Lab main (raw GitHub): `FRANKA_PANDA_CFG` sets `panda_hand` stiffness and damping to `None`, so the USD values apply. The USD is `Robots/FrankaEmika/franka_panda.usda` in Isaac Sim asset release 6.2 (`dcb18d6mfegct.cloudfront.net/Assets/Isaac/6.2/Isaac/IsaacLab/Robots/FrankaEmika/`; the same path is a 404 under 5.0 and 5.1). It is a MuJoCo-converted asset (header "MuJoCo USD Converter v0.2.0"). In `payloads/Physics/physics.usda`, `panda_finger_joint1` (prismatic, limits 0 to 0.04 m) has `drive:linear:physics:stiffness = 350`, `damping = 10`, `maxForce = 200`; the PhysX payload adds only armature 0.1 on both finger joints.

Reading: the squeeze on a grasped object is stiffness x (distance from the target to the finger position). With a closed target (0) on a 4 cm cube (finger at 0.02 m) that is 350 x 0.02 = 7 N on the driven finger, inside the 200 N cap. That is about 3.5 times the stock Menagerie MuJoCo squeeze (2 N total) and 5 to 10 times below the real hand's 30 to 70 N. Caveats: this is arithmetic, not a measured contact force; the mimic constraint on finger 2 may change how the force splits; and the target the task commands (fully closed or a width) decides the number. Isaac tasks that use the stock config will therefore also be weak on heavy payloads, so a payload sweep should be rerun there before payload results are trusted.

Remaining unverified: measured Isaac contact force, and the legacy asset's 2e3 stiffness only from `franka.py` (its own USD not read).

## Addendum 3: Franka Hand manual fetch attempt (2026-12-08)

Tried to close the 70 N continuous and 140 N peak figures against the official manual (Franka Hand R50010 v1.2 EN, `https://franka.de/hubfs/Product%20Manual%20Franka%20Hand_R50010_1.2_EN.pdf`, also listed: v1.0 at `download.franka.de/documents/220010_Product%20Manual%20Franka%20Hand_1.0_EN.pdf`). The fetcher returned the PDF as compressed binary with no readable text, and the mini has no PDF tool (no pdftotext, pypdf, mutool); a stdlib zlib pass found 138 streams but the text uses glyph-ID fonts, so it cannot be decoded without the font maps. Result: 70 N and 140 N stay unverified (GlobalSpec listing only; a search summary also gave weight 730 g from the franka.de product page, consistent with 0.7 kg). Total versus per finger is still unknown. Closing it takes a browser or `pdftotext` on the laptop (`brew install poppler`), then grep "force" in the technical data table.

## Addendum 4: manual and datasheet read with macOS PDFKit (2026-12-08)

The earlier "no PDF tool" blocker is gone: a 3-line Swift script (`import PDFKit; print(PDFDocument(url:)!.string!)`, compiled with `swiftc`) extracts text from both PDFs on the Mac. Results:
- Franka Hand manual R50010 v1.2 EN, chapter 5.1 (extracted line 234): "Grasping (continuous) force adjustable [N] 30-70", travel 80 mm, 50 mm/s per finger. No peak row anywhere in the 36 pages (grep "force", "140"). Section 11 says the "up" key makes the Hand "grasp with its holding force". It does not say total or per finger.
- Older Panda datasheet (https://www.generationrobots.com/media/panda-franka-emika-datasheet.pdf, Hand block): "continuous force: 70 N, maximum force: 140 N, travel 80 mm (50 mm/s per finger), weight ~ 0.7 kg". So 140 N is a real figure from Franka Emika's old datasheet, now verified at the source, but it is absent from the current manual. "Per finger" appears only on the speed.
Still unverified: total versus per finger. Treat 30 to 70 N as the design range and 140 N as an old-datasheet burst figure.

## Addendum 5: total versus per finger, libfranka header (2026-12-08)

Checked `include/franka/gripper.h` on libfranka main (raw GitHub): `grasp(width, speed, force, ...)` documents `force` only as "Grasping force in [N]". `gripper_state.h` has no force field. So neither the manual (30 to 70 N continuous) nor libfranka says whether the figure is total or per finger; it stays unverified. A reading of "total squeeze" is the cautious one for our model (kp 4000 asks about 80 N total, so it is above 70 if total and below if per finger). A force-controlled pull test on hardware, or Franka support, is the only way to close it.

## Addendum 6: a force-gauge measurement says the commanded force is the force at the pads (2026-12-08)

Source: arXiv 2602.10013 (TF-Gripper paper), HTML version, section "Comparison with the Franka Hand at high forces". They command 32 N and 35 N on a Franka Hand and "measure the fingertip force with the same force gauge, with 10 repetitions per setting (Table V)"; the Franka Hand reads "about 1 N below the command". They also state the Hand "cannot apply forces below 30 N", citing Franka's spec. The gauge sits between the pads, so it reads what the object feels, the squeeze each pad applies to it (equal and opposite). So the commanded 30 to 70 N is the squeeze on the object, not a sum to be halved. Not read: Table V values themselves (I read the sentence only), and the paper does not say which gauge or whether one finger or both were instrumented, so this is strong but not conclusive.

Effect on the Menagerie comparison: the stock model squeezes about 2 N on the object against a real 30 N minimum. Friction payload is then roughly 2 x mu x N / g, so compare squeeze with squeeze. manip's kp 4000 gives about 80 N, above the 70 N continuous rating; kp 2500 to 3000 stays under it (Addendum 5).
