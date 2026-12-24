"""Smoke-test every Streamlit page with the sample portfolio (needs data/ and trained models)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data/models/latest.parquet").exists(), reason="data/models not built")
at_mod = pytest.importorskip("streamlit.testing.v1")

PAGES = ["app/pages/0_Portfolio.py", "app/Home.py", "app/pages/1_Risk.py", "app/pages/2_Forecast.py", "app/pages/3_Optimize.py",
         "app/pages/4_Screener.py", "app/pages/5_Scorecard.py", "app/pages/6_Track_Record.py", "app/pages/7_Strategy.py"]


@pytest.mark.parametrize("page", PAGES)
def test_page_runs(page):
    sys.path.insert(0, str(ROOT / "app"))
    from ipa import portfolio as P
    at = at_mod.AppTest.from_file(str(ROOT / page), default_timeout=180)
    at.session_state["txns"] = P.parse_upload((ROOT / "sample/sample_holdings.csv").read_bytes())
    at.run()
    assert not at.exception, [e.value for e in at.exception]
