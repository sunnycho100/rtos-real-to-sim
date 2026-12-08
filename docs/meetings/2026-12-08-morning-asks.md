# Asks for Sunghwan, morning of 2026-12-08

1. **Mac mini rendering:** MuJoCo on macOS renders only through CGL, which needs a logged-in console session (the mini has none, and Mesa backends are rejected by the macOS wheel). Log in once at the mini's screen, or enable auto-login for its user; minilab then renders its robot runs on the mini. Until then its states are rendered on CHTC by the lead.
2. **ECM staging:** ECM paused its staging cleanup (32 GB freed); it asks whether to put its Hugging Face write token on the shared CHTC account to finish the last 25 GB directly, or stream it through the laptop when idle.
3. **Old GitHub history:** the 124 commits pushed before 2026-12-08 were left as they are (teammates' authorship); grouping them needs a force push on the public repo.

## For the record (no decision needed)
- T1 v1's judge question ("inside the green target disc") is stricter than its sealed predicate (cube centre within 5 cm): a half-overhanging cube passes the predicate and can fail the judge. If a top-down end view still splits them, manip drafts a T1 v2 whose question matches the predicate; v1 stays sealed.
