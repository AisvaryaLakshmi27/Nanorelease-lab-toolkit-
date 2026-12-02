"""Mechanistic simulation of stimulus-responsive (pH-triggered) release, and a design-space search.

Compartments (fractions of the loaded dose D0):
    Dnp    drug still inside the nanoparticle
    Dfree  drug released into the medium
    Dcl    drug cleared / degraded

    dDnp/dt   = -k(pH) * Dnp
    dDfree/dt =  k(pH) * Dnp - k_clear * Dfree
    dDcl/dt   =  k_clear * Dfree

    k(pH) = k_min + (k_max - k_min) / (1 + 10^(steepness * (pH - pH50)))

An acid-labile linker or polymer makes k large below ``pH50`` (tumour / endosome / lysosome,
pH 5-6.5) and small at blood pH 7.4. The ODE is integrated with RK4 and mass conservation is
reported; the same release has a closed form, which the design-space search uses for speed and
the test-suite uses to validate the integrator.
"""
from __future__ import annotations

import math

from .errors import ValidationError
from .kinetics import crossing
from .series import _num, sig


def k_release(ph: float, k_min: float, k_max: float, ph50: float, steepness: float) -> float:
    return k_min + (k_max - k_min) / (1 + 10 ** (steepness * (ph - ph50)))


def release_pct_closed_form(k: float, t: float, burst_pct: float = 0.0) -> float:
    b = burst_pct / 100
    return 100 * (b + (1 - b) * (1 - math.exp(-k * t)))


def _rk4(state, k_rel, k_clear, h):
    def d(s):
        return (-k_rel * s[0], k_rel * s[0] - k_clear * s[1], k_clear * s[1])

    def add(s, v, c):
        return tuple(a + c * b for a, b in zip(s, v))

    a = d(state)
    b = d(add(state, a, h / 2))
    c = d(add(state, b, h / 2))
    e = d(add(state, c, h))
    return tuple(s + h / 6 * (a_ + 2 * b_ + 2 * c_ + e_) for s, a_, b_, c_, e_ in zip(state, a, b, c, e))


def _bounded(v, name, lo, hi):
    v = _num(v, name)
    if not lo <= v <= hi:
        raise ValidationError(f"{name} must be between {lo} and {hi}")
    return v


def simulate(inputs: dict) -> dict:
    ph_values = inputs.get("ph_values", [7.4, 6.5, 5.5])
    if not isinstance(ph_values, list) or not 1 <= len(ph_values) <= 6:
        raise ValidationError("ph_values must be a list of 1-6 pH values")
    ph_values = [_bounded(p, "pH", 2, 10) for p in ph_values]
    k_min = _bounded(inputs.get("k_min", 0.005), "k_min", 0, 5)
    k_max = _bounded(inputs.get("k_max", 0.3), "k_max", 0, 5)
    ph50 = _bounded(inputs.get("ph50", 6.2), "ph50", 3, 9)
    steep = _bounded(inputs.get("steepness", 2.0), "steepness", 0.1, 10)
    burst = _bounded(inputs.get("burst_pct", 5.0), "burst_pct", 0, 60)
    k_clear = _bounded(inputs.get("k_clear", 0.2), "k_clear", 0, 5)
    hours = _bounded(inputs.get("hours", 48), "hours", 1, 168)
    if k_min > k_max:
        raise ValidationError("k_min must not exceed k_max")

    steps_per_sample, h = 20, 0.025  # sample every 0.5 h
    n_samples = int(hours / 0.5)
    ref_t = min(24.0, n_samples * 0.5)
    curves, worst_err = [], 0.0
    for ph in ph_values:
        k = k_release(ph, k_min, k_max, ph50, steep)
        state = (1 - burst / 100, burst / 100, 0.0)
        cum, free = [(0.0, 100 - 100 * state[0])], [(0.0, 100 * state[1])]
        for i in range(1, n_samples + 1):
            for _ in range(steps_per_sample):
                state = _rk4(state, k, k_clear, h)
            worst_err = max(worst_err, abs(sum(state) - 1.0))
            cum.append((i * 0.5, 100 * (1 - state[0])))
            free.append((i * 0.5, 100 * state[1]))
        ref = next(v for t, v in cum if abs(t - ref_t) < 1e-9)
        curves.append({
            "ph": ph, "k_release_per_h": sig(k),
            "release_curve": [[t, sig(v)] for t, v in cum],
            "free_drug_curve": [[t, sig(v)] for t, v in free],
            "release_at_ref_pct": sig(ref),
            "t50_h": sig(crossing([t for t, _ in cum], [v for _, v in cum], 50.0)),
        })
    out = {"reference_time_h": ref_t, "curves": curves, "mass_balance_max_error": sig(worst_err, 3)}
    if len(curves) > 1:
        lo = min(curves, key=lambda c: c["ph"])
        hi = max(curves, key=lambda c: c["ph"])
        sel = lo["release_at_ref_pct"] / max(hi["release_at_ref_pct"], 1e-9)
        out["selectivity"] = {
            "target_ph": lo["ph"], "blood_ph": hi["ph"],
            "release_target_pct": lo["release_at_ref_pct"], "leak_blood_pct": hi["release_at_ref_pct"],
            "ratio": sig(sel),
        }
        out["summary"] = (f"At {ref_t:g} h: {lo['release_at_ref_pct']:.0f}% released at pH {lo['ph']:g} versus "
                          f"{hi['release_at_ref_pct']:.0f}% at pH {hi['ph']:g} ({sel:.1f}× selectivity).")
    return out


