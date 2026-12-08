# Gaussian splatting for robot real-to-sim: papers and code, 2025 to Dec 2026

Date: 2026-12-08. Goal: find work that improves our reconstruction of a target deployment site. Builds on `factory_reconstruction_2026-10-31.md` (datasets, first license table), the Life-OS "Real-to-Sim Scene Reconstruction Review", the unexecuted plan `docs/superpowers/plans/2026-11-26-shared-poses-and-depth-prior.md`, and the critics `critic_grut_result.md` and `critic_reconstruction.md`. Anything covered there (2DGS, PGSR, GOF, SuGaR, MILo licenses, VideoMimic, Vid2Sim, ACDC, datasets) is not repeated except where something changed.

**How licenses were checked.** Every license below marked **verified** was read from the repo's LICENSE file through the GitHub API today, and for model weights from the Hugging Face model card. "Top-level OK, NC inside" means the repo's own LICENSE is permissive but it vendors code under the Inria Gaussian-Splatting license (non-commercial), so it is **not usable commercially as shipped**. "No LICENSE" means all rights reserved: not usable commercially.

Legend: **OK** = Apache-2.0, MIT or BSD. **NC** = non-commercial. **Custom** = vendor license, read the terms.

## Short answer

Top 5 picks:

1. **PolaRiS** (Dec 2025). The closest published copy of our pipeline: short video scan, 2DGS splat for looks, TSDF mesh from the splat for collision, both in Isaac Sim, and four DROID VLAs (pi0, pi0-FAST, PaliGemma, pi0.5) scored against real rollouts with mean Pearson r of about 0.9 (worst environment 0.81). Copy its protocol and environment format. As shipped it is NC (vendors the Inria surfel rasterizer and uses official 2DGS), so swap in gsplat 2DGS.
2. **gsplat 2DGS with DN-Splatter-style depth and normal losses, fed by MoGe-2 or DA3METRIC-LARGE.** All Apache or MIT (verified). This is the critic's still-unrun "fair test" (surfels, geometry losses, median depth, TSDF) plus the depth prior from the 11-26 plan. DN-Splatter (Apache, verified) already implements the depth and normal losses, monocular-prior loading and TSDF mesh export on nerfstudio and gsplat, so we would port losses instead of patching 3DGRUT.
3. **MapAnything, Apache weights** (`facebook/map-anything-apache`, verified). The only feed-forward model with metric scale and a clean commercial license on both code and weights, and it exports COLMAP format. Use it on handheld video for poses and scale, then refine with COLMAP. VGGT-1B-Commercial is the second option (custom license that allows commercial use outside military, gated).
4. **HoloScene** (Oct 2025, Apache verified). Single video to an interactive scene graph with per-object geometry, appearance and physical properties, built on gsplat and Isaac Sim. The best permissive starting point for movable objects. Its pinned Isaac Sim 4.2 and its full dependency list are unverified.
5. **Geometry-Grounded Gaussian Splatting** (Jan 2026, HKUST). Best published splat geometry: Tanks and Temples mean F1 0.60 against PGSR 0.52, 2DGS 0.30. NC (Inria license, verified), so run it only once internally as the upper bound for how close a splat can get to our PatchMatch collider.

Also worth knowing: **nvblox** (Apache-2.0, verified) is the TSDF and mesh step in NVIDIA's own NuRec robotics pipeline and could replace Open3D TSDF for the collider. **ReVeal** (Sep 2026, no code) reports that the ordering of reconstruction fidelity across splat pipelines matches the ordering of real-to-sim policy agreement, and its best pipeline is PGSR plus monocular depth, which supports the 11-26 plan's depth prior.

## 1. Geometry-accurate splats usable as colliders

Our problems this section targets: splat depth about 54 cm behind real surfaces, splat geometry F1 0.07 and 0.16 at 2 and 5 cm, collider holes on about 30% of pixels.

