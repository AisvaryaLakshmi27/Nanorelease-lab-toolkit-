"""Formulation metrics for drug-loaded nanoparticles, plus arm-vs-arm comparison."""
from __future__ import annotations

from .errors import ValidationError
from .series import _num, sig


def encapsulation(total_drug_mg, free_drug_mg, nanoparticle_mass_mg) -> dict:
    total = _num(total_drug_mg, "total_drug_mg")
    free = _num(free_drug_mg, "free_drug_mg")
    npm = _num(nanoparticle_mass_mg, "nanoparticle_mass_mg")
    if total <= 0 or npm <= 0 or free < 0 or free > total:
        raise ValidationError("need total_drug_mg > 0, nanoparticle_mass_mg > 0 and 0 <= free_drug_mg <= total_drug_mg")
    encapsulated = total - free
    return {
        "encapsulated_drug_mg": sig(encapsulated),
        "encapsulation_efficiency_pct": sig(100 * encapsulated / total),
        "loading_capacity_pct": sig(100 * encapsulated / npm),
    }


def compare_arms(fits: dict[str, dict]) -> dict:
    """Derive potency shift and selectivity from fitted arms.

    Arm names: free_target / nano_target (cancer cells or microbes) and
               free_normal / nano_normal (healthy mammalian cells).
    """
    ic = {k: v["ic50"] for k, v in fits.items()}
    out: dict = {"ic50": ic, "notes": []}
    if "free_target" in ic and "nano_target" in ic:
        fold = ic["free_target"] / ic["nano_target"]
        out["potency_fold_improvement"] = sig(fold)
        out["notes"].append(f"Nanoparticle formulation is {fold:.1f}× {'more' if fold >= 1 else 'less'} potent on target cells.")
    si = {}
    for form in ("free", "nano"):
        if f"{form}_target" in ic and f"{form}_normal" in ic:
            si[form] = ic[f"{form}_normal"] / ic[f"{form}_target"]
    if si:
        out["selectivity_index"] = {k: sig(v) for k, v in si.items()}
        out["notes"].append("Selectivity index = IC50(normal) / IC50(target); higher means safer.")
    if "free" in si and "nano" in si:
        gain = si["nano"] / si["free"]
        out["selectivity_gain"] = sig(gain)
        out["notes"].append(f"Encapsulation changes the selectivity index {gain:.1f}×.")
    return out