def design_space(inputs: dict) -> dict:
    """Find formulation parameters meeting a release-at-target / leakage-in-blood specification."""
    target_ph = _bounded(inputs.get("target_ph", 5.5), "target_ph", 3, 9)
    blood_ph = _bounded(inputs.get("blood_ph", 7.4), "blood_ph", 3, 9)
    t = _bounded(inputs.get("time_h", 24), "time_h", 1, 168)
    max_leak = _bounded(inputs.get("max_leak_pct", 10), "max_leak_pct", 0, 100)
    min_rel = _bounded(inputs.get("min_release_pct", 60), "min_release_pct", 0, 100)
    k_min = _bounded(inputs.get("k_min", 0.002), "k_min", 0, 1)
    burst = _bounded(inputs.get("burst_pct", 3), "burst_pct", 0, 60)
    grid_ph50 = [5.0 + 0.25 * i for i in range(9)]
    grid_steep = [0.5, 1, 1.5, 2, 3, 4]
    grid_kmax = [0.05, 0.1, 0.2, 0.3, 0.5, 0.8, 1.2]
    cands = []
    for p50 in grid_ph50:
        for st in grid_steep:
            for km in grid_kmax:
                leak = release_pct_closed_form(k_release(blood_ph, k_min, km, p50, st), t, burst)
                rel = release_pct_closed_form(k_release(target_ph, k_min, km, p50, st), t, burst)
                cands.append({"ph50": p50, "steepness": st, "k_max_per_h": km,
                              "release_target_pct": rel, "leak_blood_pct": leak,
                              "selectivity": rel / max(leak, 1e-9),
                              "feasible": leak <= max_leak and rel >= min_rel})
    feas = sorted((c for c in cands if c["feasible"]), key=lambda c: -c["selectivity"])
    top = [{k: (sig(v) if isinstance(v, float) else v) for k, v in c.items()} for c in feas[:5]]
    return {"evaluated": len(cands), "feasible": len(feas), "top_designs": top,
            "spec": {"target_ph": target_ph, "blood_ph": blood_ph, "time_h": t,
                     "max_leak_pct": max_leak, "min_release_pct": min_rel},
            "summary": (f"{len(feas)} of {len(cands)} candidate designs meet the spec."
                        if feas else "No candidate meets the spec; relax the leakage or release limit.")}
