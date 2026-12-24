import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import common as K
from ipa import costs
from ipa import forecast as F
from ipa import optimize as O
from ipa import risk as R

K.setup("Optimize")
K.header("Optimize")
txns, val = K.current_portfolio()
cl = K.close()
sig = K.signals_df()
total = val["value"].sum()

c = st.columns(4)
method = c[0].selectbox("Method", ["Max Sharpe", "Min variance", "Risk parity", "HRP"])
max_w = c[1].slider("Max per stock %", 5, 50, 20) / 100
n_new = c[2].slider("Add top BUY ideas", 0, 10, 3) if len(sig) else 0
cash = c[3].number_input("New cash ₹", value=0, step=10000)
view = st.radio("Return view", ["Model", "History"], horizontal=True) if len(sig) else "History"

tickers = list(val["ticker"])
if n_new:
    ideas = sig[(sig["signal"] == "BUY")].head(60)
    tickers += [t for t in ideas.index if t not in tickers][:n_new]
rets = cl[tickers].pct_change(fill_method=None).tail(756).dropna(how="all")
rets = rets.dropna(axis=1, thresh=400)
tickers = list(rets.columns)
mu_model = F.model_mu(sig.reindex(tickers)) if len(sig) else None
mu, cov = O.estimate(rets, mu_override=mu_model if view == "Model" else None)

if method == "Max Sharpe":
    wt = O.max_sharpe(mu, cov, max_w)
elif method == "Min variance":
    wt = O.min_variance(cov, max_w)
elif method == "Risk parity":
    wt = O.risk_parity(cov)
else:
    wt = O.hrp(rets)
wt = wt.where(wt > 0.005, 0)
wt /= wt.sum()
cur = val.set_index("ticker")["weight"].reindex(tickers).fillna(0)


def stats(w):
    return float(w @ mu), float(np.sqrt(w @ cov @ w))


(cr, cv), (nr_, nv) = stats(cur.values), stats(wt.values)
rf = 0.07
c = st.columns(4)
with c[0]:
    K.kpi("Expected return", K.pct(nr_), K.pct(nr_ - cr, 1, True) + " vs now", sub_tone=None, help="Model's yearly estimate for the suggested mix. An estimate, not a promise.")
with c[1]:
    K.kpi("Volatility", K.pct(nv), K.pct(nv - cv, 1, True) + " vs now", sub_tone=None)
with c[2]:
    K.kpi("Sharpe", f"{(nr_-rf)/nv:.2f}", f"{(nr_-rf)/nv-(cr-rf)/cv:+.2f} vs now", sub_tone=None, help="Return above cash per unit of risk.")
with c[3]:
    K.kpi("Stocks", str(int((wt > 0).sum())), f"{int((cur > 0).sum())} now", sub_tone=None)

fr = O.frontier(mu, cov, max_w)
fig = go.Figure()
if len(fr):
    fig.add_scatter(x=fr["vol"] * 100, y=fr["ret"] * 100, name="Efficient frontier", line=dict(color=K.SILVER, width=2))
fig.add_scatter(x=[cv * 100], y=[cr * 100], mode="markers", name="Current", marker=dict(size=12, color=K.ENT["current"], line=dict(color="white", width=2)))
fig.add_scatter(x=[nv * 100], y=[nr_ * 100], mode="markers", name="Target", marker=dict(size=12, color=K.ENT["target"], line=dict(color="white", width=2)))
fig.update_layout(title="Risk vs return (annual %)", xaxis_title="Volatility %", yaxis_title="Return %", hovermode="closest")
l, r = st.columns(2)
l.plotly_chart(K.style_fig(fig, 340), width="stretch")
cmp = pd.DataFrame({"Current": cur * 100, "Target": wt * 100})
cmp.index = [t.replace(".NS", "") for t in cmp.index]
cmp = cmp[(cmp > 0.01).any(axis=1)].sort_values("Target")
fig = go.Figure()
fig.add_bar(y=cmp.index, x=cmp["Current"], orientation="h", name="Current", marker_color=K.ENT["current"])
fig.add_bar(y=cmp.index, x=cmp["Target"], orientation="h", name="Target", marker_color=K.ENT["target"])
fig.update_layout(title="Weight %", barmode="group")
r.plotly_chart(K.style_fig(fig, 340), width="stretch")

px = K.quotes(tuple(tickers))
curq = val[["ticker", "qty"]]
trades = O.rebalance_trades(curq, wt, px, new_cash=float(cash))
if trades.empty:
    st.success("Already close to target.")
else:
    trades["cost"] = [costs.trade_cost(abs(v), a) for v, a in zip(trades["trade_value"], trades["action"])]
    names = K.meta().set_index("ticker")["symbol"]
    out = pd.DataFrame({"Action": trades["action"].map({"BUY": "▲ BUY", "SELL": "▼ SELL"}), "Stock": trades["ticker"].map(names),
                        "Qty": trades["trade_qty"].abs().astype(int), "Price": trades["price"], "Value": trades["trade_value"].abs(), "Est. charges": trades["cost"]})
    sell_val = float(-trades.loc[trades["trade_value"] < 0, "trade_value"].sum())
    n_sell = int((trades["trade_value"] < 0).sum())
    new_names = [t.replace(".NS", "") for t in trades.loc[trades["trade_value"] > 0, "ticker"] if t not in set(val["ticker"])]
    if sell_val > 0.3 * total:
        st.warning(f"Big change: this sells {n_sell} of {len(val)} holdings ({K.inr(sell_val)}, {sell_val / total:.0%} of the portfolio)"
                   + (f" and adds {len(new_names)} new stocks ({', '.join(new_names)})" if new_names else "")
                   + ". Capital-gains tax on those sales is not in the numbers. For a smaller step, lower 'Add top BUY ideas', raise 'Max per stock', or try Risk parity.")
    st.subheader("Trades")
    K.table(out.style.map(lambda v: K.signal_style(v.split()[-1]) if isinstance(v, str) and v[:1] in "▲▼" else "", subset=["Action"]),
                 hide_index=True,
                 column_config={"Price": st.column_config.NumberColumn(format="₹%,.2f"), "Value": st.column_config.NumberColumn(format="₹%,.0f"),
                                "Est. charges": st.column_config.NumberColumn(format="₹%,.0f")})
    sells = trades[trades["trade_value"] < 0]
    gain = 0.0
    for t in sells.itertuples():
        row = val[val["ticker"] == t.ticker].iloc[0]
        gain += (-t.trade_qty) * (row["ltp"] - row["avg_price"])
    st.caption(f"Total charges ≈ {K.inr(trades['cost'].sum())}. Realised gain on sells ≈ {K.inr(gain)} (before tax; STCG 20% / LTCG 12.5% above ₹1.25L). "
               f"Optimizer output is a statistical suggestion from past data.")
