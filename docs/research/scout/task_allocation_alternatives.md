# Task allocation alternatives to nearest-first (for fleet F3)

Scout, 2026-12-08. Fleet's F3 delivery job (6 deliveries, 1 to 3 robots) uses nearest-first. Question: is there a published allocation method with numbers worth testing against it?

## What is published

No paper found that compares greedy nearest, Hungarian and CBBA on makespan in one table (one standard search, so "not found" is weak). The closest:

- MRTA-RM, arXiv 2506.07293 (HTML read), Table 3, warehouse map 2200x880 units, robot radius 6, 20 instances per cell, 5 minute compute limit, robots equal tasks. Random layout, 100 / 300 / 500 robots: success Greedy-TA 0 / 0 / 10 percent, Hungarian-TA 40 / 10 / 20, MRTA-RM 95 / 95 / 95; makespan (s) Hungarian 8.27 / 13.25 / 14.52, MRTA-RM 6.43 / 4.02 / 5.26 (Greedy only 74.02 at 500). Separated layout, 50 / 150 / 250 robots: Greedy 0 success everywhere, Hungarian 25 / 0 / 0 (text says "not even once", table says 25 at 50), MRTA-RM 100 / 90 / 85, makespan 15.95 / 14.17 / 14.96. "Success" here includes collision-free routing, so it measures the coupled assign-and-plan problem, not allocation alone.
- CBBA is not in that paper; auction appears only in a footnote. Other hits (2402.13292 conflict-aware assignment, 2110.14891 Hungarian plus CBS, 2107.00144 greedy coalition auction, 2510.14063 CBBA vs k-means) were seen as search snippets only: unverified, no numbers read.
- MRTA-RM code and license: not stated on the page. Unusable until found.

## Open-source CBBA (GitHub API license field)

- `kasperg3/trajallocpy`: MIT, pushed 2026-11-28 (Python, pip).
- `keep9oing/consensus-based-bundle-algorithm`: MIT, last push 2022-11-25.
Neither was run or read beyond the license field.

## What it means for F3

Every published gap is at 50 to 500 robots with collisions dominating. Fleet runs 1 to 3 robots and 6 tasks through one dock, where the only decision is which robot takes the next job; with 2 robots there are at most 2 assignments per step, so Hungarian, CBBA and nearest-first give the same or nearly the same plan. I expect no measurable difference at this scale, so allocation is not where fleet's throughput is. (Judgement, not measured.) A cheap check on the mini: enumerate all assignments of 6 deliveries to 2 to 3 robots on fleet's own travel-time matrix and compare the optimum against nearest-first; if the gap is under a few percent, drop allocation as a variable. The idle share (0.33 with H1 plus Go2) and the dock's 3 s load are the bigger levers.

## Not done
No code was run. Table 3 read through a page summarizer, cells as printed.
