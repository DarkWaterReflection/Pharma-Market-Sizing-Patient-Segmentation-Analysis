"""Shared pytest fixtures.

Adds ``src`` to the path (so tests run without an editable install) and provides
a small, fast pipeline context built on synthetic data for integration tests.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pharma_mi.common.config import load_config, load_therapeutic_area  # noqa: E402
from pharma_mi.ingestion import ingest_all  # noqa: E402
from pharma_mi.preprocessing import build_feature_table, clean_prescriber  # noqa: E402


@pytest.fixture(scope="session")
def cfg():
    return load_config()


@pytest.fixture(scope="session")
def ta(cfg):
    return load_therapeutic_area(cfg.active_therapeutic_area)


@pytest.fixture(scope="session")
def registry(cfg, ta):
    return ingest_all(cfg, ta)


@pytest.fixture(scope="session")
def features(cfg, ta, registry):
    prescriber = clean_prescriber(registry.get("prescriber"), cfg)
    return build_feature_table(
        prescriber, registry.get("prevalence"), registry.get("acs_population"), cfg, ta
    )
