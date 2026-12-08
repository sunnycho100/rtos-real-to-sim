# License audit, cycle 1 (D1)

Date: 2026-12-08. Owner: rnd. Scope: everything on the product path in `docs/architecture-v2.md` and every checkpoint manip plans to use (pi0.5, OpenVLA, GR00T, SmolVLA, Octo), plus the benchmarks R&D is handing to manip.

**How each row was read.** Code: the repo's LICENSE file, fetched today through the GitHub API (`gh api repos/OWNER/REPO/license`), with the blob sha of the file read, so anyone can re-open the same text. Weights: the Hugging Face model card (`cardData.license` from the HF API and the README text). Datasets: the dataset card, the project README's License section, or the Zenodo record. Where a card's tag and the weights' ancestry disagree, the row says so and the stricter terms win. Raw fetches are in the rnd scratchpad and are reproducible with the commands above.

Legend: **OK** = Apache-2.0, MIT or BSD, allowed on the product path. **Custom** = a vendor license that allows commercial use with conditions; not in our allowed set, so it needs a lead exception like Isaac Sim. **NC** = non-commercial; internal baseline only (`"NC-internal"`, code under `sim/rnd/nc/`).

## Changes against architecture section 7

1. **GR00T N1, N1.5 and N1.6 weights are NC.** Their model cards link the NVIDIA OneWay Noncommercial License and say "ready for non-commercial use". **GR00T N1.7** (`nvidia/GR00T-N1.7-3B`, `-LIBERO`, `-DROID`) is under the **NVIDIA Open Model License** and its card says "ready for commercial/non-commercial use": Custom, commercial allowed. If manip runs GR00T, it should be N1.7.
2. **pi0 and pi0.5 weights are under the Gemma Terms of Use, not Apache.** openpi's code is Apache-2.0, but the repo ships `LICENSE_GEMMA.txt` next to it, the checkpoints are built on PaliGemma (`google/paligemma-3b-pt-224`, license `gemma`, gated), and every LeRobot conversion (`lerobot/pi05_base`, `pi05_libero_base`, `pi0_base`, `pi05_robocasa`) carries `license: gemma`. The openpi README states no license for the `gs://openpi-assets` checkpoints. Gemma terms allow commercial use and hosting, but carry the Prohibited Use Policy, a mandatory notice file and pass-through of the use restrictions to anyone we distribute to. Custom. One card, `lerobot/pi052_robocasa`, says apache-2.0 while naming `lerobot/pi05_robocasa` (gemma) as its base: the card is wrong, Gemma terms still apply.
3. **OpenVLA weights are MIT by their card but derived from Llama 2.** The card says "All OpenVLA checkpoints ... are released under an MIT License" and lists Llama-2 as the language model. The Llama 2 Community License (commercial allowed below 700M monthly users, acceptable use policy) still binds the Llama-derived weights; an MIT tag cannot remove it. Custom. Same for OpenVLA-OFT checkpoints (`moojink/openvla-7b-oft-*`, MIT tag, same base).
4. **Isaac Sim's own source is Apache-2.0 now.** `isaac-sim/IsaacSim` LICENSE: "The Isaac Sim software in this repository is covered under the Apache 2.0 License", while Omniverse Kit, 3D models and textures are under the Isaac Sim Additional Software and Materials License. So the exception the lead records is for Kit and NVIDIA assets (including the UR20 asset manip takes from Isaac Sim), not for Isaac Sim's Python code.
5. **ManiSkill assets are NC** (README: environments Apache-2.0, assets CC BY-NC 4.0). Benchmarking only.
6. **Clean:** SmolVLA (`lerobot/smolvla_base` apache-2.0, base `SmolVLM2-500M-Video-Instruct` apache-2.0) and Octo (`rail-berkeley/octo-base-1.5`, `octo-small-1.5` MIT; language encoder T5-Base) are the only VLA weights in the allowed set.
7. **Depth Anything V2 Metric Indoor Large** (in `ws30_station/colab_depth.py` and `depth_layout.py`): the HF card has no license tag; section 7's NC classification stands until recon replaces it. D2 uses MoGe-2 (MIT) instead.
8. The architecture names `sim/menagerie/franka_emika_panda`; that folder does not exist. The vendored menagerie is the submodule `sim/mujoco_houses/third_party/mujoco_menagerie`, and in the main checkout only `unitree_go1` is checked out. Manip fetches Panda upstream (Apache-2.0, below).

