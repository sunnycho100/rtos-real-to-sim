"""Trials per policy needed to separate two success rates on LIBERO-Spatial.
Exact (Fisher) power by Monte Carlo over binomials, one-sided alpha 0.05, power 0.8.
Rates: pi0.5 0.975 (manip card 02: 39/40), SmolVLA 0.45B 0.90 (arXiv 2506.01844 Table 2, Spatial),
plus 0.87 (0.24B) and 0.80 as a pessimistic case for the mini run."""
import numpy as np
from scipy.stats import fisher_exact, binomtest
rng = np.random.default_rng(0)
ci = binomtest(39, 40).proportion_ci(0.95, method="wilson")
print("pi0.5 39/40 Wilson 95%%: %.3f to %.3f (published 0.988 inside: %s)" % (ci.low, ci.high, ci.low <= .988 <= ci.high))
def power(p1, p2, n, sims=400):
    hits = 0
    for _ in range(sims):
        a, b = rng.binomial(n, p1), rng.binomial(n, p2)
        if fisher_exact([[a, n-a], [b, n-b]], alternative="greater")[1] < 0.05: hits += 1
    return hits / sims
for p2 in (0.90, 0.87, 0.80):
    for n in (20, 40, 60, 100, 150, 200):
        print("pi0.5 0.975 vs %.2f  n=%3d per policy  power %.2f" % (p2, n, power(0.975, p2, n)))