| Work | Date | Idea | Our problem it hits | Code | License | 24 GB L4 | Public numbers |
|---|---|---|---|---|---|---|---|
| gsplat 2DGS (`simple_trainer_2dgs.py`) | lib, active Dec 2026 | Surfels, normal and distortion losses, median depth | Splat depth bias; the critic's fair test | github.com/nerfstudio-project/gsplat | **OK** Apache-2.0 (verified) | Yes: 3.7 GB on a 4090 (from the 10-31 doc) | Mip-NeRF 360 timing only |
| DN-Splatter, plus AGS-Mesh in the same repo | WACV 2025; AGS-Mesh 2411.19271 | Depth and normal priors (sensor or monocular: Omnidata, DSINE) with edge-aware depth loss; AGS-Mesh filters unreliable priors and uses octree meshing | Splat depth bias, textureless indoor floors, phone captures | github.com/maturk/dn-splatter | **OK** Apache-2.0 (verified). The standalone AGS-Mesh repo (XuqianRen/AGS_Mesh) is Inria **NC** (verified); per-file headers of the AGS-Mesh code inside dn-splatter unverified | Likely (nerfstudio splatfacto scale), unverified | Reports F1 on MuSHRoom and ScanNet++ (numbers not re-checked) |
| Geometry-Grounded Gaussian Splatting | 2601.17835, Jan 2026 | Gaussians treated as stochastic solids, peak-depth from RaDe-GS | Upper bound for splat geometry | github.com/HKUST-SAIL/Geometry-Grounded-Gaussian-Splatting (redirects to Gaussian-Splatting-with-Stochastic-Solids) | **NC** Inria (verified) | Unverified; T&T train 32 min on their GPU | T&T mean F1 **0.60** (PGSR 0.52, GOF 0.46, RaDe-GS 0.45, 2DGS 0.30); DTU 0.47 to 0.48 mm (PGSR 0.52) |
| GVGS | 2601.20331, Jan 2026 | Visibility modelled on Gaussians for multi-view consistency, block-wise calibrated monocular depth | Depth bias, MVS-like consistency | github.com/sumai-1998/GVGS | **No LICENSE** (verified) | Unverified | T&T mean F1 0.53 (search snippet, unverified) |
| Self-Constrained Priors | 2603.19682, Mar 2026 | Prior is a TSDF fused from depth maps, refined coarse to fine with the current render | Same idea as the 11-26 plan (shared TSDF target for splat and collider) | Unverified | Unverified | Unverified | Unverified |
| DepthGS | 2611.13628, Nov 2026 | Depth-guided GS with adaptive regularization | Depth bias | Unverified | Unverified | Unverified | Unverified |
| TopSDF | 2611.18708, Nov 2026 | SDF as Gaussian random field on tetrahedra, cleaner triangle meshes from 3DGS | Mesh quality from a splat | None listed | n/a | n/a | Mesh aspect ratio 0.37 to 0.49; T&T and ScanNet++ numbers not on the abstract |
| PlanarSplatting | CVPR 2025 | Planar primitives initialized from VGGT poses and depth plus Metric3D v2 normals, indoor | Flat floors and walls, holes on textureless floor | github.com/ant-research/PlanarSplatting | Top-level OK (Apache, verified), **NC inside**: submodule `diff-rect-rasterization` carries the Inria license (verified); also needs VGGT weights | Unverified | ScanNetV2, AirPlanes protocol |
| PlanarGS | 2510.23930 | Vision-language planar priors for indoor GS | Indoor planes | Not found | Unverified | Unverified | Unverified |
| Triangle Splatting (and +) | 2025, active Nov 2026 | Triangles as the primitive; a game-engine mode exports an `.off` mesh | One representation for render and collision | github.com/trianglesplatting/triangle-splatting | **Mixed**: LICENSE.md Apache plus LICENSE_GS.md Inria in the same repo (verified). Treat as NC until audited | Unverified | Mip-NeRF 360 rendering |
| GS2Mesh | ECCV 2024 | Render stereo pairs from the splat, run a stereo network, TSDF fuse | Collider from a splat without changing training | github.com/yanivw12/gs2mesh | Own code Apache (README), depends on Inria 3DGS lib (**NC**); no LICENSE file at root (verified) | Unverified | |
| GeoSVR | NeurIPS 2025 | Sparse voxels with geometry losses | Geometry | github.com/Fictionarry/GeoSVR | **NC** NVIDIA SVRaster license (verified) | | |
| 3DGRUT (our splat) | v2.0 Jun 2026 | Added PPISP (Jan 2026), NCore v4 (Mar 2026), Neural Harmonic Textures (Jun 2026), "fix surfel export" (Oct 2026 commit #277) | Still **no depth loss** in the README (checked today) | github.com/nv-tlabs/3dgrut | **OK** Apache-2.0 (verified) | Yes (in use) | |
| nvblox | active Oct 2026 | GPU TSDF and ESDF, mesh; NuRec's mesh step after FoundationStereo depth | Collider holes, if fed dense prior-filled depth | github.com/nvidia-isaac/nvblox | **OK** Apache-2.0 (verified) | Yes (built for Jetson) | |
| Depth priors | | MoGe-2 (`moge-2-vitl-normal`), Depth Anything 3 | Prior for both layers | microsoft/MoGe; ByteDance-Seed/Depth-Anything-3 | MoGe code and weights **OK** MIT (verified). DA3 code Apache; weights: **DA3METRIC-LARGE, DA3-BASE, DA3-SMALL Apache**, DA3-LARGE, DA3-GIANT, DA3NESTED **NC** (verified, README table) | Yes | |
| FoundationStereo | 2025 | Stereo depth used by NuRec | Only with a stereo rig | NVlabs/FoundationStereo | **NC** NVIDIA research license (verified) | | |

Takeaways:
- Every strong geometry splat released in 2026 is still Inria-licensed or unlicensed. The permissive path is unchanged: gsplat 2DGS plus our own priors, or DN-Splatter.
- The 2026 papers converge on what the 11-26 plan proposes: monocular or MVS depth fused into a TSDF and used as a target for the splat (Self-Constrained Priors, GVGS, ReVeal's PGSR-D).

## 2. Splats inside physics simulators (splat as the robot camera)

| Work | Date | Idea | Use for us | Code | License | 24 GB L4 | Numbers |
|---|---|---|---|---|---|---|---|
| **PolaRiS** | 2512.16881, Dec 2025 | 2 to 5 min scan with ChArUco for scale, 2DGS splat plus TSDF mesh from rasterized splat depth, objects from TRELLIS, Isaac Sim and Isaac Lab | Template for our hybrid and for VLA evaluation | github.com/arhanjain/PolaRiS | Top-level **MIT**, **NC inside**: vendors `diff-surfel-rasterization` with the Inria license (verified) and its guide uses official 2DGS (NC) | Eval plus policy server tested on a 3090 24 GB (README); build about 30 min on a 4090 | Mean Pearson r about 0.9 over 6 paired environments, worst 0.81; r 0.98 against RoboArena |
| Robot-Aligned 3DGS (PrecisionReach) | 2610.35626, Oct 2026 | Render wrist-camera views from a workspace splat along robot-aligned poses, fine-tune a VLA, no physics sim | Data generation from our splat | 001-wang.github.io/PrecisionReach-GS (no repo linked) | n/a | Unverified | pi0.5: 80.0% precise reaching with 1,500 generated trajectories vs 58.7% with 150 teleop demos |
| GASE | 2606.17520, Jun 2026 | Panoramic video, objects separated from background, background inpainted, both splatted and imported to a simulator | Movable objects plus clean background | "Code will be released" | n/a | | Policy gap under 10% vs real-data training; segmentation over 10% better than prior 3DGS methods |
| Agentic RSR | 2610.10479, Oct 2026 | An agent builds a metric MuJoCo scene from workspace video, then a policy | Fidelity metrics to copy | Promised, none yet | n/a | | 4-view depth MAE 0.081 m, Lab dE 8.0, SSIM 0.73; real success 80% of sim |
| ManiSplat | 2606.10645, Jun 2026 | Robot, objects and background as separate Gaussian nodes from egocentric robot video | Object-level splats | github.com/whhu7/ManiSplat-code | **OK** MIT (repo metadata, file not read) | Unverified | |
| real2sim-eval (soft bodies) | 2511.04665, ICRA 2026 | PhysTwin soft-body twins plus GS rendering for policy eval | Deformables only | github.com/kywind/real2sim-eval | Top-level **MIT** (verified), vendors `diff-gaussian-rasterization-w-depth` (Inria derivative, file license unverified) | Multi-GPU optional | "Strong correlation" on plush packing, rope routing, T-block push; numbers not on abstract or project page |
| GSWorld | 2510.20813 | GSDF format: Gaussian-on-mesh plus URDF, physics engine | Asset format idea | github.com/luccachiang/GSWorld | **No LICENSE** (verified) | | |
| RoboSimGS | 2510.10637 | 3DGS background, mesh primitives for objects, an MLLM infers physical properties and articulation | Objects with physics | github.com/Maxwell-Zhao/RoboSimGS | **No LICENSE** (verified) | | |
| Re3Sim | 2502.08645 (v4 Jul 2026) | 3DGS background in Isaac Sim, privileged-info demos | Same idea, manipulation | github.com/Sage-PhysicalAI/Re3Sim | **No LICENSE** (verified) | | Sim-only training, zero-shot real success above 58% |
| GaussGym | 2510.15352 | VGGT poses, NKSR mesh, gsplat rendering in Isaac Gym, legged | Humanoid locomotion from splats | github.com/escontra/gauss_gym | BSD-3 (legged_gym base, verified); needs Isaac Gym (NVIDIA proprietary) | | |
| VR-Robo | 2502.01536, RA-L 2025 | Splat plus mesh in Isaac Lab for legged navigation | Legged robots | github.com/zst1406217/VR-Robo | Top-level **MIT**; reconstruction code based on 3DGS, 2DGS, PGSR (all **NC**) | | |
| DISCOVERSE | 2507.21981 | 3DGS rendering on MuJoCo | MuJoCo route | github.com/TATP-233/DISCOVERSE | **MIT** (verified); optional Inria gaussian-splatting renderer | | |
| RL-GSBridge | ICRA 2025 | Mesh-based 3DGS for RL sim-to-real | | IRMV-Manipulation-Group/RL-GSBridge | **GPL-3.0** (copyleft) | | |
| SplatSim | 2024 | Per-link splats replace mesh rendering | | qureshinomaan/SplatSim | **No LICENSE** (verified) | | 86.25% average zero-shot success |
| Real2Render2Real | 2505.09601 | Phone object scan plus one human video, rendered robot demos, no dynamics | Data generation | uynitsuj/real2render2real | **MIT** (metadata); pipeline uses SuGaR meshes (NC dependency) | | |

Our current stack already does the core of this section: 3DGRUT ParticleField USDZ rendered by RTX cameras in Isaac Sim, PatchMatch mesh as the collider. PolaRiS shows the same split (splat for cameras, TSDF mesh for contact) is enough for VLA evaluation at r about 0.9.

## 3. Feed-forward or pose-free reconstruction from phone video

Our problem: handheld geometry F1 0.38 and 0.54 vs tripod DSLR 0.78 and 0.88; no metric scale from COLMAP.

| Model | Date | What it gives | Code license | Weights license | 24 GB L4 | Numbers |
|---|---|---|---|---|---|---|
| **MapAnything** | 2509.13414 | Metric poses, depth, intrinsics; optional inputs (intrinsics, poses, depth); `demo_colmap.py` writes COLMAP | **OK** Apache-2.0 (verified) | `facebook/map-anything-apache` **Apache** (verified); `facebook/map-anything` **NC** CC-BY-NC | Unverified for long videos | See paper |
| Depth Anything 3 | 2511.10647 | Any-view depth and rays, poses | **OK** Apache-2.0 (verified) | Small, Base, Metric-Large **Apache**; Large, Giant, Nested **NC** (verified) | Base and Small yes | +44.3% pose accuracy over VGGT on its own benchmark (that likely refers to Giant, NC) |
| VGGT | 2025 | Poses, depth, points | Custom VGGT License, commercial allowed except military (verified) | Only `VGGT-1B-Commercial` (gated, manual approval, verified); original checkpoint NC | Up to a few hundred frames, unverified | Co3D AUC@30 90.37 (commercial ckpt, README) |
| VGGT-Omega | 2605.15195, CVPR 2026 | Register attention, static and dynamic | **NC** FAIR Noncommercial (verified) | Gated (verified) | 200 frames 20.8 GB, 300 frames 28.3 GB (README) | 77% better camera accuracy on Sintel (project page) |
| VGGT-X | 2509.25191 | VGGT scaled to dense views for 3DGS init | **NC** CC BY-NC (verified) | | | |
| VGGT-SLAM 2.0 | 2601.19887, Jan 2026 | Real-time submap SLAM on VGGT | **OK** BSD-2 (verified) | Depends on a VGGT fork, SAM 3, Perception Encoder; commercial only if it runs on VGGT-1B-Commercial (unverified) | Real-time claim | |
| Pi3, Pi3X | 2025 to 2026 | Permutation-equivariant poses and points | **OK** BSD-3 (verified) | **NC** CC BY-NC (verified) | | |
| AnySplat | 2505.23716 | Feed-forward splat plus poses from unposed images | **OK** MIT (verified) | HF card MIT (verified); initialization provenance from VGGT unverified | Unverified | Quality vs per-scene optimization not checked |
| AMB3R, AMB3R-SLAM | CVPR 2026 | Metric feed-forward recon with a backend | amb3r: **No LICENSE**; amb3r-slam pipeline Apache (README) | Uses DA3 Nested Giant (NC) or VGGT-Omega (NC) | | |
| HunyuanWorld-Mirror | Oct 2025 | Any-prior feed-forward recon | **Custom** Tencent community license: excludes EU, UK and South Korea; extra license above 1M MAU (verified) | same | | |
| InstantSplat | 2024 | MASt3R init plus GS | LICENSE file Apache but depends on MASt3R (NC) and 3DGS | **NC in practice** | | |
| MASt3R, DUSt3R, MASt3R-SLAM, CUT3R, StreamVGGT, Fast3R | | | All **NC** (verified: CC BY-NC-SA or FAIR NC) | | | |
| 2026 long-sequence papers: GRF-Recon (2609.20012), MetricTrail (2611.07555), Xtream (2611.31757), HiP3R (2610.31635), ProManO (2611.34480, visual-inertial metric upgrade) | Sep to Nov 2026 | Over 1,000 frames, metric scale, drift control | Code unverified for all | | | GRF-Recon: LM over 1,000-frame sequences converges in about 10 s (search snippet) |
| GLOMAP, COLMAP global_mapper | | Our current SfM | BSD-3 (verified) | n/a | Yes | |

Takeaway: for a commercial tool the choice is MapAnything-apache, DA3 Base or Metric-Large, VGGT-1B-Commercial, or MoGe-2 for per-frame depth. None of these has been shown to beat COLMAP poses on dense handheld video; use them as initialization and scale, then bundle-adjust. ProManO is worth reading if we capture with phone IMU.

## 4. Object-level decomposition with physical properties

| Work | Date | Idea | Code | License | Notes |
|---|---|---|---|---|---|
| **HoloScene** | 2510.05560 | Single video to an interactive scene graph: object geometry, appearance, physical properties, hierarchy | github.com/xiahongchi/HoloScene | **OK** Apache-2.0 (verified) | Installs gsplat and Isaac Sim 4.2; other dependencies unverified |
| DRAWER | 2504.15278, CVPR 2025 | Video of a static indoor scene to a photoreal interactive environment with articulated parts, for game engines and robot sims | Repo not found | Unverified | Same group as HoloScene |
| ArtiTwinSplat | 2606.24628, Jun 2026 | Pre-change RGB-D scan plus post-change RGB-D video to an articulated 3DGS twin (joint type, axis, pivot, range) | Not found | Unverified | Needs RGB-D |
| GASE, ManiSplat, RoboSimGS | see section 2 | Object and background splats separated | | see section 2 | |
| SplArt | 2506.03594 | Articulation estimation and part-level GS | ripl/splart | **MIT** (metadata) | |
| ArtGS | 2025 | Articulated objects with GS | YuLiu-LY/ArtGS | **Apache-2.0** (verified) | Object scale |
| Articulate AnyMesh | 2502.02590 | VLM turns any mesh into an articulated asset | UMass-Embodied-AGI/Articulate-Anymesh | **No LICENSE** (verified) | |
| Digital cousins (ACDC) | CoRL 2024 | Matched cousins from an asset library | cremebrule/digital-cousins | **Apache-2.0** (verified) | Already in our review |
| SAM 3, SAM 3D Objects | Nov 2025 | Segmentation and single-image 3D objects | facebookresearch/sam3, sam-3d-objects | **Custom** SAM License: royalty-free grant including derivatives, no non-commercial clause in the grant (verified grant text); acceptable-use terms apply | Masks for splitting splats into objects |
| TRELLIS, TRELLIS.2 | | Image to 3D asset | microsoft/TRELLIS, TRELLIS.2 | **MIT** (verified) | PolaRiS uses TRELLIS for object meshes |
| Gaussian Grouping, SAGA | 2024 | Segment splats into objects | lkeab/gaussian-grouping, Jumpat/SegAnyGAussians | Apache-2.0 (verified), but both are built on Inria 3DGS code; vendored file licenses unverified | |
| LangSplat | 2024 | Language fields on splats | minghanqin/LangSplat | **NC** Inria (verified) | |
| PhysTwin | 2025 | Spring-mass twins of deformables from video | Jianghanxiao/PhysTwin | **MIT** (verified) | Deformables |

## 5. Benchmarks for real-to-sim fidelity and sim-to-real policy evaluation

| Benchmark | Date | What it measures | Code | Numbers |
|---|---|---|---|---|
| **PolaRiS** | 2512.16881 | Real vs splat-sim success for 4 VLAs over 6 environments, 20 real and 50 sim rollouts each; Hub for new environments | github.com/arhanjain/PolaRiS (NC inside, see above) | Pearson r about 0.9 mean, 0.81 worst; Ctrl-World MMRV 0.22 for comparison |
| **ReVeal** | 2609.23910, Sep 2026 | Reconstruction fidelity checks (NVMF, APGF) plus matched closed-loop policy eval; PGSR-D (PGSR plus monocular depth) vs 2DGS and PGSR | None | Fidelity ordering matches real-sim agreement ordering; no correlation number on the abstract |
| X2Real | 2609.27449, Sep 2026 | Calibrated Isaac Lab-Arena benchmark predicting real performance | None (Isaac Lab-Arena itself Apache-2.0, verified) | Linear correlation 0.84 |
| RobotArena Infinity | 2510.23571 | Demo videos converted to sim via 2D-to-3D generation and differentiable rendering, VLM and human judging | Unverified | Unverified |
| R2S-Eval | 2609.03276, Sep 2026 | Calibrated sim plus VLM pairwise judging | r2s-eval.github.io | None on the abstract |
| real2sim-eval | 2511.04665 | Deformable tasks, sim vs real | kywind/real2sim-eval | Not on abstract |
| SIMPLER | 2405.05941 | Sim-real correlation for manipulation policies | simpler-env/SimplerEnv, **MIT** (verified) | No wrist camera, which PolaRiS says excludes most current VLAs |
| Agentic RSR metrics | 2610.10479 | Per-scene fidelity: depth MAE, colour dE, SSIM | None | 0.081 m, 8.0, 0.73 |

## What this changes in our plan

1. **Run the critic's fair test with a clean license.** gsplat 2DGS with depth and normal losses (port from DN-Splatter) against MoGe-2 or DA3METRIC-LARGE prior depth, median depth, TSDF. Keep the critic's bar: F1 at 5 cm at least 0.75 and PSNR within 1 dB of 3DGUT. If it passes, it replaces both the 3DGRUT depth-loss patch (11-26 plan Task 5) and the separate PatchMatch collider on easy scenes. If it fails, the hybrid stays.
2. **Collider holes:** the 11-26 plan's prior-filled TSDF stands. nvblox (Apache) is a drop-in alternative to Open3D TSDF that NVIDIA uses for NuRec; optional.
3. **Handheld captures:** add an arm to the ETH3D rig-video experiment: MapAnything-apache poses and scale as COLMAP initialization, scored against ETH3D poses and the laser scan.
4. **Evaluation:** adopt PolaRiS's paired real and sim protocol (fixed rollouts, Pearson r per environment) and ReVeal's idea of a reconstruction-fidelity score that predicts policy agreement. Neither needs their code.
5. **Upper bound:** one internal Geometry-Grounded GS run on delivery_area tells us how much geometry a splat can reach at all. Do not ship it.
6. **Objects:** HoloScene is the permissive starting point when movable objects are needed; SAM 3 masks plus TRELLIS (MIT) is the PolaRiS route.

## Compute fit on one L4 (estimates unless a README number is given)

| Step | Fit | Basis |
|---|---|---|
| gsplat 2DGS, 30k steps | Yes, 4 to 8 GB | 3.7 GB on a 4090 (gsplat eval page) |
| DN-Splatter | Likely | nerfstudio splatfacto scale, unverified |
| MoGe-2, DA3 Base or Metric-Large per frame | Yes | Single-image models |
| MapAnything on a long video | Unverified; likely needs chunking | |
| VGGT-Omega | Up to about 200 frames | 20.8 GB at 200 frames (README) |
| Geometry-Grounded GS | Unverified | 32 min per T&T scene on their GPU |
| PolaRiS eval with a policy server | Yes | Tested on a 3090 24 GB (README) |
| HoloScene | Unverified | Pins Isaac Sim 4.2, not Colab-friendly |

## Unverified items

- GVGS T&T F1 0.53 (search snippet only).
- DN-Splatter and AGS-Mesh benchmark numbers (not re-read).
- License headers of AGS-Mesh files inside dn-splatter, of vendored rasterizers in real2sim-eval, Gaussian Grouping and SAGA.
- AnySplat weight provenance (card says MIT; built on VGGT).
- Whether VGGT-SLAM 2.0 runs on VGGT-1B-Commercial.
- Code and licenses for DepthGS, Self-Constrained Priors, PlanarGS, DRAWER, ArtiTwinSplat, RobotArena Infinity, and the 2026 long-sequence papers.
- MapAnything memory on long sequences; HoloScene full dependency list and GPU needs.
- Whether 3DGRUT's surfel export fix (#277) means a trained 3DGRUT surfel model now exports cleanly to ParticleField USDZ.

## Sources

- PolaRiS: https://arxiv.org/abs/2512.16881, https://polaris-evals.github.io/, https://github.com/arhanjain/PolaRiS
- ReVeal: https://arxiv.org/abs/2609.23910
- X2Real: https://arxiv.org/abs/2609.27449
- R2S-Eval: https://arxiv.org/abs/2609.03276
- RobotArena Infinity: https://arxiv.org/abs/2510.23571
- Robot-Aligned 3DGS: https://arxiv.org/abs/2610.35626
- GASE: https://arxiv.org/abs/2606.17520
- Agentic RSR: https://arxiv.org/abs/2610.10479
- ManiSplat: https://arxiv.org/abs/2606.10645
- real2sim-eval: https://arxiv.org/abs/2511.04665, https://github.com/kywind/real2sim-eval
- GSWorld: https://arxiv.org/abs/2510.20813
- RoboSimGS: https://arxiv.org/abs/2510.10637
- Re3Sim: https://arxiv.org/abs/2502.08645
- HoloScene: https://arxiv.org/abs/2510.05560, https://github.com/xiahongchi/HoloScene
- DRAWER: https://arxiv.org/abs/2504.15278
- ArtiTwinSplat: https://arxiv.org/abs/2606.24628
- Real2Render2Real: https://arxiv.org/abs/2505.09601
- Articulate AnyMesh: https://arxiv.org/abs/2502.02590
- Geometry-Grounded GS: https://arxiv.org/abs/2601.17835, https://baowenz.github.io/geometry_grounded_gaussian_splatting
- GVGS: https://arxiv.org/abs/2601.20331
- TopSDF: https://arxiv.org/abs/2611.18708
- Self-Constrained Priors: https://arxiv.org/abs/2603.19682
- DN-Splatter: https://github.com/maturk/dn-splatter; AGS-Mesh: https://arxiv.org/abs/2411.19271
- PlanarSplatting: https://github.com/ant-research/PlanarSplatting
- Triangle Splatting: https://github.com/trianglesplatting/triangle-splatting
- 3DGRUT: https://github.com/nv-tlabs/3dgrut
- nvblox: https://github.com/nvidia-isaac/nvblox
- NuRec stereo pipeline: https://docs.nvidia.com/nurec/robotics/neural_reconstruction_stereo.html
- MapAnything: https://arxiv.org/abs/2509.13414, https://github.com/facebookresearch/map-anything
- Depth Anything 3: https://arxiv.org/abs/2511.10647, https://github.com/ByteDance-Seed/Depth-Anything-3
- VGGT: https://github.com/facebookresearch/vggt; VGGT-Omega: https://vggt-omega.github.io/; VGGT-X: https://arxiv.org/abs/2509.25191
- VGGT-SLAM 2.0: https://arxiv.org/abs/2601.19887
- AnySplat: https://arxiv.org/abs/2505.23716
- Pi3: https://github.com/yyfz/Pi3
- AMB3R-SLAM: https://github.com/HengyiWang/amb3r-slam
- 2026 long-sequence: https://arxiv.org/abs/2609.20012, https://arxiv.org/abs/2611.07555
