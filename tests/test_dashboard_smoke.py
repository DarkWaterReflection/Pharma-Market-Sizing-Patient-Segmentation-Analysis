"""Dashboard smoke test using Streamlit's AppTest harness.

Skipped automatically when Streamlit is not installed so the core suite stays
dependency-light.
"""

from __future__ import annotations

from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1", reason="streamlit not installed")

APP = Path(__file__).resolve().parents[1] / "dashboard" / "app.py"


def test_dashboard_overview_renders():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP), default_timeout=120)
    at.run()
    assert not at.exception
    # The overview page should render KPI metrics.
    assert len(at.metric) >= 3


def test_dashboard_pages_switch():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP), default_timeout=120)
    at.run()
    at.sidebar.radio[0].set_value("Forecasting").run()
    assert not at.exception
