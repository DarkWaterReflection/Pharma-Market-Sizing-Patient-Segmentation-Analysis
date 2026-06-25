"""Treatment pattern analysis.

Derives, from provider-aggregated utilization: class-level utilization trends,
provider prescribing concentration, an adherence proxy (claims-per-beneficiary
as an MPR-style intensity signal), and a treatment-pathway flow suitable for a
Sankey diagram. Continuity-based persistence is approximated, not measured, and
is labeled as such (public data lacks fill-level longitudinal linkage).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pharma_mi.common.config import TherapeuticAreaConfig
from pharma_mi.common.logging import get_logger

log = get_logger(__name__)


@dataclass
class TreatmentResult:
    utilization_trend: pd.DataFrame     # year x drug_class -> benes, claims, adherence proxy
    provider_insights: pd.DataFrame     # provider_type -> share, concentration
    pathway: pd.DataFrame               # source -> target -> value (Sankey)


def analyze_treatment(prescriber: pd.DataFrame, ta: TherapeuticAreaConfig) -> TreatmentResult:
    """Compute utilization trends, provider insights, and a pathway flow."""
    df = prescriber.copy()

    # --- Class utilization trend + adherence proxy --------------------------
    trend = (
        df.groupby(["year", "drug_class"], as_index=False)
        .agg(beneficiary_count=("beneficiary_count", "sum"), claim_count=("claim_count", "sum"))
    )
    trend["adherence_proxy"] = (trend["claim_count"] / trend["beneficiary_count"]).round(2)

    # --- Provider prescribing behavior --------------------------------------
    prov = (
        df.groupby("provider_type", as_index=False)["beneficiary_count"].sum()
    )
    prov["share"] = (prov["beneficiary_count"] / prov["beneficiary_count"].sum()).round(3)
    # Herfindahl concentration of beneficiaries across individual prescribers.
    npi_mass = df.groupby("npi")["beneficiary_count"].sum()
    shares = npi_mass / npi_mass.sum()
    hhi = float((shares**2).sum())
    prov["prescriber_hhi"] = round(hhi, 4)

    # --- Treatment pathway (Sankey): naive -> class -> persistence outcome ---
    target = ta.target_class
    latest = df[df.year == df.year.max()]
    class_benes = float(latest.loc[latest.drug_class == target, "beneficiary_count"].sum())
    other_benes = float(latest.loc[latest.drug_class != target, "beneficiary_count"].sum())
    total = class_benes + other_benes if (class_benes + other_benes) > 0 else 1.0

    # Illustrative persistence split anchored to the adherence proxy.
    adh = float(trend.loc[trend.drug_class == target, "adherence_proxy"].mean() or 5.0)
    persistent = min(0.85, 0.45 + adh / 20.0)
    pathway = pd.DataFrame(
        [
            {"source": "Diagnosed & Treated", "target": ta.drug_classes[target]["label"], "value": round(class_benes)},
            {"source": "Diagnosed & Treated", "target": "Other classes", "value": round(other_benes)},
            {"source": ta.drug_classes[target]["label"], "target": "Persistent (>=12mo proxy)", "value": round(class_benes * persistent)},
            {"source": ta.drug_classes[target]["label"], "target": "Discontinued/Switched (proxy)", "value": round(class_benes * (1 - persistent))},
        ]
    )

    log.info("treatment.done", classes=trend.drug_class.nunique(), hhi=round(hhi, 4))
    return TreatmentResult(utilization_trend=trend, provider_insights=prov, pathway=pathway)
