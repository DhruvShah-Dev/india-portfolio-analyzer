import numpy as np
import pandas as pd
import streamlit as st

import common as K
import sim_theme as T
from ipa import portfolio as P
from ipa import signals as SG

K.setup("Portfolio")
K.require_data()
K.header("Portfolio")

txns = K.get_txns()
SAMPLE = K.ROOT / "sample" / "sample_holdings.csv"

if txns is None or txns.empty:
    c1, c2 = st.columns([3, 1])
    up = c1.file_uploader("Holdings or tradebook, Excel or CSV (Zerodha, Groww, Upstox…)", type=["xlsx", "csv"], help="Download your holdings file from your broker's website and drop it here. It stays on this computer.")
    default_date = c2.date_input("Buy date if missing", value=pd.Timestamp.today() - pd.Timedelta(days=365), help="Used only for rows without a date. It affects your yearly return and the history chart.")
    if up is not None:
        try:
            K.set_txns(P.parse_upload(up.getvalue(), default_date=default_date))
            st.rerun()
        except ValueError as e:
            st.error(str(e))
        except Exception:
            st.error("Could not read this file. Use an Excel or CSV file with symbol, quantity, price.")
    if st.button("Try sample portfolio"):
        K.set_txns(P.parse_upload(SAMPLE.read_bytes()))
        st.rerun()
    st.caption("Needs: symbol, quantity, price. Optional: date, buy/sell.")
    st.stop()

with st.sidebar:
    if st.button("Replace portfolio"):
        K.set_txns(None)
        st.rerun()
    st.download_button("Export CSV", P.csv_safe(txns).to_csv(index=False), "portfolio.csv")

txns, val = K.current_portfolio()
cl = K.close()
bad = P.unknown_symbols(K.get_txns(), cl)
if bad:
    st.warning(f"Not in NIFTY 500 data, skipped: {', '.join(bad)}")

sig = K.signals_df()
odd = val[(val["avg_price"] / val["ltp"] > 3) | (val["avg_price"] / val["ltp"] < 0.2)]
if len(odd):
    st.warning(f"Check cost price (split/bonus/demerger?): {', '.join(odd['symbol'])}")
total, invested = val["value"].sum(), val["invested"].sum()
pnl = total - invested
prev = cl.ffill().iloc[-2].reindex(val["ticker"])
day = float((val["qty"].values * (val["ltp"].values - prev.values)).sum())
xi = P.portfolio_xirr(txns, total, pd.Timestamp.today().normalize())
hist = P.value_history(txns, cl, K.market()["NIFTY"])

# actions
rows = []
for r in val.itertuples():
    s = sig.loc[r.ticker] if len(sig) and r.ticker in sig.index else None
    if s is None:
        rows.append(("HOLD", "no model data"))
    else:
        rows.append(SG.holding_action(s, r.pnl_pct, r.weight))
val["action"], val["why"] = zip(*rows)
has_plan = len(sig) and "stop" in sig.columns
val["stop"] = val["ticker"].map(sig["stop"]) if has_plan else np.nan
val["target"] = val["ticker"].map(sig["target"]) if has_plan else np.nan

cnt = val["action"].value_counts()
todo = [f"{cnt[k]} {k.lower()}" for k in ("SELL", "TRIM", "ADD") if k in cnt]
big = val.sort_values("weight", ascending=False).iloc[0]

st.markdown(T.hero(invested, total), unsafe_allow_html=True)
items = [("Today", f"{T.rs(day, True)} ({day / (total - day) * 100:+.1f}%)", T.tone(round(day))),
         ("Per year", K.pct(xi, 1, True) if not np.isnan(xi) else "–", T.tone(xi), "Your yearly return, counting when each rupee went in (XIRR). Needs a buy date for every holding."),
         ("Biggest holding", f"{big['symbol']} {big['weight'] * 100:.0f}%", None),
         ("To do", " · ".join(todo) or "Nothing", None, "From the Action column below.")]
