# recon division report

Newest first. Each entry starts with `## <card id>` and gives: tried, predicted, observed, evidence, keep or drop, needs from others. Every number must be in that card's card.json or metrics.json (`python harness/check.py report reports/divisions/recon.md`).

## 20261208-01-ws30-v0

Tried: packed the authored WS30 station (`ws30_station.usd`, CarDA plant frame) as `twins/ws30/v0`: the station file as `visual.usd`, every visible prim as a triangle collider, free floor on both walkways.
Predicted: no floor holes (range up to 0.01), no crack.
Observed: holes 0.0, max crack 0.0 m, floor height error 0.002 m median; `check_twin.py twins/ws30/v0` prints ok at grade physics.
Evidence: `experiments/recon/20261208-01-ws30-v0/evidence/collider_topdown.png` (collider from above, free floor outlined), `evidence/side_by_side_in_36.jpg` (real IN camera next to the Isaac render of the same station).
Keep. Shipped to manip.
Needs from others: RTOS to seal `twin_pack.py` (the floor metric) if it should count as an eval script. Not product-ready: the heights in `layout.json` came from a non-commercial depth model, swapped in ws30 v1.
