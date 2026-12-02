"""Measure how often the bootstrap 95% interval contains the true IC50 (and how accurate the estimate is).
Run:  PYTHONPATH=src python benchmarks/ci_coverage.py"""
import math
import random

from nanorelease import analysis
from nanorelease.doseresponse import logistic4

CONC = [0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100]
TRUE_IC50, N = 2.5, 60
hits, errs = 0, []
for seed in range(N):
    r = random.Random(seed)
    data = {"x": CONC, "n_boot": 100, "replicates": [
        [logistic4(math.log10(c), 5, 100, math.log10(TRUE_IC50), 1.4) + r.gauss(0, 1.5) for _ in range(3)] for c in CONC]}
    out = analysis.run("dose_response", data)["result"]
    lo, hi = out["ic50_ci95_bootstrap"]
    hits += lo <= TRUE_IC50 <= hi
    errs.append(abs(out["ic50"] - TRUE_IC50) / TRUE_IC50)
errs.sort()
print(f"experiments: {N}")
print(f"95% interval coverage: {hits / N:.0%}  (nominal 95%)")
print(f"IC50 relative error: median {errs[N // 2]:.1%}, worst {errs[-1]:.1%}")
