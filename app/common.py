"""Shared state, loaders and formatting for the Streamlit app."""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import sim_theme as T
from help_text import HELP

from ipa import config as C
from ipa import data as D
from ipa import portfolio as P
from ipa import signals as S
from ipa.universe import load_universe

PORTFOLIO_FILE = C.DATA / "portfolio.csv"

# ---- palette (see sim_theme.py): green / red only for gain / loss, always paired with a sign or arrow
BG, SURFACE, SURFACE2, BORDER = T.BLACK, T.PANEL, "#1A1A1A", T.LINE
TEXT, MUTED = T.WHITE, T.GREY
GREEN, RED = T.UP, T.DOWN
MAIN, REF, FAINT = T.WHITE, T.GREY, T.DIM            # the series that matters, what it is compared with, background
BLUE, AMBER = "#5B9DFF", "#E0A030"                   # only for the indicator lines on the trader chart
GAIN_RGBA, LOSS_RGBA = T.UP_FILL, T.DOWN_FILL

CSS = T.CSS + f"""<style>
.block-container {{ padding-top:1.6rem; }}
[data-testid="stCaptionContainer"] p {{ font-size:.9rem; }}
[data-testid="stSidebar"] a span {{ font-size:1.05rem; }}
[data-testid="stSidebar"] a[aria-current="page"] {{ background:#1C1C1C !important; border-radius:0; }}
[data-testid="stHeader"] {{ background:transparent; }}
.stApp [data-testid="stMarkdownContainer"] a {{ color:{TEXT}; text-underline-offset:3px; }}
.kpi {{ border-top:1px solid {BORDER}; padding:.7rem 0; margin-bottom:.4rem; font-family:{T.MONO}; }}
.kpi .s.ph {{ visibility:hidden; }}
.kpi .l {{ color:{MUTED}; font-size:.78rem; white-space:nowrap; }}
.kpi .v {{ font-size:1.5rem; white-space:nowrap; font-weight:600; color:{TEXT}; line-height:1.3; }}
.kpi .s {{ font-size:.85rem; color:{MUTED}; }}
.kpi.pos .v, .kpi .s.pos {{ color:{GREEN}; }} .kpi.neg .v, .kpi .s.neg {{ color:{RED}; }}
.freshness {{ color:{MUTED}; font-size:.85rem; margin:-.4rem 0 .6rem; }} .freshness b {{ color:{TEXT}; font-weight:500; }}
[data-testid="stFileUploader"] section {{ background:{BG} !important; border:1px dashed #5A5A5A; border-radius:0; }}
[data-testid="stDataFrame"] {{ border:1px solid {BORDER}; border-radius:0; overflow:hidden; }}
hr {{ border-color:{BORDER}; }}
</style>"""


TERMS_VERSION = "2026-12-24"                                     # change it with TERMS.md: everyone is asked again
TERMS_FILE = C.DATA / ".terms_accepted"
REPO = "https://github.com/DhruvShah-Dev/india-portfolio-analyzer/blob/main"


def _terms_ok() -> bool:
    import os
    if os.environ.get("IPA_SKIP_TERMS") == "1":                    # tests only
        return True
    if st.session_state.get("terms_ok"):
        return True
    if TERMS_FILE.exists() and TERMS_FILE.read_text().split("|")[0] == TERMS_VERSION:
        st.session_state["terms_ok"] = True
        return True
    return False


def _legal_text():
    for f in ("TERMS.md", "DISCLAIMER.md"):
        p = ROOT / f
        if p.exists():
            st.markdown(p.read_text(encoding="utf-8").replace("](docs/", f"]({REPO}/docs/").replace("](LICENSE", f"]({REPO}/LICENSE").replace("](TERMS.md", f"]({REPO}/TERMS.md").replace("](DISCLAIMER.md", f"]({REPO}/DISCLAIMER.md"))


def _terms_gate():
    st.markdown('<div class="sim-title">Before you start</div>', unsafe_allow_html=True)
    st.markdown("- **Not investment advice.** The author is not registered with SEBI or any other regulator.\n"
                "- **You can lose some or all of your money.** Signals and forecasts are formula results from past data and can be wrong.\n"
                "- **Provided as is.** No warranty. To the extent the law allows, the author is not liable for any loss.\n"
                "- **For your own use.** Do not share or sell its signals.\n"
                "- Your portfolio stays on this computer.")
    with st.expander("Read the full Terms and Disclaimer"):
        _legal_text()
    yes = [st.checkbox("I understand this is not investment advice, and I make my own decisions"),
           st.checkbox("I understand I can lose money, and results can be wrong"),
           st.checkbox("I am 18 or older, and I have read and accept the Terms and Disclaimer")]
    if st.button("Continue", disabled=not all(yes)):
        TERMS_FILE.write_text(f"{TERMS_VERSION}|{pd.Timestamp.now():%Y-%m-%d %H:%M}")
        st.session_state["terms_ok"] = True
        st.rerun()
    st.stop()


