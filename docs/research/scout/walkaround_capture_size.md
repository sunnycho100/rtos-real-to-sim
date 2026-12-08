# How many views does an indoor splat capture use in the literature?

Scope: rnd's WS30 result (lpips 0.74 from two fixed cameras) points to a walk-around capture, a decision for Sunghwan. This note collects the view counts published papers use, so the decision has a size to price. Dated 2026-12-08. All numbers below come from one web search summary of the papers' text; I opened none of the PDFs, so every number is **unverified** until spot-checked.

## Counts used in papers

| Setting | Views | Source (as summarised) |
|---|---|---|
| ScanNet++ dense, IndoorGS | every 10th frame of about 2,000, so about 200 per scene; the DSLR scenes have 67 to 185 registered images | IndoorGS CVPR 2025 supplemental |
| Sparse indoor, SPC-GS | 12 training views spread over the whole scene; every 10th frame held out for test | arXiv 2503.12535 |
| Very sparse, G4Splat | 5 input views, 95 test views, ScanNet++ and DeepBlending | arXiv 2510.12099 |

Reading: dense protocols run at 70 to 200 posed images per room-sized scene; 5 to 12 views is the sparse stress test where methods need geometry priors. SPC-GS notes that with few views the SfM initialisation yields few points and quality drops. GTLR-GS (arXiv 2603.23192) notes ScanNet++ is dense, so method gaps shrink there and it understates hard conditions.

## What I did not find

No published curve of PSNR or LPIPS against image count or walk-around path for one scene. So no number yet says that 100 images beat 30 for a station like WS30. Minimum plan for the capture decision: a 100 to 200 image walk-around around the station (the dense protocols' range), plus 20 held-out views at robot camera height to score with our compare_eval scorer. This is a plan from the table above, not a measured result.

## For recon or rnd

A cheap test needs no new capture: take an existing public dense scene (ScanNet++ licence not read, check before use), subsample to 200, 100, 50 and 12 views, train gsplat, and score held-out views. That gives the missing curve on our own scorer.

## Spot check (2026-12-08, later)

Opened the arXiv HTML pages. Verified: SPC-GS (2503.12535) Sec 4.1 and App B.1 use 12 evenly sampled training views, every 10th frame held out, 22 to 30 test images per ScanNet scene (the datasets are Replica and ScanNet, not ScanNet++). G4Splat (2510.12099) Sec 4.1 samples 100 images per scene and uses 5 as input and 95 for testing, on ScanNet++ and DeepBlending. Still unverified: the IndoorGS 70 to 200 figure (supplemental not opened) and the GTLR-GS remark.

## ScanNet++ dataset size (2026-12-08, third attempt)

The ScanNet++ paper abstract (arXiv 2308.11417, opened) states 460 scenes, 280,000 DSLR images and over 3.7 M iPhone RGBD frames. That is about 609 DSLR images per scene on average (my division; the per-scene range is not on the abstract page, and the full PDF is over the fetcher's size limit). This does not match the "67 to 185 registered DSLR images" in the IndoorGS summary above, so that range most likely describes a subset or a split and should not be quoted as the ScanNet++ per-scene size. The "100 to 200 views" figure stays supported only by G4Splat (100 images, verified) and the unread IndoorGS supplemental.

## Addendum: IndoorGS supplemental read (2026-12-08)

Downloaded the CVPR 2025 supplemental PDF (openaccess.thecvf.com, Ruan_IndoorGS_Geometric_Cues_CVPR_2025_supplemental.pdf, 8 pages) and read Appendix A.4 as extracted text. Verified:
- **Replica** (synthetic): one image every 10 frames from 2000 per scene, so 200 images per scene. This is the "every 10th of about 2,000" figure; it is Replica, not ScanNet++ as the earlier search summary above implied.
- **ScanNet++**: half-resolution DSLR sequences with COLMAP-registered poses, blurry images excluded, four scenes (a5c013435, 3f1e1610de, 66c98f4a9b, 88cf747085) with 105, 185, 67 and 182 registered images.
- **Deep Blending**: Drjohnson 263 and Playroom 225 photos.

So a real-capture dense protocol is 67 to 263 photos per scene; 100 to 200 stays a fair quote for a walk-around. Still no published quality-against-view-count curve. Only the GTLR-GS remark remains unverified.
