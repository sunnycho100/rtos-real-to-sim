# Asks for Sunghwan, morning of 2026-12-08

1. **Mac mini rendering:** MuJoCo on macOS renders only through CGL, which needs a logged-in console session (the mini has none, and Mesa backends are rejected by the macOS wheel). Log in once at the mini's screen, or enable auto-login for its user; Robot-run videos no longer need it (they render on CHTC now), but closed-loop SmolVLA on LIBERO on the mini still does (about 1 h for 100-150 episodes there, otherwise CHTC).
2. **ECM staging:** ECM paused its staging cleanup (32 GB freed); it asks whether to put its Hugging Face write token on the shared CHTC account to finish the last 25 GB directly, or stream it through the laptop when idle.
3. **Old GitHub history:** the 124 commits pushed before 2026-12-08 were left as they are (teammates' authorship); grouping them needs a force push on the public repo.

4. **Two small deletions the safety check left for you:** the stray README copies in `~/jobs/rtos/inbox/*/done/` on the Mac mini, and the partial file `~/rtos-manip/states_20261208-01-t1-scripted-robustness` (no `.tar.gz`) on CHTC. Both are harmless.

5. **delivery_area floor needs a new capture (final, 10:50):** the twin fails the sealed physics check on one 0.39 m floor crack (everything else passes; the 8.9 m robot strip is clean). Recon ruled out every photo-based fix: the gap is as textured as the measured floor (ratio 0.96), but only 0.29 of it is seen by three or more training views, so the cause is viewing geometry; a MoGe-2 fill failed its controls. The fix is a capture that sees that floor. Should the walk-around capture move up (this scene or our own site)?

## For the record (no decision needed)
- AWS g6e.2xlarge (L40S, credits) has run since about 02:10 CST; I moved its auto-stop to 23:15 UTC for the recon and R&D splat queue. I will stop it when the lock queue empties; say if you want a lower daily cap.
- T1 v1's judge question ("inside the green target disc") is stricter than its sealed predicate (cube centre within 5 cm): a half-overhanging cube passes the predicate and can fail the judge. If a top-down end view still splits them, manip drafts a T1 v2 whose question matches the predicate; v1 stays sealed.

6. **CHTC from the laptop (evening):** the laptop network has blocked ssh to CHTC since about 15:20 CST. Connect the UW VPN or campus Wi-Fi, then `ssh chtc` once for Duo. Every CHTC result (recon, manip, fleet, R&D) waits on it.

7. **CHTC ap2002 is down (Dec 9 morning):** the UW VPN works, but ap2002 answers on neither 22 nor 443, from the laptop or the Mac mini; ap2001 answers but has no account for us. If it is still down later today, CHTC support (chtc@cs.wisc.edu) can say whether it is planned maintenance. AWS carries the GPU work meanwhile; its stop is 18:30 UTC.

8. **Floor recapture for the twin:** the delivery_area floor holes can't be fixed from ETH3D's photos (cards 11, 15, 16, 21, 22), so a physics-correct twin needs our own site captured to docs/capture_protocol.md: phone video plus a known length for scale, and ideally a laser or LiDAR floor reference. Which site, and who shoots it, is your call. Plan: docs/research/floor_recapture_plan.md (lands with recon's next merge): about 60 min on site (tape corners, 6 AprilTags, a phone video walk, an optional LiDAR pass if the phone is a Pro), then about 2 to 3 GPU hours, roughly $4 to 7, to a twin. Decide yes or no, which space, and whether the phone is a Pro.
