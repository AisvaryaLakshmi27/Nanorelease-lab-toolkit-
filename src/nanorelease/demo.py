"""Deterministic SYNTHETIC demo datasets (fixed seed). They are generated from known models so the
toolkit's ability to recover the truth can be demonstrated and tested. They are NOT real measurements."""
from __future__ import annotations

import math
import random

from .doseresponse import logistic4

TIMES_H = [0, 0.5, 1, 2, 4, 8, 12, 24, 48, 72]
CONCS_UM = [0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100]


def _csv(header: str, xs, rows) -> str:
    lines = ["# SYNTHETIC demo data (generated with a fixed seed)", header]
    lines += [",".join([f"{x:g}"] + [f"{v:.2f}" for v in r]) for x, r in zip(xs, rows)]
    return "\n".join(lines) + "\n"


def _release(seed, fn, sd=1.4):
    rnd = random.Random(seed)
    return _csv("time_h,rep1,rep2,rep3", TIMES_H,
                [[max(0.0, fn(t) + rnd.gauss(0, sd)) if t else 0.0 for _ in range(3)] for t in TIMES_H])


def _dose(seed, ic50, hill, bottom=4.0, top=100.0, sd=2.5):
    rnd = random.Random(seed)
    return _csv("conc_uM,rep1,rep2,rep3", CONCS_UM,
                [[logistic4(math.log10(c), bottom, top, math.log10(ic50), hill) + rnd.gauss(0, sd) for _ in range(3)]
                 for c in CONCS_UM])


DATASETS = {
    "release_ph74": lambda: _release(1, lambda t: 28 * (1 - math.exp(-0.06 * t))),
    "release_ph55": lambda: _release(2, lambda t: 92 * (1 - math.exp(-((t / 9) ** 1.35)))),
    "dose_free_target": lambda: _dose(3, ic50=8.0, hill=1.1),
    "dose_nano_target": lambda: _dose(4, ic50=1.5, hill=1.3),
    "dose_free_normal": lambda: _dose(5, ic50=12.0, hill=1.0),
    "dose_nano_normal": lambda: _dose(6, ic50=45.0, hill=1.2),
}
