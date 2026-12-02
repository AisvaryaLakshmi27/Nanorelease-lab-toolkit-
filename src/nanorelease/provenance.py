"""Reproducibility receipts.

Every analysis returns a receipt: SHA-256 of the canonical inputs, SHA-256 of the canonical
outputs, and the software version. Anyone can re-run the same inputs and confirm the outputs are
byte-for-byte identical, which is how a result in a notebook becomes a result you can audit.
"""
from __future__ import annotations

import hashlib
import json

from . import __version__


def _round(o):
    if isinstance(o, float):
        return float(f"{o:.9g}")
    if isinstance(o, dict):
        return {k: _round(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_round(v) for v in o]
    return o


def digest(obj) -> str:
    blob = json.dumps(_round(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def make_receipt(kind: str, inputs: dict, result: dict) -> dict:
    i, o = digest(inputs), digest(result)
    rid = hashlib.sha256(f"{__version__}|{kind}|{i}|{o}".encode()).hexdigest()[:32]
    return {"id": rid, "version": __version__, "kind": kind, "input_sha256": i, "output_sha256": o}
