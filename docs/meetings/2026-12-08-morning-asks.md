# Asks for Sunghwan, morning of 2026-12-08

1. **Mac mini rendering:** MuJoCo on macOS renders only through CGL, which needs a logged-in console session (the mini has none, and Mesa backends are rejected by the macOS wheel). Log in once at the mini's screen, or enable auto-login for its user; Robot-run videos no longer need it (they render on CHTC now), but closed-loop SmolVLA on LIBERO on the mini still does (about 1 h for 100-150 episodes there, otherwise CHTC).
2. **ECM staging:** ECM paused its staging cleanup (32 GB freed); it asks whether to put its Hugging Face write token on the shared CHTC account to finish the last 25 GB directly, or stream it through the laptop when idle.
3. **Old GitHub history:** the 124 commits pushed before 2026-12-08 were left as they are (teammates' authorship); grouping them needs a force push on the public repo.

4. **Two small deletions the safety check left for you:** the stray README copies in `~/jobs/rtos/inbox/*/done/` on the Mac mini, and the partial file `~/rtos-manip/states_20261208-01-t1-scripted-robustness` (no `.tar.gz`) on CHTC. Both are harmless.

5. **delivery_area floor (updated 10:45):** the twin fails the sealed physics check on one 0.39 m floor crack (everything else passes; the 8.9 m robot strip is clean). The photos do see that floor (0.828 of the gap area in two or more views) but PatchMatch cannot match it (low texture). Recon's MoGe-2 fill was rejected by its own controls: it also filled 0.378 of hidden wall feet and kerbs against a 0.05 bar. Recon tries one matching method made for textureless planes next; if that fails, the fix is a capture of that floor. Should the walk-around capture move up? No decision needed tonight.

## For the record (no decision needed)
- AWS g6e.2xlarge (L40S, credits) has run since about 02:10 CST; I moved its auto-stop to 23:15 UTC for the recon and R&D splat queue. I will stop it when the lock queue empties; say if you want a lower daily cap.
- T1 v1's judge question ("inside the green target disc") is stricter than its sealed predicate (cube centre within 5 cm): a half-overhanging cube passes the predicate and can fail the judge. If a top-down end view still splits them, manip drafts a T1 v2 whose question matches the predicate; v1 stays sealed.
