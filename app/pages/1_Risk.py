import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import common as K
from ipa import forecast as F
from ipa import risk as R

K.setup("Risk")
K.header("Risk")
txns, val = K.current_portfolio()
cl, mk = K.close(), K.market()
total = val["value"].sum()
has_dates = txns["date"].notna().any()
mode = st.radio("Basis", ["Current weights (3y)", "Actual history"], horizontal=True) if has_dates else "Current weights (3y)"
r = K.returns_for(val, txns, "Actual history" if mode == "Actual history" else "")
bench = mk["NIFTY"].pct_change().reindex(r.index)
s = R.summary(r, bench)
bn = bench.dropna()
sb = R.summary(bn, bn)

c = st.columns(3) + st.columns(3)
with c[0]:
    K.kpi("Volatility", K.pct(s["vol_ann"]), f"NIFTY {K.pct(sb['vol_ann'])}", sub_tone=None, help="How much the value swings in a year (standard deviation). Lower is calmer.")
with c[1]:
    K.kpi("Beta", f"{s['beta']:.2f}", "market = 1.00", sub_tone=None, help="Move for a 1% NIFTY 50 move. Above 1 amplifies the market.")
with c[2]:
    K.kpi("Sharpe", f"{s['sharpe']:.2f}", f"NIFTY {sb['sharpe']:.2f}", sub_tone=None, help="Return above cash per unit of risk. Higher is better; above 1 is good.")
with c[3]:
    K.kpi("Worst fall", K.pct(s["max_dd"]), f"NIFTY {K.pct(sb['max_dd'])}", sub_tone=None, help="Largest peak-to-trough drop in this period.")
with c[4]:
    K.kpi("Bad day (1 in 20)", K.inr(s["var95"] * total), "daily loss at 95%", sub_tone=None, help="Value at Risk: a loss this size or worse is expected on about 1 day in 20.")
with c[5]:
    K.kpi("Worst days avg", K.inr(s["cvar95"] * total), "average of those bad days", sub_tone=None, help="CVaR: the average loss on the worst 1 in 20 days.")

l, rt = st.columns(2)
with l:
    dd = R.drawdown(r)
    fig = go.Figure(go.Scatter(x=dd.index, y=dd * 100, fill="tozeroy", fillcolor=K.LOSS_RGBA, line=dict(color=K.RED, width=1.5), name="Drawdown"))
    fig.update_layout(title="Drawdown %")
    st.plotly_chart(K.style_fig(fig, 300, False), width="stretch")
with rt:
    fig = go.Figure()
    fig.add_scatter(x=r.index, y=R.rolling_vol(r) * 100, name="Portfolio", line=dict(color=K.GOLD, width=2))
    nb = bench.dropna()
    fig.add_scatter(x=nb.index, y=R.rolling_vol(nb) * 100, name="NIFTY 50", line=dict(color=K.SILVER, width=2))
    fig.update_layout(title="Rolling 3-month volatility %")
    st.plotly_chart(K.style_fig(fig, 300), width="stretch")

w = val.set_index("ticker")["weight"]
rets = cl[w.index].pct_change(fill_method=None).tail(756)
cov = rets.fillna(0).cov() * 252
rc = R.risk_contributions(w, cov)
l, rt = st.columns(2)
with l:
    d = pd.DataFrame({"w": w * 100, "rc": rc * 100}, index=w.index)
    d.index = [t.replace(".NS", "") for t in d.index]
    d = d.sort_values("rc")
    fig = go.Figure()
    fig.add_bar(y=d.index, x=d["w"], orientation="h", name="Weight %", marker_color=K.SILVER)
    fig.add_bar(y=d.index, x=d["rc"], orientation="h", name="Risk share %", marker_color=K.GOLD)
    fig.update_layout(title="Weight vs share of risk", barmode="group")
    st.plotly_chart(K.style_fig(fig, 360), width="stretch")
with rt:
    corr = rets.corr()
    corr.index = corr.columns = [t.replace(".NS", "") for t in corr.columns]
    fig = go.Figure(go.Heatmap(z=corr.values, x=corr.columns, y=corr.index, zmin=-1, zmax=1, colorscale=K.CORR_SCALE,
                               text=np.round(corr.values, 2), texttemplate="%{text}" if len(corr) <= 12 else None,
                               hovertemplate="%{x} / %{y}: %{z:.2f}<extra></extra>"))
    fig.update_layout(title="Correlation")
    st.plotly_chart(K.style_fig(fig, 360, False), width="stretch")

hh = R.herfindahl(w)
c = st.columns(3)
with c[0]:
    K.kpi("Top holding", K.pct(w.max()), w.idxmax().replace(".NS", ""), sub_tone=None)
with c[1]:
    K.kpi("Effective stocks", f"{1/hh:.1f}", f"of {len(w)} held", sub_tone=None, help="How many equal-sized stocks your mix behaves like. Lower means more concentrated.")
with c[2]:
    sw = val.groupby('sector')['weight'].sum()
    K.kpi("Largest sector", K.pct(sw.max()), sw.idxmax(), sub_tone=None)

st.subheader("Stress tests")
betas = val.set_index("ticker")["weight"] * 0 + K.signals_df().reindex(w.index)["beta_126"].fillna(1.0) if len(K.signals_df()) else pd.Series(1.0, index=w.index)
rows = []
for shock in (-0.20, -0.10, -0.05, 0.10):
    ch = F.stress(w, betas, shock)
    rows.append({"Scenario": f"NIFTY {shock*100:+.0f}%", "Portfolio": ch * 100, "₹": ch * total})
for name, a, b in [("COVID crash (Feb–Mar 2020)", "2020-02-14", "2020-03-23"), ("2022 sell-off (Jan–Jun)", "2022-01-03", "2022-06-17"),
                   ("Election result (3–4 Jun 2024)", "2024-06-03", "2024-06-04")]:
    ch = F.historical_replay(w, cl, a, b)
    n = cl.loc[a:b, w.index].dropna(axis=1).shape[1]
    rows.append({"Scenario": f"{name} · {n}/{len(w)} stocks", "Portfolio": ch * 100, "₹": ch * total})
K.table(pd.DataFrame(rows).style.map(K.gain_style, subset=["Portfolio", "₹"]),
             hide_index=True,
             column_config={"Portfolio": st.column_config.NumberColumn(format="%+.1f%%"), "₹": st.column_config.NumberColumn(format="%+,.0f")})
