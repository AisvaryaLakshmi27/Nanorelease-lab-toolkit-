"""Turn CSV text or JSON arrays into a validated, replicate-aware ``Series``."""
from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass

from .errors import ValidationError


def sig(x, digits: int = 6):
    """Round to significant digits so outputs (and their hashes) are stable and readable."""
    if x is None or isinstance(x, bool) or not isinstance(x, (int, float)):
        return x
    return float(f"{x:.{digits}g}")


@dataclass
class Series:
    x: list[float]
    mean: list[float]
    sd: list[float]
    n: list[int]


def _num(v, what: str) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise ValidationError(f"{what} must be a number") from None
    if not math.isfinite(f):
        raise ValidationError(f"{what} must be finite")
    return f


def parse_csv(text: str) -> tuple[list[float], list[list[float]]]:
    """First column = x (time or concentration); remaining columns = replicate measurements."""
    if not isinstance(text, str) or not text.strip():
        raise ValidationError("csv is empty")
    xs: list[float] = []
    reps: list[list[float]] = []
    for no, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        cells = [c.strip() for c in re.split(r"[,;\t]", line)]
        try:
            x = float(cells[0])
        except ValueError:
            if not xs:
                continue  # header row
            raise ValidationError(f"line {no}: first column must be numeric") from None
        vals = [_num(c, f"line {no}") for c in cells[1:] if c != ""]
        if not vals:
            raise ValidationError(f"line {no}: no measurements")
        xs.append(_num(x, f"line {no}"))
        reps.append(vals)
    return xs, reps


def load_series(inputs: dict, min_points: int, *, allow_zero_x: bool = True, label: str = "data") -> Series:
    if not isinstance(inputs, dict):
        raise ValidationError(f"{label}: expected an object")
    if "csv" in inputs:
        xs, reps = parse_csv(inputs["csv"])
    else:
        xs, reps = inputs.get("x"), inputs.get("replicates")
        if not isinstance(xs, list) or not isinstance(reps, list) or len(xs) != len(reps):
            raise ValidationError(f"{label}: provide 'csv', or equal-length 'x' and 'replicates' lists")
        xs = [_num(v, "x") for v in xs]
        reps = [[_num(v, "replicate") for v in (r if isinstance(r, list) else [r])] for r in reps]
    merged: dict[float, list[float]] = {}
    for x, r in zip(xs, reps):
        if x < 0 or (x == 0 and not allow_zero_x):
            raise ValidationError(f"{label}: x must be {'>= 0' if allow_zero_x else '> 0'}")
        merged.setdefault(x, []).extend(r)
    if len(merged) < min_points:
        raise ValidationError(f"{label}: need at least {min_points} distinct x values, got {len(merged)}")
    ordered = sorted(merged.items())
    return Series(
        x=[x for x, _ in ordered],
        mean=[statistics.fmean(v) for _, v in ordered],
        sd=[statistics.stdev(v) if len(v) > 1 else 0.0 for _, v in ordered],
        n=[len(v) for _, v in ordered],
    )
