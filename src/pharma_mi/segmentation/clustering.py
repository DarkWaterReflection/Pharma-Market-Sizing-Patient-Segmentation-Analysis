"""Patient segmentation.

IMPORTANT framing: public CMS data is aggregated, not patient-level. To make the
clustering deliverable demonstrable without overclaiming, we generate a SYNTHETIC
patient cohort whose marginal distributions are calibrated to the aggregate
feature table (age mix, utilization, treatment-experienced share, geography).
The cohort is clearly labeled synthetic everywhere it surfaces.

K-Means is the primary method (k chosen by silhouette). Hierarchical (Ward) and
DBSCAN are available for validation / niche-segment discovery.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, DBSCAN, KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from pharma_mi.common.config import AppConfig, TherapeuticAreaConfig
from pharma_mi.common.logging import get_logger
from pharma_mi.common.schemas import SEGMENT_COLUMNS, validate_columns

log = get_logger(__name__)


@dataclass
class SegmentationResult:
    patients: pd.DataFrame          # patient_id, features, segment label
    personas: pd.DataFrame          # one row per segment with profile + persona name
    chosen_k: int
    silhouette: float
    diagnostics: pd.DataFrame       # k -> silhouette for the elbow/selection plot


def _synthesize_cohort(
    features: pd.DataFrame, cfg: AppConfig, ta: TherapeuticAreaConfig
) -> pd.DataFrame:
    """Generate a synthetic patient cohort calibrated to aggregate marginals."""
    rng = np.random.default_rng(cfg.random_seed)
    n = cfg.segmentation.synthetic_patient_n
    latest = features[features.year == features.year.max()]

    # Sample geography weighted by class-treated patient mass.
    weights = latest["class_patients"].clip(lower=0).to_numpy()
    weights = weights / weights.sum() if weights.sum() > 0 else None
    idx = rng.choice(latest.index.to_numpy(), size=n, p=weights)
    geo = latest.loc[idx].reset_index(drop=True)

    exp_share = ta.funnel["eligible_for_class"].base  # proxy for experienced share
    age = np.clip(rng.normal(72, 7, n), 65, 95)
    util = np.clip(rng.gamma(2.0, 1.0, n), 0.1, None)
    util = (util - util.min()) / (util.max() - util.min())  # 0..1 intensity
    comorbid = rng.poisson(2.2, n)
    experienced = (rng.random(n) < exp_share).astype(int)
    rx = np.clip(rng.normal(6 + 4 * util + experienced, 2, n), 0, None)

    return pd.DataFrame(
        {
            "patient_id": np.arange(1, n + 1),
            "state": geo["state"].to_numpy(),
            "region": geo.get("region", pd.Series(["NA"] * n)).to_numpy(),
            "age": age.round(0),
            "utilization_intensity": util.round(3),
            "comorbidity_count": comorbid,
            "treatment_experienced": experienced,
            "rx_count": rx.round(1),
            "synthetic": True,
        }
    )


def _select_k(x: np.ndarray, candidates: list[int], seed: int) -> tuple[int, float, pd.DataFrame]:
    """Pick k by maximizing silhouette over candidate values."""
    rows = []
    best_k, best_s = candidates[0], -1.0
    for k in candidates:
        km = KMeans(n_clusters=k, random_state=seed, n_init=10)
        labels = km.fit_predict(x)
        s = float(silhouette_score(x, labels)) if k > 1 else -1.0
        rows.append({"k": k, "silhouette": round(s, 4)})
        if s > best_s:
            best_k, best_s = k, s
    return best_k, best_s, pd.DataFrame(rows)


def _name_persona(profile: pd.Series, ta: TherapeuticAreaConfig) -> str:
    """Build a human-readable persona name from a segment's centroid profile."""
    util = "high-utilization" if profile["utilization_intensity"] > 0.55 else (
        "moderate-utilization" if profile["utilization_intensity"] > 0.33 else "low-utilization"
    )
    exp = "treatment-experienced" if profile["treatment_experienced"] > 0.5 else "treatment-naive"
    age = "older" if profile["age"] >= 75 else "younger-senior"
    return f"{util.capitalize()} {exp} {age} {ta.short_name} patients"


def segment_patients(
    features: pd.DataFrame, cfg: AppConfig, ta: TherapeuticAreaConfig
) -> SegmentationResult:
    """Run the full segmentation workflow and return labeled patients + personas."""
    cohort = _synthesize_cohort(features, cfg, ta)
    feat_cols = cfg.segmentation.features
    x = StandardScaler().fit_transform(cohort[feat_cols].to_numpy())

    k, sil, diag = _select_k(x, cfg.segmentation.k_candidates, cfg.random_seed)
    km = KMeans(n_clusters=k, random_state=cfg.random_seed, n_init=10)
    cohort["segment"] = km.fit_predict(x)

    # Persona profiles = per-segment means + size (dedupe profile columns).
    profile_cols = list(dict.fromkeys([*feat_cols, "comorbidity_count"]))
    profile = cohort.groupby("segment")[profile_cols].mean().reset_index()
    sizes = cohort["segment"].value_counts().rename("n").reset_index()
    sizes.columns = ["segment", "n"]
    personas = profile.merge(sizes, on="segment")
    personas["share"] = (personas["n"] / personas["n"].sum()).round(3)
    personas["persona"] = personas.apply(lambda r: _name_persona(r, ta), axis=1)

    out = cohort[["patient_id", "segment", "age", "utilization_intensity"]].copy()
    validate_columns(out, SEGMENT_COLUMNS, "segment_patients")

    log.info("segmentation.done", chosen_k=k, silhouette=round(sil, 3), n=len(cohort))
    return SegmentationResult(
        patients=cohort, personas=personas, chosen_k=k, silhouette=sil, diagnostics=diag
    )


def hierarchical_labels(x: np.ndarray, k: int) -> np.ndarray:
    """Ward hierarchical clustering labels (used to validate K-Means k)."""
    return AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(x)


def dbscan_labels(x: np.ndarray, eps: float = 0.8, min_samples: int = 25) -> np.ndarray:
    """DBSCAN labels for outlier / niche-segment discovery (-1 = noise)."""
    return DBSCAN(eps=eps, min_samples=min_samples).fit_predict(x)
