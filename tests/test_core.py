import io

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


def _xlsx(sheets):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for name, rows in sheets.items():
            pd.DataFrame(rows).to_excel(w, sheet_name=name, header=False, index=False, startrow=6, startcol=1)
    return buf.getvalue()


def test_parse_zerodha_console_xlsx():
    head = ["Symbol", "ISIN", "Quantity Available", "Average Price"]
    eq = [["Client ID", "AB1234"], ["Summary"], ["Invested Value", 5000], head,
          ["RELIANCE", "INE002A01018", 10, 1200.5], ["TCS", "INE467B01029", 5, 3000]]
    t = portfolio.parse_upload(_xlsx({"Equity": eq, "Combined": eq}), default_date=pd.Timestamp("2024-01-01"))
    assert list(t["ticker"]) == ["RELIANCE.NS", "TCS.NS"]                 # the Combined sheet is not counted twice
    assert list(t["qty"]) == [10, 5] and list(t["price"]) == [1200.5, 3000]


def test_bad_xlsx_is_a_clear_error():
    with pytest.raises(ValueError, match="No holdings table"):
        portfolio.parse_upload(_xlsx({"A": [["foo", "bar"], [1, 2]]}))
    with pytest.raises(ValueError, match="Could not read this Excel"):
        portfolio.parse_upload(b"PK\x03\x04 broken")


def test_value_history_follows_cash_flows():
    """Buy 10 at 100, buy 10 more at 110 on a Saturday, sell 5 at 130: hand-worked."""
    from ipa import portfolio as P
    idx = pd.to_datetime(["2024-01-04", "2024-01-05", "2024-01-08", "2024-01-09"])          # Thu, Fri, Mon, Tue
    close = pd.DataFrame({"A.NS": [100.0, 110.0, 120.0, 130.0]}, index=idx)
    nifty = pd.Series([1000.0, 1000.0, 1100.0, 1100.0], index=idx)
    tx = pd.DataFrame({"date": pd.to_datetime(["2024-01-04", "2024-01-06", "2024-01-09"]), "ticker": "A.NS", "side": [1, 1, -1], "qty": [10, 10, 5], "price": [100.0, 110.0, 130.0]})
    h = P.value_history(tx, close, nifty)
    assert h["value"].tolist() == [1000, 1100, 2400, 1950]
    assert h["put_in"].tolist() == [1000, 1000, 2100, 1450]
    assert np.allclose(h["bench"], [1000, 1000, 2200, 1550])
    assert P.value_history(tx.assign(date=[tx["date"][0], pd.NaT, tx["date"][2]]), close, nifty).empty      # one undated row: no misleading line


# ------------------------------------------------------------------ Optimize page
@pytest.mark.parametrize("goal", ["return", "calm", "balanced"])
@pytest.mark.parametrize("cap", [0.2, 0.3, 0.5])
def test_target_weights_never_pass_a_limit(rets, goal, cap):
    mu, cov = optimize.estimate(rets)
    lim = pd.Series(cap, index=cov.index)
    lim["A"] = 0.03                                                        # a stock marked SELL that is 3% of the money today
    w = optimize.target_weights(goal, mu, cov, lim)
    assert (w <= lim + 1e-6).all() and (w >= 0).all() and w.sum() == pytest.approx(1, abs=1e-6)
    w = optimize.target_weights(goal, mu, cov, lim, invest=0.7)            # 30% is stuck in stocks that cannot be judged
    assert (w <= lim + 1e-6).all() and w.sum() == pytest.approx(0.7, abs=1e-6)


def test_target_weights_leave_cash_when_limits_are_tight(rets):
    mu, cov = optimize.estimate(rets[["A", "B"]])
    w = optimize.target_weights("return", mu, cov, pd.Series({"A": .2, "B": .05}))
    assert w.to_dict() == {"A": .2, "B": .05}


