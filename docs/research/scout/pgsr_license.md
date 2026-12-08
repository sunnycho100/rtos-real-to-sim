# PGSR: license read from the raw repo, and what it means for rnd's own-code loss terms

Dated 2026-12-08. Source: raw `LICENSE.md` and `README.md` of zju3dv/PGSR (main), fetched with curl, no summarizer.

## License (LICENSE.md, verbatim parts)
- "Permission to use, copy, modify and distribute this software and its documentation for educational, research and non-profit purposes only."
- "Any modification based on this work must be open-source and prohibited for commercial use."
- Commercial use: ask the authors by email (address in the file).
- There is no `LICENSE` file without the `.md`; no SPDX tag was read.

Verdict: code is non-commercial, not product path. It can run only as `"NC-internal"` under `sim/rnd/nc/`.

## What it means for cards 14 to 16
rnd wrote the multi-view geometric loss (Eqs. 7 to 10) and the photometric NCC term (Eq. 11) from the paper, not from the repo. The code license covers the software, so own code from the paper text is not a derivative of it. This is my reading, not legal advice. Patents on the method were not searched (unverified). Card 16 should keep saying "own code, written from the paper" and must not paste repo code.

## Published numbers, README versus what our notes carry
- README T&T F1 mean: 0.50 (paper) and 0.51 (code v1.0). Our notes (`collider_mesh_extraction.md`, `alternatives.md`) say 0.52 from another source; the README is the author's own table, so 0.50 is the safer cite. Per scene (paper / code): Barn 0.66 / 0.65, Caterpillar 0.41 / 0.44, Courthouse 0.21 / 0.20, Ignatius 0.80 / 0.81, Meetingroom 0.29 / 0.32, Truck 0.60 / 0.66.
- DTU Chamfer mean 0.53 (paper), 0.47 (code v1.0), 0.52 without ICP.
- Training time: 1.2 h (paper), 45 min (code v1.0) on T&T.

## Not opened
Paper Table for T&T (only the README table was read), and the 0.52 source.
