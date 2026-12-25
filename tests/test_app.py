"""Smoke-test every Streamlit page with the sample portfolio (needs data/ and trained models)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data/models/latest.parquet").exists(), reason="data/models not built")
at_mod = pytest.importorskip("streamlit.testing.v1")

PAGES = ["app/views/0_Portfolio.py", "app/Home.py", "app/views/1_Risk.py", "app/views/2_Forecast.py", "app/views/3_Optimize.py",
         "app/views/4_Screener.py", "app/views/5_Scorecard.py", "app/views/6_Track_Record.py", "app/views/7_Strategy.py",
         "app/views/8_Simulation.py"]


@pytest.mark.parametrize("page", PAGES)
def test_page_runs(page):
    sys.path.insert(0, str(ROOT / "app"))
    from ipa import portfolio as P
    at = at_mod.AppTest.from_file(str(ROOT / page), default_timeout=180)
    at.session_state["txns"] = P.parse_upload((ROOT / "sample/sample_holdings.csv").read_bytes())
    at.run()
    assert not at.exception, [e.value for e in at.exception]


@pytest.mark.skipif(not (ROOT / "data/strategies/results.json").exists(), reason="strategies not built")
@pytest.mark.parametrize("details", [False, True])
@pytest.mark.parametrize("section", ["Long term", "Intraday"])
def test_strategy_views(section, details):
    import json
    sys.path.insert(0, str(ROOT / "app"))
    at = at_mod.AppTest.from_file(str(ROOT / "app/views/7_Strategy.py"), default_timeout=180)
    at.session_state["txns"] = None
    at.session_state["details"] = details
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    if section == "Intraday":
        at.segmented_control[0].set_value("Intraday").run()
        assert not at.exception, [e.value for e in at.exception]
        return
    pick = at.selectbox(key="lt_sel" if details else "simple_lt").value
    assert not json.load(open(ROOT / "data/strategies/results.json", encoding="utf-8"))["longterm"]["results"][pick]["own"]     # never opens on our own strategy


@pytest.mark.parametrize("page", ["0_Portfolio", "1_Risk", "2_Forecast", "3_Optimize"])
@pytest.mark.parametrize("case", ["one_stock", "undated", "bought_today", "none"])
def test_portfolio_pages_edge_cases(page, case, monkeypatch, tmp_path):
    import pandas as pd
    sys.path.insert(0, str(ROOT / "app"))
    import common as K
    monkeypatch.setattr(K, "PORTFOLIO_FILE", tmp_path / "p.csv")             # never touch the user's holdings
    d = {"one_stock": pd.Timestamp("2025-01-06"), "undated": pd.NaT, "bought_today": pd.Timestamp.today().normalize()}
    n = 1 if case == "one_stock" else 2
    at = at_mod.AppTest.from_file(str(ROOT / f"app/views/{page}.py"), default_timeout=180)
    at.session_state["txns"] = None if case == "none" else pd.DataFrame({"date": pd.to_datetime([d[case]] * n), "symbol": ["TCS", "ITC"][:n], "ticker": ["TCS.NS", "ITC.NS"][:n], "side": 1, "qty": 10.0, "price": 300.0})
    _ok(at.run())


def _optimize(txns):
    sys.path.insert(0, str(ROOT / "app"))
    at = at_mod.AppTest.from_file(str(ROOT / "app/views/3_Optimize.py"), default_timeout=180)
    at.session_state["txns"] = txns
    return _ok(at.run())


def test_optimize_every_choice():
    from ipa import portfolio as P
    at = _optimize(P.parse_upload((ROOT / "sample/sample_holdings.csv").read_bytes()))
    page = lambda: " ".join(m.value for m in at.markdown)
    assert "Half way" in page() and "not advice" in page()
    for goal in ("calm", "balanced", "return"):
        _ok(at.segmented_control(key="opt_goal").set_value(goal).run())
        for step in (0.25, 1.0, 0.5):
            _ok(at.segmented_control(key="opt_step").set_value(step).run())
    for n in (0, 10):
        _ok(at.slider(key="opt_new").set_value(n).run())
    for w in (5, 50):
        _ok(at.slider(key="opt_max").set_value(w).run())
    _ok(at.number_input(key="opt_cash").set_value(500_000).run())
    _ok(at.radio(key="opt_view").set_value("Past prices").run())


def test_optimize_never_adds_to_a_stock_marked_sell():
    """Holds one stock the Screener marks SELL (tiny) and one it does not: the first may be kept or cut, never bought."""
    import re

    import pandas as pd
    sys.path.insert(0, str(ROOT / "app"))
    import common as K
    sig = K.signals_df()
    weak, ok = sig.index[(sig["signal"] == "SELL") & (sig["vol_63"].notna())][0], sig.index[sig["signal"] == "HOLD"][0]
    tx = pd.DataFrame({"date": pd.to_datetime(["2025-01-06"] * 2), "symbol": [weak[:-3], ok[:-3]], "ticker": [weak, ok], "side": 1, "qty": [max(1, 5000 // sig.at[weak, "close"]), 100_000 // sig.at[ok, "close"]], "price": 100.0})
    at = _optimize(tx)
    for goal in ("return", "calm", "balanced"):
        _ok(at.segmented_control(key="opt_goal").set_value(goal).run())
        _ok(at.segmented_control(key="opt_step").set_value(1.0).run())
        rows = re.findall(r"<strong>(.*?)</strong><span class=\"do.*?\">(\w+)", " ".join(m.value for m in at.markdown))
        assert sorted(n for n, _ in rows) == sorted(set(n for n, _ in rows)) and {weak[:-3], ok[:-3]} <= {n for n, _ in rows}      # each stock appears once
        assert dict(rows)[weak[:-3]] != "Buy"


def test_every_chart_and_section_has_an_explanation():
    import re
    sys.path.insert(0, str(ROOT / "app"))
    from help_text import HELP
    for f in (ROOT / "app/views").glob("*.py"):
        src = f.read_text(encoding="utf-8")
        for k in re.findall(r'K\.show\(.*?key="(\w+)"\)', src) + re.findall(r'K\.section\("([^"]+)"(?:, anchor=None)?\)', src):
            assert k in HELP or k == "gaps", (f.name, k)                    # "gaps" sits under a section that has one


def test_screener_shows_the_chosen_stock():
    sys.path.insert(0, str(ROOT / "app"))
    at = _ok(at_mod.AppTest.from_file(str(ROOT / "app/views/4_Screener.py"), default_timeout=180).run())
    for sym in ("TCS", "ITC"):                                               # what a row click or the Portfolio page sets
        at.session_state["focus_symbol"] = sym
        assert _ok(at.run()).selectbox(key="scr_pick").value == sym
    assert _ok(at.multiselect[0].set_value([]).run()).selectbox(key="scr_pick").value == "ITC"      # still there after a filter change


@pytest.mark.parametrize("page", ["5_Scorecard", "6_Track_Record"])
def test_model_pages_every_view(page):
    sys.path.insert(0, str(ROOT / "app"))
    at = _ok(at_mod.AppTest.from_file(str(ROOT / f"app/views/{page}.py"), default_timeout=180).run())
    opts = ["all", "holdout"] if page[0] == "5" else ["1 week", "3 months"]
    if page[0] == "5" and not (ROOT / "data/models/timing.json").exists():
        opts = []                                                        # the period choice needs the optional timing backtest
    for opt in opts:
        _ok(at.segmented_control[0].set_value(opt).run())
    _ok(at.toggle[0].set_value(True).run())


@pytest.fixture
def sim(monkeypatch, tmp_path):
    sys.path.insert(0, str(ROOT / "app"))
    from ipa import simulate as S
    monkeypatch.setattr(S, "SAVE_FILE", tmp_path / "s.json")            # never touch the user's saved strategies
    at = at_mod.AppTest.from_file(str(ROOT / "app/views/8_Simulation.py"), default_timeout=180)
    at.session_state["txns"] = None
    return at


def _ok(at):
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_simulation_every_ready_made(sim):
    _ok(sim.run())
    for k in ("faber", "rsi2", "dual_momentum"):
        _ok(sim.selectbox(key="sim_ready").set_value(k).run())
    _ok(sim.number_input(key="sim_amount").set_value(1000).run())


def test_simulation_build_your_own(sim):
    import datetime as dt
    sim.session_state["sim_mode"] = "Build your own"
    _ok(sim.run())
    for b in [x for x in sim.button if x.key and x.key.startswith("ex_")]:
        _ok(sim.button(key=b.key).click().run())
    for r in list(sim.session_state["sim_rules"]):                        # no rules left: just holding
        _ok(sim.button(key=f"x{r['id']}").click().run())
    assert sim.session_state["sim_rules"] == []
    for i in range(10):
        _ok([b for b in sim.button if b.label == "+ Add rule"][0].click().run())
    assert [b for b in sim.button if b.label == "+ Add rule"][0].disabled
    _ok(sim.selectbox(key="sim_re").set_value("fall").run())
    _ok(sim.multiselect(key="sim_stocks").set_value(["TCS.NS", "RPOWER.NS", "MRF.NS"]).run())
    _ok(sim.multiselect(key="sim_stocks").set_value([]).run())
    assert "at least one stock" in sim.info[0].value
    _ok(sim.multiselect(key="sim_stocks").set_value(["TCS.NS"]).run())
    _ok(sim.date_input(key="sim_from").set_value(sim.session_state["sim_to"]).run())
    assert "before the end" in sim.warning[0].value
    _ok(sim.date_input(key="sim_from").set_value(sim.session_state["sim_to"] - dt.timedelta(days=9)).run())
    assert "longer period" in sim.warning[0].value


def test_simulation_saves_and_uses_portfolio(sim):
    from ipa import portfolio as P
    from ipa import simulate as S
    sim.session_state["txns"] = P.parse_upload((ROOT / "sample/sample_holdings.csv").read_bytes())
    sim.session_state["sim_mode"] = "Build your own"
    _ok(sim.run())
    _ok(sim.checkbox(key="sim_mine").check().run())
    _ok(sim.text_input(key="sim_name").set_value("<b>My plan</b>").run())
    _ok([b for b in sim.button if b.label == "Save"][0].click().run())
    assert list(S.load_saved()[0]) == ["bMy planb"]
    _ok(sim.run())
    _ok([b for b in sim.button if b.label == "Load"][0].click().run())
    _ok([b for b in sim.button if b.label == "Delete"][0].click().run())
    assert S.load_saved()[0] == {}


def test_terms_need_every_box(monkeypatch, tmp_path):
    sys.path.insert(0, str(ROOT / "app"))
    import common as K
    monkeypatch.delenv("IPA_SKIP_TERMS", raising=False)
    monkeypatch.setattr(K, "TERMS_FILE", tmp_path / "t")
    at = _ok(at_mod.AppTest.from_file(str(ROOT / "app/views/4_Screener.py"), default_timeout=180).run())
    assert len(at.checkbox) == 3 and at.button[0].disabled and not at.dataframe          # nothing is shown before acceptance
    for i in range(3):
        assert at.button[0].disabled
        _ok(at.checkbox[i].check().run())
    _ok(at.button[0].click().run())
    assert at.dataframe and (tmp_path / "t").read_text().startswith(K.TERMS_VERSION)
    assert f"Version {K.TERMS_VERSION}." in (ROOT / "TERMS.md").read_text(encoding="utf-8")
