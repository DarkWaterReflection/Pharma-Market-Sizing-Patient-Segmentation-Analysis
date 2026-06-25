"""Synthetic CMS-shaped fixture generator.

Produces small, realistic, fully-reproducible tables that mirror the schema and
statistical character of public CMS releases (provider/geography aggregated,
annual cadence, small-cell suppression). Geographic variation, drug-class mix,
and a growth trend are injected so that every downstream module has real signal
to analyze. Calibrated to literature-anchored marginals from the therapeutic-area
config so the apportioned patient estimates are plausible.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from pharma_mi.common.config import AppConfig, TherapeuticAreaConfig
from pharma_mi.common.logging import get_logger

log = get_logger(__name__)

# A compact but representative geography frame: state abbr, FIPS, region, and a
# per-capita "demand multiplier" that creates genuine geographic variation.
_STATES = [
    ("AL", "01", "South", 1.18), ("AK", "02", "West", 0.82), ("AZ", "04", "West", 1.05),
    ("AR", "05", "South", 1.20), ("CA", "06", "West", 0.92), ("CO", "08", "West", 0.85),
    ("CT", "09", "Northeast", 0.90), ("DE", "10", "South", 1.02), ("DC", "11", "South", 0.95),
    ("FL", "12", "South", 1.12), ("GA", "13", "South", 1.15), ("HI", "15", "West", 0.80),
    ("ID", "16", "West", 0.98), ("IL", "17", "Midwest", 1.00), ("IN", "18", "Midwest", 1.10),
    ("IA", "19", "Midwest", 1.02), ("KS", "20", "Midwest", 1.04), ("KY", "21", "South", 1.22),
    ("LA", "22", "South", 1.25), ("ME", "23", "Northeast", 0.96), ("MD", "24", "South", 0.94),
    ("MA", "25", "Northeast", 0.86), ("MI", "26", "Midwest", 1.08), ("MN", "27", "Midwest", 0.88),
    ("MS", "28", "South", 1.28), ("MO", "29", "Midwest", 1.12), ("MT", "30", "West", 0.93),
    ("NE", "31", "Midwest", 1.00), ("NV", "32", "West", 1.06), ("NH", "33", "Northeast", 0.89),
    ("NJ", "34", "Northeast", 0.97), ("NM", "35", "West", 1.10), ("NY", "36", "Northeast", 0.93),
    ("NC", "37", "South", 1.14), ("ND", "38", "Midwest", 0.99), ("OH", "39", "Midwest", 1.11),
    ("OK", "40", "South", 1.21), ("OR", "41", "West", 0.87), ("PA", "42", "Northeast", 1.05),
    ("RI", "44", "Northeast", 0.92), ("SC", "45", "South", 1.19), ("SD", "46", "Midwest", 1.00),
    ("TN", "47", "South", 1.20), ("TX", "48", "South", 1.09), ("UT", "49", "West", 0.78),
    ("VT", "50", "Northeast", 0.90), ("VA", "51", "South", 1.03), ("WA", "53", "West", 0.86),
    ("WV", "54", "South", 1.30), ("WI", "55", "Midwest", 0.95), ("WY", "56", "West", 0.97),
]

_PROVIDER_TYPES = ["Endocrinology", "Internal Medicine", "Family Practice", "Nurse Practitioner"]


def _state_frame(n_states: int) -> pd.DataFrame:
    rows = _STATES[:n_states]
    return pd.DataFrame(rows, columns=["state", "state_fips", "region", "demand_mult"])


def generate(cfg: AppConfig, ta: TherapeuticAreaConfig) -> dict[str, pd.DataFrame]:
    """Generate the full set of CMS-shaped fixtures.

    Returns a dict of standardized DataFrames keyed by logical source name:
    ``prescriber``, ``prevalence``, ``acs_population``, ``fips``.
    """
    rng = np.random.default_rng(cfg.random_seed)
    sc = cfg.synthetic
    states = _state_frame(sc.n_states)
    years = list(range(sc.base_year, sc.base_year + sc.n_years))
    base_prev = ta.funnel["diagnosed_prevalence"].base
    target = ta.target_class
    classes = list(ta.drug_classes.keys())

    # --- ACS population denominators (65+ by state), stable across years -----
    pop_base = rng.integers(120_000, 2_400_000, size=len(states))
    acs = states.assign(pop_at_risk=pop_base)[["state", "state_fips", "region", "pop_at_risk"]]

    # --- Chronic-conditions prevalence (state x condition x year) -----------
    prev_rows = []
    for _, s in states.iterrows():
        # State prevalence varies around the base by demand multiplier + noise.
        s_prev = np.clip(base_prev * s.demand_mult * rng.normal(1.0, 0.03), 0.18, 0.40)
        pop = int(acs.loc[acs.state == s.state, "pop_at_risk"].iloc[0])
        for y in years:
            drift = 1.0 + 0.006 * (y - sc.base_year)  # slow rise in prevalence
            prev_rows.append(
                {
                    "state": s.state,
                    "condition": ta.short_name,
                    "year": y,
                    "prevalence": round(float(s_prev * drift), 4),
                    "pop_at_risk": pop,
                }
            )
    prevalence = pd.DataFrame(prev_rows)

    # --- Part D prescriber-style rows (npi x class x year) ------------------
    presc_rows = []
    npi_counter = 1_000_000_000
    for _, s in states.iterrows():
        s_prev = float(prevalence.loc[prevalence.state == s.state, "prevalence"].mean())
        pop = int(acs.loc[acs.state == s.state, "pop_at_risk"].iloc[0])
        diagnosed = pop * s_prev
        for _p in range(sc.providers_per_state):
            npi_counter += 1
            ptype = rng.choice(_PROVIDER_TYPES, p=[0.12, 0.40, 0.33, 0.15])
            county_fips = f"{s.state_fips}{rng.integers(1, 200):03d}"
            # Each provider serves a slice of the diagnosed pool.
            panel = max(11, int(rng.gamma(2.0, diagnosed / (sc.providers_per_state * 40))))
            for y in years:
                growth = (1.0 + 0.04 * (y - sc.base_year)) * rng.normal(1.0, 0.05)
                for cls in classes:
                    # Target class adoption rises faster (launch dynamic).
                    if cls == target:
                        share = 0.18 * (1.0 + 0.10 * (y - sc.base_year))
                    else:
                        share = 0.30
                    benes = int(panel * share * growth * rng.normal(1.0, 0.10))
                    if benes <= 0:
                        continue
                    claims = int(benes * rng.uniform(3.0, 9.0))
                    presc_rows.append(
                        {
                            "npi": npi_counter,
                            "state": s.state,
                            "county_fips": county_fips,
                            "provider_type": ptype,
                            "drug_class": cls,
                            "year": y,
                            "beneficiary_count": benes,
                            "claim_count": claims,
                        }
                    )
    prescriber = pd.DataFrame(presc_rows)

    # Apply CMS small-cell suppression: counts below threshold are masked.
    thr = sc.suppression_threshold
    prescriber["suppressed"] = prescriber["beneficiary_count"] < thr
    prescriber.loc[prescriber["suppressed"], ["beneficiary_count", "claim_count"]] = np.nan

    fips = states[["state", "state_fips", "region"]].copy()

    log.info(
        "synthetic.generated",
        states=len(states),
        years=len(years),
        prescriber_rows=len(prescriber),
        suppressed=int(prescriber["suppressed"].sum()),
    )
    return {
        "prescriber": prescriber,
        "prevalence": prevalence,
        "acs_population": acs,
        "fips": fips,
    }