## VLA checkpoints manip plans to use

| Checkpoint | Code license (file, blob sha) | Weights license (source) | Class | Use |
|---|---|---|---|---|
| pi0.5 LIBERO, pi0.5 DROID (openpi) | Apache-2.0 (`Physical-Intelligence/openpi` LICENSE, f49a4e16e6) | Gemma Terms of Use (openpi `LICENSE_GEMMA.txt`; LeRobot cards `license: gemma`; base `google/paligemma-3b-pt-224` gemma, gated) | Custom | Benchmark and internal eval now; product use needs a lead exception, notice file, and the use restrictions passed on |
| pi0, pi0-FAST | same | same | Custom | same |
| OpenVLA 7B, LIBERO fine-tunes | MIT (`openvla/openvla` LICENSE, 04f26a7d0b) | MIT tag on `openvla/openvla-7b`, but the LM is Llama 2 (card) | Custom (Llama 2 Community License) | Benchmark |
| OpenVLA-OFT | MIT (`moojink/openvla-oft` LICENSE, b2c22d519c) | MIT tag (`moojink/openvla-7b-oft-finetuned-libero-spatial`), Llama 2 base | Custom | Benchmark |
| GR00T N1, N1.5, N1.6 | Apache-2.0 (`NVIDIA/Isaac-GR00T` LICENSE, c6b51dc271) | NVIDIA OneWay Noncommercial License (cards) | **NC** | Internal baseline only |
| GR00T N1.7 (3B, LIBERO, DROID) | same | NVIDIA Open Model License (cards: "commercial/non-commercial use") | Custom | Allowed for commercial use under NVIDIA's terms; preferred GR00T |
| SmolVLA | Apache-2.0 (`huggingface/lerobot` LICENSE, 93baf0c189) | apache-2.0 (`lerobot/smolvla_base`; base SmolVLM2-500M apache-2.0) | **OK** | Product path |
| Octo base and small 1.5 | MIT (`octo-models/octo` LICENSE, 239522dcb0) | MIT (`rail-berkeley/octo-base-1.5`, `octo-small-1.5`) | **OK** | Product path |
| FAST tokenizer | (in openpi) | apache-2.0 (`physical-intelligence/fast`) | OK | |

## Reconstruction product path

| Item | License (file, blob sha, or card) | Class |
|---|---|---|
| 3DGRUT | Apache-2.0 (`nv-tlabs/3dgrut`, 56ee3c8c4c) | OK |
| gsplat | Apache-2.0 (`nerfstudio-project/gsplat`, 1dc520ba6a) | OK |
| nerfstudio | Apache-2.0 (ee561dfbe4) | OK |
| DN-Splatter | Apache-2.0 (`maturk/dn-splatter`, 261eeb9e9f). AGS-Mesh files inside: per-file headers still unverified | OK, with that caveat |
| nvblox | Apache-2.0 (`nvidia-isaac/nvblox` LICENSE.md, 9c32077c38; GitHub reports NOASSERTION because of a heading, the text is Apache 2.0) | OK |
| MapAnything code | Apache-2.0 (`facebookresearch/map-anything`, 5bc89bcce1) | OK |
| MapAnything weights | `facebook/map-anything-apache` apache-2.0; `facebook/map-anything` cc-by-nc-4.0 | OK only for the `-apache` checkpoint |
| MoGe code | MIT, with an Apache-2.0 section appended in the same file (`microsoft/MoGe`, 3458b5ccd3) | OK |
| MoGe-2 weights | `Ruicheng/moge-2-vitl-normal` mit, `moge-2-vitl` mit (base `facebook/dinov2-large`, Apache-2.0) | OK |
| Depth Anything 3 code | Apache-2.0 (`ByteDance-Seed/Depth-Anything-3`, a2fa36578f) | OK |
| DA3 weights | DA3METRIC-LARGE, DA3-BASE, DA3-SMALL apache-2.0; DA3-LARGE cc-by-nc-4.0 | OK for the three named |
| COLMAP | BSD-3 text (`colmap/colmap`, 9750cb7c92); the file warns that building with some dependencies can change the result's license | OK |
| GLOMAP | BSD-3-Clause (463e60708f) | OK |
| Open3D | MIT (`isl-org/Open3D`, c3c3641b20) | OK |
| LPIPS (scorer) | BSD-2-Clause (`richzhang/PerceptualSimilarity`, e269c6bdc7) | OK |
| torchmetrics | Apache-2.0 (1c4044c766) | OK |
| Depth Anything V2 Metric Indoor Large | HF card: no license tag; NC per the 11-26 plan | NC until shown otherwise |

