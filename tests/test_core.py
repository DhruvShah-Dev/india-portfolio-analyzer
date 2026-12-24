import numpy as np
import pandas as pd
import pytest

from ipa import costs, features, forecast, optimize, portfolio, risk


def test_xirr_known_value():
    cf = pd.Series([-1000.0, 1100.0], index=pd.to_datetime(["2024-01-01", "2025-01-01"]))
    assert portfolio.xirr(cf) == pytest.approx(0.10, abs=0.002)   # 366 days (leap year)


def test_xirr_needs_both_signs():
    assert np.isnan(portfolio.xirr(pd.Series([-1.0, -2.0], index=pd.to_datetime(["2024-01-01", "2024-06-01"]))))


def test_parse_zerodha_holdings():
    df = pd.DataFrame({"Instrument": ["RELIANCE", "TCS"], "Qty.": [10, "5"], "Avg. cost": ["1,200.5", 3000]})
    t = portfolio.parse_upload(df, default_date=pd.Timestamp("2024-01-01"))
    assert list(t["ticker"]) == ["RELIANCE.NS", "TCS.NS"]
    assert t["price"].iloc[0] == 1200.5 and (t["side"] == 1).all()


def test_parse_tradebook_sides():
    df = pd.DataFrame({"symbol": ["INFY", "INFY"], "trade_date": ["2024-01-02", "2024-06-03"],
                       "trade_type": ["buy", "sell"], "quantity": [10, 4], "price": [1500, 1700]})
    t = portfolio.parse_upload(df)
    assert list(t["side"]) == [1, -1]
    pos = portfolio.positions(t)
    assert pos["qty"].iloc[0] == 6 and pos["avg_price"].iloc[0] == 1500
    assert pos["realized"].iloc[0] == pytest.approx(4 * 200)


def test_parse_missing_columns():
    with pytest.raises(ValueError):
        portfolio.parse_upload(pd.DataFrame({"foo": [1]}))


def test_sell_cost_and_tax():
    c = costs.trade_cost(100_000, "SELL")
    assert 100 + 15.93 < c < 200      # STT 100 + DP + small fees
    assert costs.trade_cost(100_000, "BUY") > 100
    assert costs.capital_gains_tax(0, 100_000) == 0                     # under exemption
    assert costs.capital_gains_tax(50_000, 0) == pytest.approx(10_000)
    assert costs.capital_gains_tax(-20_000, 225_000) == pytest.approx(0.125 * 80_000)


def test_risk_metrics():
    rng = np.random.default_rng(0)
    r = pd.Series(rng.normal(0.0005, 0.01, 1000))
    v, cv = risk.var_cvar(r, 0.95)
    assert 0 < v < cv
    assert risk.max_drawdown(r) < 0
    assert risk.ann_vol(r) == pytest.approx(0.01 * np.sqrt(252), rel=0.1)
    b, _ = risk.beta_alpha(r * 2, r)
    assert b == pytest.approx(2.0, rel=0.01)


def test_kupiec_calibrated_passes():
    assert risk.kupiec_pof(50, 1000, 0.95) > 0.9
    assert risk.kupiec_pof(120, 1000, 0.95) < 0.01


@pytest.fixture
def rets():
    rng = np.random.default_rng(1)
    f = rng.normal(0, 0.01, (800, 1))
    return pd.DataFrame(f * rng.uniform(.5, 1.5, 6) + rng.normal(0, 0.008, (800, 6)), columns=list("ABCDEF"))


@pytest.mark.parametrize("fn", ["min_variance", "risk_parity"])
def test_optimizers_valid(rets, fn):
    mu, cov = optimize.estimate(rets)
    w = getattr(optimize, fn)(cov) if fn == "risk_parity" else optimize.min_variance(cov, 0.4)
    assert w.sum() == pytest.approx(1) and (w >= -1e-9).all()


def test_max_weight_respected(rets):
    mu, cov = optimize.estimate(rets)
    w = optimize.max_sharpe(mu, cov, 0.25)
    assert w.max() <= 0.25 + 1e-6 and w.sum() == pytest.approx(1)


def test_hrp_sums_to_one(rets):
    w = optimize.hrp(rets)
    assert w.sum() == pytest.approx(1) and (w > 0).all() and set(w.index) == set(rets.columns)


def test_rebalance_trades():
    cur = pd.DataFrame({"ticker": ["A", "B"], "qty": [100, 0]})
    px = pd.Series({"A": 100.0, "B": 50.0})
    t = optimize.rebalance_trades(cur, pd.Series({"A": .5, "B": .5}), px)
    assert set(t["action"]) == {"BUY", "SELL"}
    assert t.loc[t["ticker"] == "B", "trade_qty"].iloc[0] == 100


def test_simulation_shapes_and_calibration(rets):
    w = pd.Series(1 / 6, index=rets.columns)
    p = forecast.simulate(w, rets, horizon=21, n=4000)
    assert p.shape == (4000, 21)
    st = forecast.sim_stats(p)
    assert 0 < st["prob_loss"] < 1 and st["p5"] < st["median"] < st["p95"]


def test_features_have_no_lookahead():
    idx = pd.bdate_range("2020-01-01", periods=400)
    rng = np.random.default_rng(2)
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, .01, (400, 4)), 0)), index=idx, columns=list("ABCD"))
    vol = pd.DataFrame(rng.integers(1e5, 1e6, (400, 4)).astype(float), index=idx, columns=close.columns)
    mk = pd.DataFrame({k: 100 + np.cumsum(rng.normal(0, 1, 400)) for k in ["NIFTY", "VIX", "USDINR", "CRUDE", "SP500"]}, index=idx)
    sector = {"A": "x", "B": "x", "C": "y", "D": "y"}
    base = features.build_wide(close, close * 1.01, close * .99, vol, mk, open_=close * 1.002, sector=sector)
    assert {"kalman_slope", "fracdiff_04", "gk_vol_21", "hurst_vr", "resmom_126", "sec_rel_21"} <= set(base)    # new features are covered
    cut = 300
    c2, v2, m2 = close.copy(), vol.copy(), mk.copy()
    c2.iloc[cut + 1:] *= 3       # corrupt the future
    v2.iloc[cut + 1:] *= 5
    m2.iloc[cut + 1:] += 50
    alt = features.build_wide(c2, c2 * 1.01, c2 * .99, v2, m2, open_=c2 * 1.002, sector=sector)
    for k, v in base.items():
        a, b = v.iloc[:cut + 1].fillna(-9e9), alt[k].iloc[:cut + 1].fillna(-9e9)
        pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9, obj=k)
