# Isaac Sim hardware and license check for the CHTC and AWS plan

Source: Isaac Sim requirements page (docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html, read 2026-12-08) and the IsaacSim GitHub README (badge reads Apache-2.0; LICENSE file itself not opened, unverified).

## Requirements (x86_64)
| | Minimum | Recommended | Ideal |
|---|---|---|---|
| GPU | RTX 4080 | RTX 5080 | RTX PRO 6000 Blackwell |
| VRAM | 16 GB | 16 GB | 48 GB |
| RAM | 32 GB | 64 GB | 64 GB |
| Disk | 50 GB SSD | 500 GB SSD | 1 TB NVMe |
| Linux driver | 595.58.03 | 595.58.03 | 595.58.03 |

## What it means for us
- **A100 and H100 are not supported** (no RT cores, stated on the page). CHTC jobs for Isaac must request L40S or RTX PRO 6000, not A100. Add that to the submit file requirements.
- **Driver 595.58.03 is the stated floor.** The README only says a Vulkan driver was present on the probe node; the version was not recorded. manip's M3 test should print `nvidia-smi` first. If CHTC's driver is older, the Apptainer container cannot fix it (the driver is the host's), and AWS g6e is the fallback.
- AWS g6e.xlarge (L40S, 32 GiB RAM) sits at the floor; g6e.2xlarge (64 GiB) meets "recommended".
- aarch64 is DGX Spark only, so the Mac mini cannot run Isaac Sim.

## Not read
Warehouse and Nova Carter asset licenses: the assets page URL I guessed returned 404. Unverified; the Omniverse terms are accepted on first run per the README.

Division to act: manip (M3 headless test), RTOS (request GPU model in submit files).

## Addendum 2026-12-08: licenses read (supersedes "Not read" above)
- **Code:** `isaac-sim/IsaacSim` LICENSE opens "The Isaac Sim software in this repository is covered under the Apache 2.0 License terms below" (raw LICENSE via page summarizer). It says 3D models and textures, the Omniverse Kit SDK and other components fall under the separate NVIDIA Isaac Sim Additional Software and Materials License.
- **Assets and Kit:** that license (docs.isaacsim.omniverse.nvidia.com/6.2.0/common/license-isaac-sim-additional.html, version dated 9 June 2025 in NVIDIA's PDF listing) grants a limited, non-exclusive, revocable, non-transferable right to install and use the Software on systems with NVIDIA GPUs for a defined "Purpose" (the Purpose definition was not captured, unverified). Sec 2.1 bars other uses, Sec 2.2 bars making the Software available to others, Sec 2.4 bars modifying it or creating derivative works. Sec 9.1 lets either party terminate on 30 days' notice.
- **Not answered by the text:** whether renders or datasets containing NVIDIA warehouse or Nova Carter assets may be published or used in a product. The license page has no clause on output. A forum thread asks exactly this with no official reply found.
- **Isaac Sim FAQ (search snippet, page not opened, unverified):** selling your own Python code and USD assets that run on the client's own Isaac Sim needs no fee; installing a full Isaac Sim environment on client hardware needs an NVIDIA AI Enterprise license.
- **Consequence for the product path (Apache, MIT, BSD only):** Isaac Sim binaries, Kit and NVIDIA assets are not on that list. Keep them as a test and rendering tool only, author our own USD or MuJoCo assets for anything shipped, and do not ship NVIDIA assets or Isaac-rendered training data without NVIDIA's written answer.