@st.dialog("Terms and Disclaimer", width="large")
def _legal_dialog():
    _legal_text()


def setup(title: str):
    """Page chrome. st.set_page_config lives in the router (app/Home.py)."""
    st.markdown(CSS, unsafe_allow_html=True)
    if not _terms_ok():
        _terms_gate()
    with st.sidebar:
        st.caption("Not investment advice. Not SEBI-registered. You can lose money.")
        if st.button("Terms and Disclaimer", key="legal", type="tertiary"):
            _legal_dialog()


def header(title: str, fresh: bool = True):
    """Page title plus one line saying how old the data is (flagged after 3 days)."""
    st.markdown(f'<div class="sim-title" role="heading" aria-level="1">{title}</div>', unsafe_allow_html=True)
    if fresh and D.data_ready():
        d = D.last_data_date()
        age = (pd.Timestamp.today().normalize() - d.normalize()).days
        stale = age > 3
        note = "today" if age <= 0 else f"{age} day{'s' if age != 1 else ''} old"
        hint = " · run update_data.py" if stale else ""
        st.markdown(f'<div class="freshness">{"⚠ " if stale else ""}Prices as of <b>{d:%d %b %Y}</b> · {note}{hint}</div>', unsafe_allow_html=True)


def table(obj, **kw):
    """st.dataframe that shows every row (up to 40) instead of a small scroll box; long tables get a fixed, tall box."""
    n = len(getattr(obj, "data", obj))
    kw.setdefault("width", "stretch")
    kw.setdefault("height", 39 * (n + 1) + 4 if n <= 40 else 640)
    return st.dataframe(obj, **kw)


def kpi(label: str, value: str, sub: str | None = None, tone: str | None = None, sub_tone: str | None = "same", help: str | None = None):
    """Card. tone 'pos'/'neg' colours the value and (unless sub_tone says otherwise) the sub-line, with ▲/▼ so colour is never the only cue."""
    st_ = tone if sub_tone == "same" else sub_tone
    arrow = {"pos": "▲ ", "neg": "▼ "}.get(st_, "")
    sub_html = f'<div class="s {st_ or ""}">{arrow}{sub}</div>' if sub else '<div class="s ph">&nbsp;</div>'
    st.markdown(f'<div class="kpi {tone or ""}"><div class="l">{label}{T.tip(help)}</div><div class="v">{value}</div>{sub_html}</div>',
                unsafe_allow_html=True)


def tone(x: float) -> str | None:
    return None if x is None or x != x or x == 0 else ("pos" if x > 0 else "neg")


# ---------- formatting ----------
def inr(x: float, compact: bool = True) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = "-" if x < 0 else ""
    a = abs(x)
    if compact and a >= 1e7:
        return f"{s}₹{a/1e7:.2f} Cr"
    if compact and a >= 1e5:
        return f"{s}₹{a/1e5:.2f} L"
    return f"{s}₹{a:,.0f}"


def pct(x: float, d: int = 1, sign: bool = False) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return f"{x*100:+.{d}f}%" if sign else f"{x*100:.{d}f}%"


def style_fig(fig: go.Figure, h: int = 340, legend: bool = True) -> go.Figure:
    return T._style(fig, h, legend)


def toggle(at, label: str, value: bool = False, key: str | None = None, help: str = "") -> bool:
    """A switch with its (i) beside it. Streamlit puts the (i) inside the label, where a tap flips the switch instead."""
    with at.container(horizontal=True, vertical_alignment="center", gap="small"):
        on = st.toggle(label, value, key=key)
        st.markdown(f'<div class="tipbox">{T.tip(help)}</div>', unsafe_allow_html=True, width="content")
    return on


def section(title: str, help: str | None = None, anchor=False):
    """Small heading with an (i) when help_text.py has words for it."""
    st.subheader(title, anchor=anchor, help=help or HELP.get(title))


def show(fig: go.Figure, title: str | None = None, key: str | None = None, help: str | None = None, **kw):
    """Draw a chart. Its title becomes a small page heading, so it can never collide with the legend."""
    title = title or fig.layout.title.text
    fig.update_layout(title=None)
    if title:
        section(title, help or HELP.get(key) or HELP.get(title))
    return st.plotly_chart(fig, width="stretch", theme=None, config=T.CFG, key=key, **kw)


