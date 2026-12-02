"""Drug-release kinetic model fitting and selection.

Fits six standard pharmaceutics models to cumulative-release data and ranks them with the
small-sample corrected Akaike criterion (AICc), which penalises extra parameters. Reporting
Akaike *weights* answers "how much better is the best model, really?" instead of just picking
the highest R^2 (which always favours the model with the most parameters).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Sequence

from .optimize import Param, fit_bounded
from .series import Series, sig


@dataclass(frozen=True)
class Model:
    name: str
    label: str
    params: tuple[Param, ...]
    fn: Callable[[float, Sequence[float]], float]
    equation: str


MODELS = (
    Model("zero_order", "Zero-order", (Param("k", 1e-3, 200, True),),
          lambda t, p: min(100.0, p[0] * t), "F = k·t"),
    Model("first_order", "First-order", (Param("Fmax", 1, 100), Param("k", 1e-4, 50, True)),
          lambda t, p: p[0] * (1 - math.exp(-p[1] * t)), "F = Fmax·(1 − e^(−k·t))"),
    Model("higuchi", "Higuchi", (Param("kH", 1e-3, 200, True),),
          lambda t, p: min(100.0, p[0] * math.sqrt(t)), "F = kH·√t"),
    Model("korsmeyer_peppas", "Korsmeyer-Peppas", (Param("k", 1e-3, 200, True), Param("n", 0.05, 1.5)),
          lambda t, p: min(100.0, p[0] * t ** p[1]), "F = k·tⁿ"),
    Model("hixson_crowell", "Hixson-Crowell", (Param("k", 1e-5, 5, True),),
          lambda t, p: 100.0 * (1 - max(0.0, 1 - p[0] * t) ** 3), "F = 100·(1 − (1 − k·t)³)"),
    Model("weibull", "Weibull", (Param("Fmax", 1, 100), Param("td", 1e-2, 1e4, True), Param("b", 0.2, 5)),
          lambda t, p: p[0] * (1 - math.exp(-((t / p[1]) ** p[2]))), "F = Fmax·(1 − e^(−(t/td)^b))"),
)
MODEL_BY_NAME = {m.name: m for m in MODELS}


def aicc(rss: float, n: int, k: int) -> float | None:
    if n - k - 1 <= 0:
        return None
    rss = max(rss, 1e-12)
    return n * math.log(rss / n) + 2 * k + 2 * k * (k + 1) / (n - k - 1)


def crossing(x: Sequence[float], y: Sequence[float], level: float) -> float | None:
    """First x where the (piecewise-linear) curve reaches ``level``."""
    for i in range(1, len(x)):
        if y[i - 1] < level <= y[i]:
            return x[i - 1] + (level - y[i - 1]) * (x[i] - x[i - 1]) / (y[i] - y[i - 1])
    return None


def fit_release(s: Series) -> dict:
    n = len(s.x)
    mean = sum(s.mean) / n
    tss = sum((y - mean) ** 2 for y in s.mean) or 1e-12
    grid = [s.x[-1] * i / 80 for i in range(81)]
    results = []
    for m in MODELS:
        loss = lambda p, m=m: sum((y - m.fn(t, p)) ** 2 for t, y in zip(s.x, s.mean))
        p, rss = fit_bounded(loss, m.params)
        k = len(m.params)
        r2 = 1 - rss / tss
        results.append({
            "name": m.name, "label": m.label, "equation": m.equation, "n_params": k,
            "params": {pp.name: sig(v) for pp, v in zip(m.params, p)},
            "rss": sig(rss), "r2": sig(r2),
            "adj_r2": sig(1 - (1 - r2) * (n - 1) / (n - k - 1)) if n - k - 1 > 0 else None,
            "aicc": sig(aicc(rss, n, k)),
            "curve": [[sig(t), sig(m.fn(t, p))] for t in grid],
        })
    ranked = sorted(results, key=lambda r: (r["aicc"] is None, r["aicc"] if r["aicc"] is not None else 0))
    scored = [r for r in ranked if r["aicc"] is not None]
    if scored:
        lo = scored[0]["aicc"]
        raw = [math.exp(-(r["aicc"] - lo) / 2) for r in scored]
        total = sum(raw)
        for r, w in zip(scored, raw):
            r["weight"] = sig(w / total)
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
        r.setdefault("weight", None)
    return {
        "n_points": n,
        "observed": [[sig(t), sig(y), sig(sd)] for t, y, sd in zip(s.x, s.mean, s.sd)],
        "models": ranked,
        "best": ranked[0]["name"] if scored else None,
        "t50_h": sig(crossing(s.x, s.mean, 50.0)),
        "interpretation": _interpret(ranked, s),
    }


def _regime(n: float) -> tuple[str, str]:
    if n <= 0.43:
        return "Fickian diffusion", "release is controlled by diffusion through the carrier"
    if n < 0.85:
        return "anomalous (non-Fickian) transport", "diffusion and carrier relaxation/erosion both contribute"
    return "Case-II / super Case-II transport", "release is dominated by carrier relaxation, swelling or erosion"


def _interpret(ranked: list[dict], s: Series) -> dict:
    best = ranked[0]
    kp = next(r for r in ranked if r["name"] == "korsmeyer_peppas")
    n_exp = kp["params"]["n"]
    regime, why = _regime(n_exp)
    w = best["weight"]
    summary = (f"Best model by AICc: {best['label']}"
               + (f" (Akaike weight {w:.0%}, R² = {best['r2']:.3f})" if w is not None else "") + ".")
    if w is not None and w < 0.6:
        summary += " Several models are statistically comparable; do not over-interpret the choice."
    if s.x[-1] and max(s.mean) < 90:
        summary += f" Release plateaus near {max(s.mean):.0f}%, so part of the payload is retained."
    return {
        "summary": summary,
        "mechanism": {"korsmeyer_peppas_n": n_exp, "regime": regime, "meaning": why,
                      "caveat": "Strictly valid for the first ~60% of release from spherical carriers; "
                                "treat as a hint, not proof of mechanism."},
    }
