"""Derivative-free optimisation, written from scratch so the toolkit needs no numpy/scipy.

* ``nelder_mead``  classic simplex search.
* ``Param``        a bounded (optionally log-scaled) parameter, optimised through a logistic
                   transform so the simplex can roam freely while the model only ever sees
                   values inside physically meaningful bounds.
* ``fit_bounded``  multi-start fitting: screen a lattice of starting points cheaply, then run
                   Nelder-Mead from the best few. Deterministic, so results are reproducible.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import Callable, Sequence


def nelder_mead(f: Callable[[list[float]], float], x0: Sequence[float], step: float = 0.4,
                max_iter: int = 4000, ftol: float = 1e-13, xtol: float = 1e-9):
    n = len(x0)
    pts = [list(x0)]
    for i in range(n):
        p = list(x0)
        p[i] += step
        pts.append(p)
    vals = [f(p) for p in pts]
    for _ in range(max_iter):
        order = sorted(range(n + 1), key=vals.__getitem__)
        pts, vals = [pts[i] for i in order], [vals[i] for i in order]
        spread = max(abs(pts[i][j] - pts[0][j]) for i in range(1, n + 1) for j in range(n))
        if vals[-1] - vals[0] <= ftol * (1 + abs(vals[0])) and spread <= xtol:
            break
        worst = pts[-1]
        c = [sum(p[j] for p in pts[:-1]) / n for j in range(n)]
        xr = [c[j] + (c[j] - worst[j]) for j in range(n)]
        fr = f(xr)
        if vals[0] <= fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        elif fr < vals[0]:
            xe = [c[j] + 2 * (c[j] - worst[j]) for j in range(n)]
            fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        else:
            ref, fref = (xr, fr) if fr < vals[-1] else (worst, vals[-1])
            xc = [c[j] + 0.5 * (ref[j] - c[j]) for j in range(n)]
            fc = f(xc)
            if fc < min(fref, vals[-1]):
                pts[-1], vals[-1] = xc, fc
            else:  # shrink towards the best vertex
                best = pts[0]
                for i in range(1, n + 1):
                    pts[i] = [best[j] + 0.5 * (pts[i][j] - best[j]) for j in range(n)]
                    vals[i] = f(pts[i])
    i = min(range(n + 1), key=vals.__getitem__)
    return pts[i], vals[i]


@dataclass(frozen=True)
class Param:
    name: str
    lo: float
    hi: float
    log: bool = False

    def decode(self, u: float) -> float:
        s = 1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, u))))
        if self.log:
            a, b = math.log(self.lo), math.log(self.hi)
            return math.exp(a + (b - a) * s)
        return self.lo + (self.hi - self.lo) * s

    def encode(self, p: float) -> float:
        if self.log:
            a, b = math.log(self.lo), math.log(self.hi)
            frac = (math.log(max(p, self.lo)) - a) / (b - a)
        else:
            frac = (p - self.lo) / (self.hi - self.lo)
        frac = min(1 - 1e-6, max(1e-6, frac))
        return math.log(frac / (1 - frac))


def _safe(fn):
    def wrapped(x):
        try:
            v = fn(x)
        except (OverflowError, ZeroDivisionError, ValueError):
            return 1e30
        return v if math.isfinite(v) else 1e30
    return wrapped


def fit_bounded(loss: Callable[[list[float]], float], params: Sequence[Param],
                extra_starts: Sequence[Sequence[float]] = (), top_k: int = 3):
    """Minimise ``loss(param_values)`` inside the parameter bounds. Returns (values, loss)."""
    k = len(params)
    levels = (0.2, 0.5, 0.8) if k <= 3 else (0.3, 0.7)
    starts = [[math.log(f / (1 - f)) for f in combo] for combo in itertools.product(levels, repeat=k)]
    for s in extra_starts:
        starts.append([p.encode(v) for p, v in zip(params, s)])

    obj = _safe(lambda u: loss([p.decode(ui) for p, ui in zip(params, u)]))
    best = None
    for u0 in sorted(starts, key=obj)[:top_k]:
        u, val = nelder_mead(obj, u0)
        if best is None or val < best[1]:
            best = (u, val)
    return [p.decode(ui) for p, ui in zip(params, best[0])], best[1]


def refine(loss, params: Sequence[Param], start_values: Sequence[float]):
    """Single warm-started local fit (used by the bootstrap)."""
    obj = _safe(lambda u: loss([p.decode(ui) for p, ui in zip(params, u)]))
    u, val = nelder_mead(obj, [p.encode(v) for p, v in zip(params, start_values)], step=0.2, max_iter=1500)
    return [p.decode(ui) for p, ui in zip(params, u)], val
