import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import common as K
import sim_theme as T
from ipa import config as C
from ipa import evaluate as E

K.setup("Track record")
K.header("Track record")


@st.cache_data(show_spinner="Joining predictions to outcomes…")
def joined() -> pd.DataFrame:
    f = C.MODELS / "oos_blend.parquet"                      # the shipped model (LightGBM + deep blend) when available
    return E.load_joined(f if f.exists() else None)


if not (C.MODELS / "oos_preds.parquet").exists():
    st.warning("Not trained. Run `python scripts/train.py`.")
    st.stop()

df = joined()
H = {"1 week": 5, "1 month": 21, "3 months": 63}
a, b = st.columns([3, 2], vertical_alignment="center")
lab = a.segmented_control("Horizon", list(H), default="1 month", label_visibility="collapsed") or "1 month"
h = H[lab]
hold = K.toggle(b, "Last 12 months only", value=False, help="Predictions made after Dec 2025. Never used to choose or tune models.")
d = df[df.index.get_level_values("date") >= E.HOLDOUT_START] if hold else df

ic = E.ic_stats(d, h)
br = E.band_reliability(d, h, 0.0)
dd = d.dropna(subset=[f"q50_{h}", f"fwd_{h}"])
acc = float(((dd[f"q50_{h}"] > 0) == (dd[f"fwd_{h}"] > 0)).mean())
base = float(max((dd[f"fwd_{h}"] > 0).mean(), 1 - (dd[f"fwd_{h}"] > 0).mean()))
hs = 63 if h == 63 else 21                                                       # BUY / SELL calls are built for one and three months
after = "3 months" if hs == 63 else "1 month"
avg = float(d[f"fwdcs_{hs}"].mean())                                           # returns are measured against the middle stock; re-centre on the average one
sc = E.signal_check(d, hs).set_index("signal").reindex(["BUY", "HOLD", "SELL"])
sc["rel"] = (sc["mean_rel"] - avg) * 100
buy, sell = sc.loc["BUY", "rel"], sc.loc["SELL", "rel"]
good = buy > sell
K.headline(f"{after} after a BUY, compared with the average stock", f"{buy:+.1f}%" if buy == buy else "No BUYs yet", f"After a SELL: {sell:+.1f}%. " + ("BUYs did better, as they should." if good else "BUYs did no better than SELLs."), "up" if good else "down")
lv = E.live_summary(h)
K.facts([("Up or down, called right", K.pct(acc, 0), None, f"Always guessing the commoner direction scores {base * 100:.0f}%. Direction is a weak spot."),
         ("Price landed in range", f"{br['coverage_80'] * 100:.0f}% · aim 80%", None, "How often the price ended inside the range the model gave."),
         ("Evidence", "Solid" if ic["t_nw"] > 2 else "Weak", None, f"Ranking skill {ic['ic']:.3f} (0 = guessing), t = {ic['t_nw']:.1f}. Above 2 is unlikely to be luck."),
         ("Live predictions checked", f"{lv['n']:,}" if lv and lv["n"] else "None yet", None, (f"{lv['pending']:,} logged and waiting. " if lv else "") + "Predictions made after training: the real test.")])

l, r = st.columns(2)
with l:
    K.show(T.bars(sc.index, sc["rel"].fillna(0), [f"{k}<br>{v.rel:+.1f}% vs the average stock<br>{0 if v.n != v.n else int(v.n):,} calls" for k, v in sc.iterrows()], h=320, suffix="%", text=[f"{v:+.1f}%" for v in sc["rel"].fillna(0)]).update_layout(bargap=.45),
           f"{after} after each call", key="calls")
with r:
    t = E.decile_table(d, h)
    rel = (t["mean_rel"] - float(d[f"fwdcs_{h}"].mean())) * 100
    fig = T.bars(t["decile"].astype(int).astype(str), rel, [f"Group {int(k)} of 10<br>{v:+.2f}% vs the average stock" for k, v in zip(t["decile"], rel)], h=320, suffix="%")
    fig.update_xaxes(title="lowest score → highest score", type="category")
    K.show(fig, "Do higher scores do better?", key="deciles")

l, r = st.columns(2)
with l:
    got = [br["below_q10"] * 100, br["coverage_80"] * 100, br["above"] * 100] if "above" in br else [br["below_q10"] * 100, br["coverage_80"] * 100, (1 - br["below_q90"]) * 100]
    x = ["Below range", "Inside range", "Above range"]
    fig = go.Figure()
    fig.add_bar(x=x, y=[10, 80, 10], name="Promised", marker=dict(color=K.FAINT, line_width=0), hovertemplate="Promised %{y:.0f}%<extra></extra>")
    fig.add_bar(x=x, y=got, name="Happened", marker=dict(color=K.MAIN, line_width=0), text=[f"{v:.0f}%" for v in got], textposition="outside", textfont=dict(color=K.TEXT), hovertemplate="Happened %{y:.1f}%<extra></extra>", cliponaxis=False)
    K.style_fig(fig, 320).update_layout(barmode="group", bargap=.35, bargroupgap=.06, hovermode="closest").update_yaxes(ticksuffix="%", range=[0, max(got + [80]) * 1.15])
    K.show(fig, "Did prices stay in range?", key="range")
with r:
    v = E.vol_table(d).dropna()
    if len(v) > 200:
        b_ = v.groupby(pd.qcut(v["pred"], 10, duplicates="drop"), observed=True)[["pred", "actual"]].mean() * 100
        lo, hi = float(b_.min().min()) * .9, float(b_.max().max()) * 1.05
        fig = go.Figure()
        fig.add_scatter(x=[lo, hi], y=[lo, hi], mode="lines", line=dict(color=K.REF, dash="dot", width=1.4), name="Perfect", hoverinfo="skip")
        fig.add_scatter(x=b_["pred"], y=b_["actual"], mode="markers+lines", marker=dict(size=9, color=K.MAIN), line=dict(color=K.MAIN, width=1.6), name="Model", hovertemplate="Expected %{x:.0f}%<br>Happened %{y:.0f}%<extra></extra>")
        K.style_fig(fig, 320).update_layout(hovermode="closest", legend=dict(y=1.02, yanchor="bottom")).update_xaxes(title="expected yearly swings", ticksuffix="%").update_yaxes(ticksuffix="%")
        K.show(fig, "Did it judge risk right?", key="vol")

by = pd.Series({str(y): E.ic_stats(g, h)["ic"] for y, g in df.groupby("year")}).dropna()
K.show(T.bars(by.index, by.values, [f"{y}: {v:+.3f}" for y, v in by.items()], h=260), "Skill in each year", key="years")
st.caption("Past results, not advice. Only companies in the NIFTY 500 today are counted, which flatters them.")
