# Alternatives worth testing, per component (running list)

Owner: rnd. Started 2026-12-08, measured rows added the same day; updated whenever a card closes or a new method turns up. Every `method` card names at least one row from its component here and runs it head to head (README rule, 2026-12-08).

Columns: **ours** marks the current pick. **License** class per `license_audit_2026-12.md` and D44 (OK = Apache, MIT or BSD; Custom = allowed in our sims under D44; NC = internal only; none = no LICENSE file, internal only). **Cost** is the cheapest honest test on our compute (CHTC GPU, Mac mini CPU): S = one probe of at most 15 GPU minutes or 20 rollouts, M = a few GPU hours, L = a day or more. **Published** is the source's own number on its own benchmark unless marked "ours"; "U" = unverified. **Card** names the rnd card that tests it, or the division it is handed to.

## Collider (what bodies touch)

| Method | License | Cost | Published / ours | Card or status |
|---|---|---|---|---|
| **ours v0:** PatchMatch depth, Open3D 0.19 TSDF at 2 cm, `fill_cracks.py` | OK (COLMAP BSD, Open3D MIT) | | ours: within 5 cm of laser 0.88, no surface on 0.30 of pixels before fill | recon R1 |
| PatchMatch mesh (COLMAP fusion + mesher) | OK | S | ours: F1 0.56 at 5 cm on delivery_area (critic note) | reference |
| Prior-filled TSDF (MoGe-2 where PatchMatch is empty) | OK (MIT) | M | none yet | recon R4 |
| Same with DA3 Metric-Large as the prior | OK (Apache) | S | DA3 paper reports gains over VGGT, mostly for the NC Giant model (U); as a 2DGS prior it emptied parts of the scene (card 12) | low priority after card 12 |
| nvblox TSDF instead of Open3D TSDF (NVIDIA NuRec's mesh step) | OK (Apache, verified) | S | none on ETH3D | candidate card for recon |
| gsplat 2DGS median depth + TSDF, reset off, 7k steps | OK (Apache) | S | ours: F1 0.119 at 5 cm (floaters), card 02 | rnd D3 baseline |
| same + MoGe-2 depth and normal prior losses | OK (MIT) | S | ours: F1 0.369 at 5 cm, PSNR 22.00, LPIPS 0.282, card 03 | handed to recon as a splat loss; full run card 10 |
| same + DA3 Metric-Large depth prior | OK (Apache) | S | ours: F1 0.354 at 5 cm, PSNR 18.19 (holes in 2 of 6 held-out views), card 12 | dropped: MoGe-2 stays |
| card 03 depth, filtered before fusion (multi-view consistency; grazing and edges) | OK | S | ours: F1 0.320 and 0.361 against plain 0.369, card 13; accuracy unchanged, the error is in the trained surface | dropped |
| same + multi-view geometric consistency loss (PGSR Eqs. 7-10, own code from the paper) | OK | S | ours: F1 0.355, PSNR 21.19 against card 03's 0.369 and 22.00; depths agree across views but geometry does not improve, card 14 | dropped |
| same + multi-view photometric NCC loss (PGSR Eq. 11, own code from the paper) | OK | S | ours: F1 0.587 at 5 cm (0.435 at 2 cm) against card 03's 0.369, PSNR 19.93 from holes (covered pixels 21.85), card 15 | dropped by its PSNR guard; fixed in card 16 |
| **ours (D3 splat):** same, photometric term on a render with opacities detached | OK | S | ours: F1 0.583 at 5 cm, PSNR 21.71, coverage 1.0; splat within 5 cm of the laser 0.523 (recon's 3DGRUT 0.087), card 16 | kept, handed to recon |
| GS2Mesh (stereo pairs rendered from the splat, stereo net, TSDF) | own code Apache, needs Inria 3DGS: NC | M | ECCV 2024 (numbers not re-read) | internal only |
| Geometry-Grounded GS | NC (Inria) | M | T&T F1 0.60 vs PGSR 0.52, GOF 0.46, 2DGS 0.30 | internal upper bound, one run |
| PGSR, plus monocular depth (ReVeal's PGSR-D) | NC | M | T&T F1 0.52; ReVeal: best real-to-sim agreement (no number on abstract) | internal only |

## Splat (what cameras see)

| Method | License | Cost | Published / ours | Card or status |
|---|---|---|---|---|
| **ours:** 3DGRUT 3DGUT MCMC, NuRec USDZ in Isaac Sim | OK (Apache) | | ours: PSNR 23.0, SSIM 0.89, LPIPS 0.36 (render.py, delivery_area 6 held-out) | recon R2, R5 |
| vid2scene trainer | (see 10-31 report) | | ours: LPIPS 0.32 (compare_eval.py, not comparable to 0.36 until R2) | recon R2 re-score |
| gsplat 3DGS with MCMC densification | OK | S | gsplat eval page, Mip-NeRF 360 | candidate head to head for R5 |
| gsplat 2DGS | OK | S | Mip-NeRF 360 timing only | rnd D3 (looks are the second bar: PSNR within 1 dB of 3DGRUT) |
| DN-Splatter (depth and normal priors on splatfacto) | OK (Apache) | M | MuSHRoom, ScanNet++ F1 (not re-read) | its losses ported into D3 card 03 |
| Triangle Splatting | mixed Apache + Inria in one repo: treat as NC | M | Mip-NeRF 360 | not now |

## Poses and scale

| Method | License | Cost | Published / ours | Card or status |
|---|---|---|---|---|
| **ours:** given poses, else COLMAP `global_mapper` | OK (BSD-3) | | ours: handheld geometry F1 0.38 and 0.54 vs tripod DSLR 0.78 and 0.88 (splat report) | recon R3 |
| MapAnything (`map-anything-apache`), images only | OK (Apache, verified) | S | ours: centre error 0.409 m, scale error 0.40 on the ETH3D rig, card 04 | dropped |
| MapAnything with known intrinsics | OK | S | ours: centre error 0.194 m, rotation 1.2 degrees, scale error still 0.39, card 11 | relative path only; scale from a marker |
| DA3 Base or Metric-Large (any-view poses and rays) | OK | S | +44.3% pose accuracy over VGGT, likely the NC Giant (U) | next D4 head to head |
| VGGT-1B-Commercial | Custom (gated) | S | Co3D AUC@30 90.37 (README) | after D4 if MapAnything misses |
| GLOMAP | OK | S | | recon uses COLMAP's global mapper already |
| MASt3R, VGGT-Omega, Pi3 weights | NC | | | internal only |

## VLA

Published numbers are LIBERO Spatial / Object / Goal / Long unless noted (sources in `benchmarks_2026-12-08.md`).

| Method | License | Cost | Published | Card or status |
|---|---|---|---|---|
| **ours first:** pi0.5 (openpi `pi05_libero`, `pi05_droid`) | Custom (Gemma, D44) | S | 98.8 / 98.2 / 98.0 / 92.4, avg 96.85 | manip M2 (85fb13c) |
| SmolVLA (`lerobot/smolvla_libero`) | OK | S | paper model 90 / 96 / 92 / 71, avg 87.3; ours: 20 of 20 on Spatial tasks 0 and 1, 2.03 GB peak, card 05 | handed to manip (fallback VLA) |
| GR00T N1.7 (`-LIBERO`, `-DROID`) | Custom (NVIDIA Open Model, D44) | S | LIBERO 195, 197, 195, 189 of 200; RoboLab DROID 412 of 4800 | candidate card for manip |
| OpenVLA-OFT | Custom (Llama 2, D44) | S | 97.6 / 98.4 / 97.9 / 94.5, avg 97.1 (A100) | manip third |
| Octo 1.5 | OK | S | v1.0 fine-tuned 78.9 / 85.7 / 84.6 / 51.1 | low priority (old JAX pin) |
| X-VLA | OK (Apache) | S | LIBERO (not re-read) | watch |
| GR00T N1, N1.5, N1.6 | NC | | RoboCasa365 N1.6 51.1 / 9.4 / 1.7 | internal only |

## Scripted control (no model in the loop)

| Method | License | Cost | Published / ours | Card or status |
|---|---|---|---|---|
| **ours:** `sim/vla_sim.py` Panda skills in MuJoCo | ours | | ours: T1 20 of 20 on a bare table (manip M1) | manip |
| Isaac Sim stock pick-and-place controller (RMPflow) | Isaac Sim source Apache, Kit assets NVIDIA (D44) | S | none | manip M3 |
| mink (differential IK for MuJoCo) | OK (Apache, verified) | S | none | candidate head to head for T1 in the twin (clutter) |
| cuRobo (GPU collision-aware motion generation) | OK (Apache, verified today; it was NC earlier) | M | paper: motion generation tens of times faster than CPU planners (U) | candidate when T1 moves into the cluttered twin |
| MPlib (ManiSkill's planner) | OK (MIT) | S | none | alternative to cuRobo on CPU |
| OMPL | OK (BSD-3) | M | | via MPlib or MoveIt |
| Pink (Pinocchio IK) | OK (Apache) | S | | alternative to mink |

## Multi-robot coordination (fleet division, D45)

| Method | License | Cost | Published / ours | Card or status |
|---|---|---|---|---|
| **ours today:** scripted fleet demos (`demos/fleet.py`, `navmap.py`) | ours | | | fleet |
| Reservation table on the occupancy grid + one shared locomotion policy per robot type (coordination doc, section F) | ours + Isaac policies | S | none | fleet baseline |
| Isaac Lab `DirectMARLEnv` with skrl MAPPO (`Isaac-Shadow-Handover-Direct`) | OK (Isaac Lab BSD-3, skrl MIT) | S to M | ours: 1 of 2 seeds reached 0.1 m in 4000 timesteps (3200), final 0.091 m, card 07 | slower than IPPO |
| Same task with skrl IPPO | OK | S | ours: 2 of 2 seeds reached 0.1 m (2000, 2160), final 0.022 m, card 07; reproduced exactly, card 08 | recommended to fleet; video card 09 |
| HARL (HAPPO, HATRPO) | OK (MIT) | M | SMAC, MAMuJoCo (paper) | not in Isaac Lab; later |
| on-policy MAPPO (the original) | OK (MIT) | M | MAPPO paper: SMAC, MPE, Hanabi | reference implementation |
| LLM task allocator (SMART-LLM pattern, LaMMA-P PDDL) | SMART-LLM and LaMMA-P: no license, copy the pattern only | S | AI2-THOR (papers) | candidate fleet card over the reservation-table baseline |
| RoCo (dialog negotiation) | OK (MIT) | S | MuJoCo RoCoBench | prompts only |
| CooHOI (AMP skill + MAPPO two-agent carry) | none: internal only | L (10 to 15 L40S h to retrain in Isaac Lab) | weights for Isaac Gym in our clone | internal video baseline |
| COLA (one G1 policy, leader and follower carrying) | OK (MIT), no weights | L | | later |
| Isaac Sim multi-robot Nav2 | NVIDIA tutorial + Nav2 Apache | S | | fleet baseline option |

## Cheap ones to hand out as cards (in order)

1. fleet: MAPPO vs IPPO on Isaac Lab handover (rnd probe, in preparation).
2. recon: nvblox TSDF vs Open3D TSDF on the same PatchMatch depth (S).
3. recon: DA3 Metric-Large vs MoGe-2 as the R4 prior (S). Lower after card 12: as a 2DGS prior DA3 lost coverage where MoGe-2 kept it.
4. manip: GR00T N1.7-LIBERO beside pi0.5 and SmolVLA on the same LIBERO sample (S).
5. manip: mink IK vs the current skill IK once T1 runs in the cluttered twin (S).
