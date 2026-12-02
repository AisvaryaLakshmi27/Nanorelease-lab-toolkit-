"""Single entry point: every analysis (CLI, API, dashboard) goes through ``run``."""
from __future__ import annotations

from .doseresponse import fit_dose_response
from .errors import ValidationError
from .formulation import compare_arms, encapsulation
from .kinetics import fit_release
from .provenance import make_receipt
from .series import load_series
from .simulate import design_space, simulate


def _release_fit(inputs: dict) -> dict:
    return fit_release(load_series(inputs, min_points=4, label="release data"))


def _dose_response(inputs: dict) -> dict:
    s = load_series(inputs, min_points=5, allow_zero_x=True, label="dose-response data")
    return fit_dose_response(s, n_boot=int(inputs.get("n_boot", 200)))


def _formulation_compare(inputs: dict) -> dict:
    arms = inputs.get("arms")
    allowed = {"free_target", "nano_target", "free_normal", "nano_normal"}
    if not isinstance(arms, dict) or len(arms) < 2 or not set(arms) <= allowed:
        raise ValidationError(f"'arms' must contain at least two of {sorted(allowed)}")
    n_boot = int(inputs.get("n_boot", 100))
    fits = {name: fit_dose_response(load_series(data, 5, label=name), n_boot=n_boot) for name, data in sorted(arms.items())}
    return {"arms": fits, "comparison": compare_arms(fits)}


def _encapsulation(inputs: dict) -> dict:
    return encapsulation(inputs.get("total_drug_mg"), inputs.get("free_drug_mg"), inputs.get("nanoparticle_mass_mg"))


ANALYSES = {
    "release_fit": _release_fit,
    "dose_response": _dose_response,
    "formulation_compare": _formulation_compare,
    "simulate_release": simulate,
    "design_space": design_space,
    "encapsulation": _encapsulation,
}


def run(kind: str, inputs: dict) -> dict:
    if kind not in ANALYSES:
        raise ValidationError(f"unknown analysis {kind!r}; choose from {sorted(ANALYSES)}")
    if not isinstance(inputs, dict):
        raise ValidationError("inputs must be an object")
    result = ANALYSES[kind](inputs)
    return {"kind": kind, "result": result, "receipt": make_receipt(kind, inputs, result)}


def verify(receipt: dict, kind: str, inputs: dict) -> dict:
    """Re-run the analysis and check it reproduces the receipt exactly."""
    again = run(kind, inputs)["receipt"]
    checks = {
        "inputs_match": again["input_sha256"] == receipt.get("input_sha256"),
        "outputs_match": again["output_sha256"] == receipt.get("output_sha256"),
        "version_match": again["version"] == receipt.get("version"),
    }
    return {"valid": all(checks.values()), "checks": checks}
