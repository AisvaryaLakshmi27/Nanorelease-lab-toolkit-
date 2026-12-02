"""Four-parameter logistic (Hill) dose-response fitting for cell-culture viability / growth assays.

    viability(x) = bottom + (top - bottom) / (1 + (x / IC50)^hill)

Works for mammalian cytotoxicity (IC50) and microbial inhibition (the same curve gives an
MIC50-style potency). A seeded residual bootstrap gives an *approximate* 95% interval on the IC50.

Honesty note: with ~9 concentrations the percentile bootstrap is slightly over-confident. Measured on
60 simulated experiments (benchmarks/ci_coverage.py) the nominal 95% interval covered the true IC50
87% of the time, while the point estimate itself was within 8% of the truth in every run.
"""
from __future__ import annotations

import math
import random

from .optimize import Param, fit_bounded, refine
from .series import Series, sig


def logistic4(logx: float, bottom: float, top: float, logic50: float, hill: float) -> float:
    return bottom + (top - bottom) / (1 + 10 ** (hill * (logx - logic50)))


def fit_dose_response(s: Series, n_boot: int = 200, seed: int = 12345) -> dict:
    pts = [(x, y) for x, y in zip(s.x, s.mean) if x > 0]  # zero-dose wells are controls, not curve points
    lx = [math.log10(x) for x, _ in pts]
    y = [v for _, v in pts]
    n = len(pts)
    params = (Param("bottom", 0, 70), Param("top", 70, 130),
              Param("logIC50", min(lx) - 1, max(lx) + 1), Param("hill", 0.3, 6))

    def loss(p):
        return sum((yi - logistic4(xi, *p)) ** 2 for xi, yi in zip(lx, y))

    mid = (max(y) + min(y)) / 2
    guess_ic = next((lx[i - 1] + (mid - y[i - 1]) * (lx[i] - lx[i - 1]) / (y[i] - y[i - 1])
                     for i in range(1, n) if y[i - 1] >= mid > y[i]), sum(lx) / n)
    p, rss = fit_bounded(loss, params, extra_starts=[[min(y), max(y), guess_ic, 1.0]])
    fitted = [logistic4(xi, *p) for xi in lx]
    mean_y = sum(y) / n
    r2 = 1 - rss / (sum((v - mean_y) ** 2 for v in y) or 1e-12)

    ci = None
    if n_boot and n > 5:
        rng = random.Random(seed)
        resid = [a - b for a, b in zip(y, fitted)]
        scale = math.sqrt(n / max(1, n - 4))  # undo residual shrinkage from fitting 4 parameters
        ics = []
        for _ in range(n_boot):
            yb = [f + rng.choice(resid) * scale for f in fitted]
            pb, _ = refine(lambda q, yb=yb: sum((a - logistic4(xi, *q)) ** 2 for xi, a in zip(lx, yb)), params, p)
            ics.append(10 ** pb[2])
        ics.sort()
        ci = [sig(ics[int(0.025 * (len(ics) - 1))]), sig(ics[int(round(0.975 * (len(ics) - 1)))])]

    xs = [10 ** (min(lx) + (max(lx) - min(lx)) * i / 80) for i in range(81)]
    return {
        "bottom": sig(p[0]), "top": sig(p[1]), "ic50": sig(10 ** p[2]), "hill": sig(p[3]),
        "r2": sig(r2), "n_points": n, "ic50_ci95_bootstrap": ci,
        "points": [[sig(x), sig(m), sig(sd)] for x, m, sd in zip(s.x, s.mean, s.sd) if x > 0],
        "curve": [[sig(x), sig(logistic4(math.log10(x), *p))] for x in xs],
    }