if len(hist) > 5:
    items.insert(2, ("Same money in NIFTY", T.rs(hist["bench"].iloc[-1]), None, "What the same rupees, put in on the same days, would be worth in the NIFTY 50."))
K.facts(items)

if len(hist) > 5:
    put = hist["put_in"]
    K.show(T.money(hist["value"], None, hist["bench"], put, 340, you="Your holdings"), "Your money", key="money")

K.section("Holdings")
tbl = val.sort_values("value", ascending=False)
show = pd.DataFrame({
    "Stock": tbl["symbol"], "LTP": tbl["ltp"], "Value": tbl["value"],
    "P&L": tbl["pnl"], "P&L %": tbl["pnl_pct"] * 100, "Weight %": tbl["weight"] * 100,
    "Action": tbl["action"].map(K.SIGNAL_LABEL),
    "Stop → target": [f"₹{a:,.0f} → ₹{b:,.0f}" if a == a and b == b else "–" for a, b in zip(tbl["stop"], tbl["target"])],
    "Why": tbl["why"].map(lambda w: w.split(", ")[0].replace("weak model rank (", "model rank ").replace("strong model rank (", "model rank ").rstrip(")")),
})
if not has_plan:
    show = show.drop(columns=["Stop → target"])
ev = K.table(
    show.style.map(lambda v: K.signal_style(v.split()[-1]) if isinstance(v, str) and v[:1] in "▲▼●" else "", subset=["Action"])
        .map(K.gain_style, subset=["P&L", "P&L %"]),
    hide_index=True, on_select="rerun", selection_mode="single-row", key="hold_tbl",
    column_config={
        "Why": st.column_config.TextColumn(width="medium"),
        "Stop → target": st.column_config.TextColumn(help="Exit if the price closes below the stop (it trails up as the price rises). The target is the model's 1-month profit-taking level."),
        "LTP": st.column_config.NumberColumn(format="₹%,.2f"),
        "Value": st.column_config.NumberColumn(format="₹%,.0f"), "P&L": st.column_config.NumberColumn(format="%+,.0f"),
        "P&L %": st.column_config.NumberColumn(format="%+.1f%%"), "Weight %": st.column_config.NumberColumn(format="%.1f%%"),
    })

sel = ev.selection.rows if ev is not None and hasattr(ev, "selection") else []
if sel:
    pick = tbl.iloc[sel[0]]
    a, b = st.columns([4, 1])
    a.caption(f"{pick['symbol']}: {pick['qty']:,.0f} shares at an average of ₹{pick['avg_price']:,.2f}. {pick['action']}: {pick['why']}")
    if b.button(f"Open {pick['symbol']} in Screener"):
        st.session_state["focus_symbol"] = pick["symbol"]
        st.switch_page("views/4_Screener.py")
else:
    st.caption("Click a row for quantity, average cost and the full reason, and to open the stock in the Screener.")

left, right = st.columns(2)
short = lambda d: pd.concat([d.head(10), d.tail(10)]) if len(d) > 20 else d              # long lists: the 10 worst and 10 best
with left:
    by = short(val.sort_values("pnl"))
    K.show(T.bars(by["symbol"], by["pnl"], [f"{r.symbol}<br>{T.rs(r.pnl, True)} ({r.pnl_pct * 100:+.1f}%)" for r in by.itertuples()], h=max(170, 30 * len(by) + 60), prefix="₹", horizontal=True),
           "Profit / loss by stock", key="bystock")
with right:
    sec = val.assign(sector=val["sector"].map(K.short_sector)).groupby("sector")["value"].sum().sort_values() / total * 100
    K.show(T.bars(sec.index, sec.values, [f"{a}: {b:.1f}%" for a, b in sec.items()], h=max(170, 30 * len(sec) + 60), horizontal=True, color=K.REF, text=[f"{v:.0f}%" for v in sec]).update_xaxes(showticklabels=False, showgrid=False),
           "Where your money is", key="sector")
st.caption("Prices are delayed. Not investment advice.")
