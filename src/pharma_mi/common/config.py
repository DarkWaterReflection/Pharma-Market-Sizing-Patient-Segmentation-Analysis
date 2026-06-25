"""Typed configuration loading.

Configuration is code: all tunable parameters live in YAML under ``config/`` and
are validated into Pydantic models here so that downstream modules consume a typed
contract rather than loose dicts.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field


def project_root() -> Path:
    """Return the repository root (three parents up from this file)."""
    return Path(__file__).resolve().parents[3]


class Paths(BaseModel):
    data_raw: str
    data_interim: str
    data_processed: str
    data_reference: str
    reports: str
    figures: str


class LoggingConfig(BaseModel):
    # ``json_logs`` is exposed under the YAML key ``json`` via alias to avoid
    # shadowing pydantic's BaseModel.json attribute.
    model_config = ConfigDict(populate_by_name=True)

    level: str = "INFO"
    json_logs: bool = Field(default=False, alias="json")


class SyntheticConfig(BaseModel):
    n_states: int = 51
    providers_per_state: int = 40
    base_year: int = 2019
    n_years: int = 5
    suppression_threshold: int = 11


class MarketSizingConfig(BaseModel):
    monte_carlo_iterations: int = 2000
    interval: float = 0.80


class SegmentationConfig(BaseModel):
    k_candidates: list[int]
    synthetic_patient_n: int = 6000
    features: list[str]


class ForecastingConfig(BaseModel):
    horizon_years: int = 5
    min_obs_for_arima: int = 6
    scenarios: dict[str, float]


class GeographicConfig(BaseModel):
    opportunity_weights: dict[str, float]


class CommercialConfig(BaseModel):
    annual_treatment_cost_usd: float
    peak_penetration_ceiling: float
    ramp_years: int


class AppConfig(BaseModel):
    project_name: str
    random_seed: int = 42
    paths: Paths
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    active_therapeutic_area: str
    data_mode: str = "synthetic"
    synthetic: SyntheticConfig
    market_sizing: MarketSizingConfig
    segmentation: SegmentationConfig
    forecasting: ForecastingConfig
    geographic: GeographicConfig
    commercial: CommercialConfig

    def abs_path(self, key: str) -> Path:
        """Resolve a configured relative path to an absolute path under the repo root."""
        rel = getattr(self.paths, key)
        return project_root() / rel


# --- Therapeutic area --------------------------------------------------------


class FunnelParam(BaseModel):
    low: float
    base: float
    high: float
    source: str = ""


class TherapeuticAreaConfig(BaseModel):
    name: str
    short_name: str
    icd10_prefixes: list[str]
    drug_classes: dict[str, dict[str, Any]]
    target_class: str
    funnel: dict[str, FunnelParam]
    obtainable_share: FunnelParam
    severity_tiers: dict[str, float]


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@lru_cache(maxsize=8)
def load_config(settings_path: str | None = None) -> AppConfig:
    """Load and validate the global application config (cached)."""
    root = project_root()
    path = Path(settings_path) if settings_path else root / "config" / "settings.yaml"
    return AppConfig(**_read_yaml(path))


@lru_cache(maxsize=8)
def load_therapeutic_area(name: str) -> TherapeuticAreaConfig:
    """Load and validate a therapeutic-area config by name."""
    root = project_root()
    path = root / "config" / "therapeutic_areas" / f"{name}.yaml"
    return TherapeuticAreaConfig(**_read_yaml(path))
