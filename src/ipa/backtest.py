"""Backtest the model score as a stock-picking rule, with Indian costs, out-of-sample only."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import risk
from .signals import MIN_LOG_TURNOVER


def run(oos: pd.DataFrame, panel: pd.DataFrame, close: pd.DataFrame, nifty: pd.Series,
        horizon: int = 21, top_n: int = 25, rebalance_days: int = 21, one_way_cost: float = 0.0035) -> dict:
    """Every `rebalance_days`, hold the top_n liquid stocks by blended score, equal weight.
    Signal at close t, traded at close t+1 (conservative). one_way_cost ≈ STT+stamp+slippage+brokerage."""
    sc = oos[[f"score_21", f"score_63"]].dropna()
    sc["s"] = sc.groupby(level="date")["score_21"].rank(pct=True) * .5 + sc.groupby(level="date")["score_63"].rank(pct=True) * .5
    liq = panel["log_turnover"].reindex(sc.index)
    sc = sc[liq >= MIN_LOG_TURNOVER]
    dates = sorted(sc.index.get_level_values("date").unique())
    rets = close.pct_change(fill_method=None)
    all_days = rets.index
    port, prev = {}, pd.Series(dtype=float)
    turnover_log = []
    ds = dates[::max(rebalance_days // 5, 1)]       # oos dates are every 5th day
    for i, d in enumerate(ds):
        g = sc.xs(d, level="date")
        picks = g["s"].nlargest(top_n).index
        w = pd.Series(1 / len(picks), index=picks)
        pos = all_days.searchsorted(d) + 1            # enter next day
        end = all_days.searchsorted(ds[i + 1]) + 1 if i + 1 < len(ds) else len(all_days)
        if pos >= len(all_days):
            break
        period = rets.iloc[pos:end][picks].fillna(0)
        daily = (period * w).sum(axis=1)
        tover = (w.reindex(prev.index.union(w.index)).fillna(0) - prev.reindex(prev.index.union(w.index)).fillna(0)).abs().sum()
        daily.iloc[0] -= tover * one_way_cost                   # cost on traded fraction of the portfolio
        turnover_log.append(tover)
        for k, v in daily.items():
            port[k] = v
        drift = (1 + period).prod()
        prev = (w * drift) / (w * drift).sum()
    s = pd.Series(port).sort_index()
    b = nifty.pct_change().reindex(s.index)
    ew = rets.reindex(s.index).mean(axis=1)                      # equal-weight whole universe
    return {"strategy": s, "nifty": b, "equal_weight_universe": ew,
            "stats": {"strategy": risk.summary(s, b), "nifty": risk.summary(b), "equal_weight_universe": risk.summary(ew, b)},
            "avg_turnover": float(np.mean(turnover_log)), "n_rebalances": len(turnover_log)}
