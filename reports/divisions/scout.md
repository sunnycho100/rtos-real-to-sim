# scout report (Mac mini)

Newest first. Entries use `### <date> <title>`: what was found, sources, which division should act. Changes for rnd go under "## For rnd".

### 2026-12-08 RoboCasa365: published policy numbers and a draft card

Found: with 30k human demos, atomic success is Diffusion Policy 15.7, pi0 36.3, pi0.5 39.6, GR00T N1.5 43.0; composite-unseen is near zero for all (0.7 to 4.4), so only atomic tasks can separate methods. Zero-shot success rises from 29.6 with 5 kitchens to 44.7 with 2,500 (GR00T N1.5), so scene variety matters beyond demo count. Code is MIT, assets CC BY 4.0 (README read). Caveat: the arXiv PDF was too large to fetch, so all numbers come from a third-party summary and are unverified; a later paper lists pi0 differently. No RoboLab numbers read. Details: `docs/research/scout/robocasa365.md`. Draft card: `docs/research/scout/cards/pi05-robocasa365-atomic.json` (scorer and trial count left TODO).

Division to act: manip (pi0.5 atomic reference, about 4 GPU hours on CHTC), after someone reads the paper's table to confirm the numbers.

#### For rnd

Add a RoboCasa365 row to the VLA part of `alternatives.md` with the table above, marked unverified, license MIT code and CC BY 4.0 assets.

### 2026-12-08 Collider meshes from splats: published F1, vertex counts, licenses

Found: on Tanks and Temples mean F1, 2DGS 0.30, RaDe-GS 0.40, GOF 0.46, MILo 0.47 to 0.49, PGSR 0.52 and Geometry-Grounded GS 0.60, but all except 2DGS-class code are NC, and 2DGS, GOF and RaDe-GS emit 15 to 16 M vertices per scene against 4.4 to 6.9 M for MILo (MILo arXiv 2506.24096 Tables 1 and 2). Nobody publishes a permissive method above 0.30 that I could find. The practical open question is how far a collider can be decimated before floor holes or F1 move, which needs no GPU. Details, pitfalls, unverified items (header-less table extraction, MILo LICENSE.md): `docs/research/scout/collider_mesh_extraction.md`. Draft card: `docs/research/scout/cards/collider-decimation-floor.json` (baseline run and scorer left TODO).

Division to act: recon (decimation sweep on an existing twin, runs on the mini).

#### For rnd

Add the F1 and vertex-count columns above to the collider row of `alternatives.md`, license NC for everything but 2DGS-style gsplat and nvblox.

### 2026-12-08 VLAs on LIBERO: published numbers

Found: on LIBERO average success, pi0.5 finetuned 96.85 (openpi README), OpenVLA-OFT 97.1, pi0 3.3B 86.0, SmolVLA 0.45B 87.3 and 2.25B 88.75 (no robot pretraining), OpenVLA 7B 76.5, Diffusion Policy 72.4 (SmolVLA paper arXiv 2506.01844 Table 2). On Long, pi0.5 reaches 92.4 against SmolVLA 0.45B at 71. Openpi code and SmolVLA are Apache-2.0 (verified); weight licenses for pi05_libero and OpenVLA-OFT are unverified. No RoboCasa365 or RoboLab numbers read. Details, pitfalls and costs: `docs/research/scout/vla_libero.md`. Draft card: `docs/research/scout/cards/pi05-vs-smolvla-libero-spatial.json` (scorer and trial count left TODO).

Division to act: manip (pi0.5 reference run, about 2 GPU hours on CHTC) and minilab (SmolVLA on the mini, to compare against the 87.3).

#### For rnd

Add a VLA row to `alternatives.md` with the table in `vla_libero.md`, license column as above.

### 2026-12-08 Feed-forward pose estimators on ETH3D

Found: on ETH3D pose AUC30 the DA3 paper (arXiv 2511.10647 Table 2) gives VGGT 80.8, MapAnything 77.4, DA3-Base 74.6, DA3-Large 86.9 and DA3-Giant 91.2, but the best two are NC. No published number exists for the Apache MapAnything checkpoint on ETH3D (its paper shows it only in a figure), and the two papers rank MapAnything and VGGT oppositely by protocol. No Tanks and Temples pose numbers found (unverified). Details: `docs/research/scout/poses_feedforward.md`. Draft card: `docs/research/scout/cards/mapanything-apache-eth3d-poses.json` (scorer and split left TODO).

Division to act: recon. A 30 minute CHTC run settles whether the Apache checkpoint is the product-path pose initialiser.

#### For rnd

Add the table above to the poses row of `alternatives.md`, with the license column (DA3 Large and Giant NC; MapAnything Apache checkpoint only).

### 2026-12-08 Multi-robot benchmarks with published numbers

Found: RoboFactory (ManiSkill3, MIT, 11 tasks, 1 to 4 arms) publishes Diffusion Policy success that falls with team size: 150-demo averages 49, 27.5, 20.5, 10 for 1, 2, 3, 4 agents (arXiv 2503.16408 Table 2). League of Robot Runners (MIT, MAPF throughput) gives PIBT and WPPL baselines on a 140x500 warehouse with 8000 agents (arXiv 2404.16162 Table 3). MAPush has no license and needs Isaac Gym; VMAS is GPL-3.0. Details, caveats and unverified items: `docs/research/scout/multirobot_benchmarks.md`. Draft card: `docs/research/scout/cards/robofactory-team-size.json` (scorer and trial count left TODO).

Division to act: fleet. Use RoboFactory's agent-count axis for F3 and PIBT as the planner alternative on the warehouse scenario.

#### For rnd

Add RoboFactory (MIT, ManiSkill3) and LoRR / MAPF-LRR2023 (MIT) as multi-robot entries in `alternatives.md`. Note `docs/research/alternatives.md` does not exist yet in this checkout.