def headline(*a, **k):
    st.markdown(T.headline(*a, **k), unsafe_allow_html=True)


def facts(items):
    st.markdown(T.facts(items), unsafe_allow_html=True)


def signal_style(v: str) -> str:
    return {"BUY": f"color:{GREEN};font-weight:700", "ADD": f"color:{GREEN};font-weight:700",
            "SELL": f"color:{RED};font-weight:700", "TRIM": f"color:{RED};font-weight:700"}.get(v, f"color:{MUTED}")


def gain_style(v) -> str:
    return f"color:{GREEN}" if v > 0 else (f"color:{RED}" if v < 0 else "")


SECTOR_SHORT = {"Automobile and Auto Components": "Auto & components", "Fast Moving Consumer Goods": "FMCG", "Oil Gas & Consumable Fuels": "Oil, gas & fuels",
                "Information Technology": "IT", "Construction Materials": "Cement & materials", "Consumer Durables": "Consumer durables",
                "Capital Goods": "Capital goods", "Financial Services": "Financials", "Metals & Mining": "Metals & mining", "Consumer Services": "Consumer services",
                "Telecommunication": "Telecom", "Media Entertainment & Publication": "Media", "Realty": "Realty", "Services": "Services", "Healthcare": "Healthcare"}
short_sector = lambda s: SECTOR_SHORT.get(s, s)

SIGNAL_LABEL = {"BUY": "▲ BUY", "ADD": "▲ ADD", "SELL": "▼ SELL", "TRIM": "▼ TRIM", "HOLD": "● HOLD"}
DIVERGING = [[0, "#D93A3A"], [0.5, SURFACE2], [1, "#00A353"]]   # loss → neutral → gain


# ---------- data ----------
@st.cache_data(ttl=600, show_spinner=False)
def close() -> pd.DataFrame:
    return D.load("close")


@st.cache_data(ttl=600, show_spinner=False)
def market() -> pd.DataFrame:
    return D.load_market()


@st.cache_data(ttl=600, show_spinner=False)
def meta() -> pd.DataFrame:
    return load_universe()


@st.cache_data(ttl=600, show_spinner=False)
def metrics() -> dict:
    f = C.MODELS / "metrics.json"
    return json.load(open(f)) if f.exists() else {}


@st.cache_data(ttl=600, show_spinner=False)
def signals_df() -> pd.DataFrame:
    f = C.MODELS / "latest_final.parquet"           # blend + trade plan, when built
    if not f.exists():
        f = C.MODELS / "latest.parquet"
    if not f.exists():
        return pd.DataFrame()
    return S.build_signals(pd.read_parquet(f), meta())


@st.cache_data(ttl=300, show_spinner=False)
def quotes(tickers: tuple) -> pd.Series:
    return D.live_quotes(list(tickers))


def require_data():
    if not D.data_ready():
        st.error("No data yet. Run: `python scripts/update_data.py`")
        st.stop()


# ---------- portfolio state ----------
def get_txns() -> pd.DataFrame | None:
    if "txns" not in st.session_state:
        if PORTFOLIO_FILE.exists():
            t = pd.read_csv(PORTFOLIO_FILE, parse_dates=["date"])
            st.session_state["txns"] = t
        else:
            st.session_state["txns"] = None
    return st.session_state["txns"]


def set_txns(t: pd.DataFrame | None):
    st.session_state["txns"] = t
    if t is None:
        PORTFOLIO_FILE.unlink(missing_ok=True)
    else:
        t.to_csv(PORTFOLIO_FILE, index=False)


def current_portfolio():
    """Returns (txns, positions-valuation df) or stops the page if there is no portfolio."""
    require_data()
    t = get_txns()
    if t is None or t.empty:
        st.info("Add your holdings on the **Portfolio** page first.")
        st.stop()
    cl = close()
    t = t[t["ticker"].isin(cl.columns)]
    try:
        t = P.adjust_for_splits(t, P.splits_for(sorted(t["ticker"].unique())))      # restate pre-split / bonus trades in today's shares
    except Exception:
        pass                                                                         # offline: keep raw trades; the cost-price warning still fires
    pos = P.positions(t)
    px = quotes(tuple(pos["ticker"]))
    val = P.valuation(pos, px, meta())
    return t, val


def returns_for(val: pd.DataFrame, txns: pd.DataFrame, mode: str) -> pd.Series:
    cl = close()
    if mode == "Actual history" and txns["date"].notna().any():
        r = P.portfolio_returns(txns, cl)
        if len(r) > 60:
            return r
    w = val.set_index("ticker")["weight"]
    return P.current_weights_returns(w, cl, 756)
