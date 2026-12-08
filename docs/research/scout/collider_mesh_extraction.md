# Collider meshes from splats: published numbers, licenses, cost

Date 2026-12-08. Scope: methods that turn a splat or images into a collision mesh, scored on Tanks and Temples (T&T) F1. We have no T&T pose or mesh run of our own; our site numbers (F1 0.07 at 2 cm, 0.16 at 5 cm; holes on about 30% of pixels) are from `splat_real2sim_papers_2026-12-08.md`.

## Published T&T mean F1 and mesh size

| Method | T&T mean F1 | Mesh vertices (T&T avg) | Train time, memory | License | Source |
|---|---|---|---|---|---|
| 2DGS | 0.30 | 16.39 M | 29 min, 4.7 GiB | Inria-style, NC (per splat doc) | MILo arXiv 2506.24096 Tables 1 and 2 |
| RaDe-GS | 0.40 | 14.75 M | 42 min, 12.4 GiB | NC (Inria-derived, unverified here) | same |
| GOF | 0.46 | 16.49 M | 93 min, 10.6 GiB | NC (Inria-derived, unverified here) | same |
| MILo base | 0.47 (RaDe rasterizer) or 0.49 (GOF rasterizer) | 4.36 M | 50 min, 10.0 GiB | "Gaussian-Splatting License" in README, full LICENSE.md not read: treat as NC | same; github.com/Anttwo/MILo |
| MILo dense | 0.49 | 6.89 M | 110 min, 16.5 GiB | same | same |
| PGSR | 0.52 | not read | not read | NC (per splat doc) | splat doc |
| Geometry-Grounded GS | 0.60 | not read | 32 min per scene | NC (per splat doc) | splat doc, arXiv 2601.17835 |

Caveat: the MILo table text was extracted without column headers; I matched 2DGS 0.30, GOF 0.46 and RaDe-GS 0.40 by agreement with the 2DGS and GOF values already in the splat doc, and the MILo values by the paper's own "Ours" labels. Read the PDF table before quoting RaDe-GS or MILo in a card. MILo's Low and Very Low configs (Delaunay sets of about 500k and 250k) are claimed to give meshes under 50 MB and 20 MB (README, unmeasured by me).

## What this says for the collider

1. Every method above the 0.30 floor is NC. The permissive path stays gsplat 2DGS or depth fusion (nvblox, Apache-2.0, verified in the splat doc), so the only license-clean published reference is 2DGS at 0.30. Our 5 cm F1 on the site is a different protocol and not comparable to T&T F1.
2. Vertex count matters for sim, not only F1. 2DGS, GOF and RaDe-GS give 15 to 16 M vertices per scene; a triangle collider that size is not usable in Isaac Sim physics without decimation. MILo's 4 to 7 M hollow meshes are the only published case built for this, but NC, so it is an internal upper bound only.
3. Untested question the GPU side can settle: collider quality as a function of decimation. Take one existing mesh, decimate to 500k, 100k and 20k triangles, and score floor holes and F1 at 5 cm with the sealed scorer. This needs no new dependency (Open3D quadric decimation, MIT).

## Pitfalls
- T&T F1 uses the official evaluator with per-scene alignment; our site F1 does not, so never put the two in one table without saying so.
- MILo and GOF need CUDA extensions built per GPU architecture; expect a build step on CHTC.

## Unverified
MILo LICENSE.md text; PGSR and RaDe-GS vertex counts; whether any permissive method publishes T&T F1 above 0.30.