def test_best_return_does_not_chase_wild_stocks_when_nothing_beats_a_deposit():
    cov = pd.DataFrame(np.diag([.1 ** 2, .6 ** 2]), index=["CALM", "WILD"], columns=["CALM", "WILD"])
    for m in (.03, -.03):
        w = optimize.target_weights("return", pd.Series({"CALM": m, "WILD": m}), cov, pd.Series({"CALM": 1.0, "WILD": 1.0}))
        assert w["CALM"] > .9


def test_step_towards():
    cur, tgt = pd.Series({"A": .9, "B": .1, "C": 0.0}), pd.Series({"A": .2, "B": .1, "C": .6})
    for step in (.25, .5, 1):
        w = optimize.step_towards(cur, tgt, step)
        assert w["A"] == pytest.approx(.9 - .7 * step) and w["B"] == .1 and w["C"] == pytest.approx(min(.6, .7 * step))
    w = optimize.step_towards(cur * .8, pd.Series({"A": .72, "B": .08, "C": .2}), .25, cash=.2)       # extra money only: nothing sold, all of it used
    assert w.to_dict() == pytest.approx({"A": .72, "B": .08, "C": .2})


def test_action_plan_by_hand():
    st = pd.DataFrame({"qty": [100, 10, 0, 0], "price": [100.0, 50.0, 300.0, 9000.0], "avg": [120.0, 40.0, np.nan, np.nan]}, index=["A", "B", "C", "D"])
    p, left = optimize.action_plan(st, pd.Series({"A": .4, "B": 500 / 10500, "C": .3, "D": .25}), 10500)
    assert p["action"].to_dict() == {"A": "SELL", "B": "HOLD", "C": "BUY", "D": "SKIP"}
    assert p.at["A", "trade"] == -58 and p.at["A", "locked"] == pytest.approx(58 * -20) and p.at["A", "qty_after"] == 42
    assert p.at["C", "trade"] == 10 and p.at["D", "note"] == "pricey"
    assert left == pytest.approx(5800 - 3000 - p["charges"].sum())


def test_action_plan_always_adds_up():
    """100 random portfolios: money in = money out + charges + cash left; nothing oversold; SELL-marked stocks never grow."""
    rng = np.random.default_rng(4)
    for _ in range(100):
        n = int(rng.integers(1, 12))
        idx = [f"S{i}" for i in range(n)]
        s = pd.DataFrame({"qty": rng.integers(0, 200, n) * (rng.random(n) > .3), "price": np.exp(rng.uniform(1, 9, n)).round(2), "avg": np.exp(rng.uniform(1, 9, n))}, index=idx)
        cash = float(rng.choice([0, 1500, 50_000]))
        total = float((s["qty"] * s["price"]).sum()) + cash
        if total <= 0:
            continue
        cur = s["qty"] * s["price"] / total
        marked = rng.random(n) < .3
        lim = pd.Series(np.where(marked, np.minimum(cur, .25), .25), index=idx)
        r = pd.DataFrame(rng.normal(0, .02, (300, n)), columns=idx)
        mu, cov = optimize.estimate(r)
        for goal in ("return", "calm", "balanced"):
            for step in (.25, .5, 1):
                want = optimize.step_towards(cur, optimize.target_weights(goal, mu, cov, lim), step, cash / total)
                p, left = optimize.action_plan(s, want, total, cash, lim)
                assert left >= 0 and (p["qty_after"] >= 0).all() and (p["trade"] % 1 == 0).all() and len(p) == n
                got, spent = p.loc[p["trade"] < 0, "value"].sum(), p.loc[p["trade"] > 0, "value"].sum()
                assert cash + got == pytest.approx(spent + p["charges"].sum() + left, abs=.01)
                assert (p.loc[marked, "trade"] <= 0).all()
                assert (p["value"][p["trade"] != 0] >= 2000).all()
                assert set(p["action"]) <= {"SELL", "BUY", "HOLD", "SKIP"} and (p.loc[p["action"] == "SKIP", "qty"] == 0).all()
