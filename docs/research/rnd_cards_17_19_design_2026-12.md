# rnd cards 17 to 19: design notes (2026-12-08, before any run)

State at writing: card 10 (30000-step arms, CHTC 9321523 prior and 9321524 no-prior) not finished or not relayed; the mini cannot reach CHTC until Remote Login is on at the laptop; AWS `~/LOCK` held by recon. Card files are locked only once card 10's numbers exist, because card 17's baseline is card 10's prior arm.

## Card 17: card 16's term at 30000 steps
- One variable against card 10 prior arm: `--mv_photo_loss --mv_photo_detach_opacity` (lambda 0.15, 8192 samples, start 2000).
- Run: `d3_docker.sh run` on AWS under `~/LOCK`, smoke `STEPS=100 ... --mv_start_iter 50` first. About 70 min.
- Report: f1_5cm against 0.24 and 0.43, f1_2cm, coverage, then `splatlaser` offset (`splat_within_5cm_laser`, with the checkpoint path `ckpt_29999.pt`).
- Prediction rule: gain at 7k was 0.583 against 0.369 (card 03). At 30k the baseline rises (card 10 sets it), so predict the gain shrinks: predicted f1_5cm = card 10 prior + 0.08 (low +0.02, high +0.15), set when the card is locked.

## Card 18: the 2 cm gap (one variable, 7k, against card 16)
Card 16: 0.583 at 5 cm, 0.397 at 2 cm; SfM points reach 0.79 accuracy at 2 cm. Three structurally different fixes:
1. Photometric term at full resolution (training images are data_factor 3): needs the full-size JPEGs and a second gray stack; cost is memory and time.
2. A second NCC patch scale (small patch for fine alignment, large for robustness): code change in `mv_geo.py` only.
3. More neighbours per step (2 or 3 views, averaged NCC): no new data, about 1.5x step time.
Pick 2 first: cheapest, no data change, tests whether patch size limits the 2 cm accuracy. Predicted f1_2cm 0.45 (0.40 to 0.50), f1_5cm within 0.02 of card 16. Drop if f1_2cm gains under 0.03.

## Card 19: second scene
AWS holds only delivery_area (`~/rnd/data/eth3d`). Need one outdoor and one indoor ETH3D DSLR scene downloaded (recon is using courtyard, so take a different outdoor scene such as `facade` or `terrace`, and indoor `kicker` or `office`). Per scene: card 03 flags against card 16 flags at 7k, same scorer. Predicted: gain at 5 cm of at least 0.05 on both; a gain on one only means the term is scene specific and recon should be told.