## Simulation, robots, benchmarks

| Item | License | Class |
|---|---|---|
| MuJoCo | Apache-2.0 (`google-deepmind/mujoco`, d645695673) | OK |
| Menagerie Franka Panda, FR3 | Apache-2.0 (per-directory section of `mujoco_menagerie` LICENSE, f920be0c1e) | OK |
| Menagerie UR10e, UR5e | BSD-3 style, ROS-Industrial Consortium (same file) | OK |
| Menagerie Robotiq 2F-85 | BSD-3 style, ROS-Industrial (same file) | OK |
| UR20 | Not in Menagerie; manip uses the Isaac Sim asset | Isaac Sim materials license (Custom) |
| robosuite | MIT (`ARISE-Initiative/robosuite`, e20189628c; vendored copy MIT too) | OK |
| RoboCasa code | MIT (`robocasa/robocasa`, 27f31bd513; vendored copy MIT) | OK |
| RoboCasa assets and datasets | CC BY 4.0 (README License section) | OK with attribution (not code, but permissive) |
| LIBERO code | MIT (`Lifelong-Robot-Learning/LIBERO`, 49b61c0f92) | OK |
| LIBERO datasets | CC BY 4.0 (README); `openvla/modified_libero_rlds` mit; `physical-intelligence/libero` cc-by-4.0 | OK with attribution |
| ManiSkill | Code Apache-2.0 (261eeb9e9f); assets CC BY-NC 4.0 (README) | Benchmark only |
| SimplerEnv | MIT (203c5acbdb) | OK |
| Isaac Sim | Source Apache-2.0 (`isaac-sim/IsaacSim` LICENSE); Kit SDK, models, textures under the Isaac Sim Additional Software and Materials License | Custom tool, lead exception |
| Isaac Lab | BSD-3 (`isaac-sim/IsaacLab`, bc7fc12452); `isaaclab_mimic` Apache-2.0 | OK |
| PolaRiS | MIT top-level (e0ce79fe83), vendors the Inria surfel rasterizer (splat report) | Protocol only |
| DROID dataset | apache-2.0 (`cadene/droid_1.0.1`, `lerobot/droid_1.0.1` cards) | OK |
| Open X-Embodiment repo | Apache-2.0 (d645695673) | OK; per-dataset terms vary |
| unitree_rl_gym | BSD-3-Clause (GitHub API) | OK |

## Data

| Item | License (source) | Class |
|---|---|---|
| ETH3D (delivery_area, kicker) | CC BY-NC-SA 4.0 (eth3d.net documentation page) | Scoring only; twins built from it get `product_ok: false` |
| CarDA | CC BY 4.0 (Zenodo record 14644367, "CarDA - Car door Assembly Activities Dataset") | OK with credit |

## What manip should do with this

- LIBERO number reproduction (M2): pi0.5 LIBERO is fine; it is a benchmark run, not shipped.
- Twin runs that end up in customer material: prefer SmolVLA or Octo (OK), or GR00T N1.7 (Custom, commercial allowed). pi0.5 and OpenVLA need the lead to record a Gemma or Llama 2 exception first.
- Do not use GR00T N1.5 or N1.6 for anything but an internal comparison.

## Still unverified

- AGS-Mesh per-file headers inside dn-splatter.
- The full text of the NVIDIA Open Model License and the Isaac Sim materials license (read by link name and card statement only).
- Whether Physical Intelligence states a weights license anywhere outside the repo (blog, terms page); none in the README.
- GR00T N1.7's base VLM license.
