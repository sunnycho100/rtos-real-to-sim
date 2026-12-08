# MapAnything weight license (closes "weights' own card not read" for the Apache variant)

Date 2026-12-08. Raw files fetched with curl, not a summarizer.

- `facebook/map-anything-apache` raw README (`/raw/main/README.md`): front matter `license: apache-2.0`; body says "This is the Apache 2.0 variant of the model. Latest release on Jan 20th 2026." Hub API agrees: tag `license:apache-2.0`, not gated.
- `facebook/map-anything` (the default model) raw README: `license: cc-by-nc-4.0`. So the split is real and only the `-apache` repo is usable on the product path.
- `facebookresearch/map-anything` `LICENSE` on main (raw GitHub): Apache License 2.0 text (11,334 bytes), so the code is Apache-2.0.
- Paper appendix (already cited in `poses_feedforward.md`): the Apache variant is trained on 6 datasets against 13 for the CC BY-NC one, and loses some accuracy; its numbers are only in Figure S.2.

Not checked: whether the 6 training datasets themselves allow commercial use (the card does not say). Treat the weight license as clean by the card, the data chain as unverified.

Use: card `mapanything-apache-eth3d-poses.json` may list the license as Apache-2.0 (weights and code). Any run must load `facebook/map-anything-apache`, never `facebook/map-anything`.
