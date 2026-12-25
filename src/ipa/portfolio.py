"""Holdings/transactions parsing, positions, valuation, XIRR, portfolio return series."""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from . import config as C
from .universe import load_universe, symbol_to_ticker

ALIASES = {
    "symbol": ["symbol", "instrument", "scrip", "stock", "ticker", "tradingsymbol", "name", "isin", "stock name"],
    "qty": ["qty", "qty.", "quantity", "shares", "units", "quantity available"],
    "price": ["price", "avg_price", "avg. cost", "avg cost", "average price", "avg_cost", "buy price",
              "buy_price", "average cost", "trade price", "cost", "average buy price"],
    "date": ["date", "trade_date", "buy_date", "buy date", "trade date", "order_execution_time", "purchase date"],
    "side": ["side", "type", "trade_type", "trade type", "txn type", "transaction type", "buy/sell"],
}
TXN_COLS = ["date", "symbol", "side", "qty", "price"]

MAX_UPLOAD_BYTES = 5_000_000
MAX_ROWS = 50_000
MAX_UNZIPPED_BYTES = 100_000_000
HEADER_SCAN_ROWS, MAX_COLS = 50, 100
MAX_QTY, MAX_PRICE = 1e9, 1e7
SYMBOL_OK = re.compile(r"^[A-Z0-9][A-Z0-9 &.\-_]{0,39}$")     # NSE symbols, ISINs and company names; nothing that can carry markup or a formula
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(df: pd.DataFrame) -> pd.DataFrame:
    """Neutralise spreadsheet formula injection in text cells before a CSV is exported (Excel runs cells that start with = + - @)."""
    out = df.copy()
    for c in out.columns:
        if not (pd.api.types.is_numeric_dtype(out[c]) or pd.api.types.is_datetime64_any_dtype(out[c])):       # text is `object` in pandas 2, `str` in pandas 3
            out[c] = out[c].map(lambda v: "'" + v if isinstance(v, str) and v.startswith(FORMULA_START) else v)
    return out


def parse_dates(s: pd.Series) -> pd.Series:
    """ISO dates (2024-03-12) are read as year-month-day. Only other formats (12/03/2024, 12-Mar-24) are read day-first.
    A blanket dayfirst=True silently swaps month and day for ISO strings, which corrupts holding periods and XIRR."""
    s = s.astype(str).str.strip()
    iso = s.str.match(r"^\d{4}-\d{1,2}-\d{1,2}")
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    if iso.any():
        out[iso] = pd.to_datetime(s[iso].str[:10], format="%Y-%m-%d", errors="coerce")
    if (~iso).any():
        out[~iso] = pd.to_datetime(s[~iso], errors="coerce", dayfirst=True, format="mixed")
    return out.dt.normalize()


def _norm(c: str) -> str:
    return re.sub(r"\s+", " ", str(c).strip().lower())


def _read_excel(raw: bytes) -> pd.DataFrame:
    """First sheet that has a holdings table. Brokers put title and summary rows above it (Zerodha: header on row 23),
    and repeat the same holdings on a "Combined" sheet, so sheets are never added together."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            size = sum(i.file_size for i in z.infolist())
        if size > MAX_UNZIPPED_BYTES:
            raise ValueError("too large")
        sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None, header=None, dtype=str, engine="openpyxl", nrows=MAX_ROWS + HEADER_SCAN_ROWS)
    except Exception:
        raise ValueError("Could not read this Excel file. Save it as .xlsx or CSV and try again.") from None
    for df in sheets.values():
        df = df.iloc[:, :MAX_COLS]
        for i in range(min(HEADER_SCAN_ROWS, len(df))):
            cols = [_norm(c) for c in df.iloc[i]]
            if all(any(n in cols for n in ALIASES[k]) for k in ("symbol", "qty", "price")):
                out = df.iloc[i + 1:].reset_index(drop=True)
                out.columns = cols
                return out.loc[:, ~out.columns.duplicated()]
    raise ValueError("No holdings table found in this Excel file. Need symbol, quantity, price.")



def parse_upload(raw: pd.DataFrame | bytes | str, default_date: date | None = None) -> pd.DataFrame:
    """Accepts a holdings export or a tradebook. Returns transactions: date, symbol, side(+1/-1), qty, price."""
    if isinstance(raw, (bytes, str)):
        if len(raw) > MAX_UPLOAD_BYTES:
            raise ValueError("File is too large (limit 5 MB). Export only your holdings or tradebook.")
        if isinstance(raw, bytes) and raw.startswith(b"PK\x03\x04"):       # .xlsx is a zip archive
            raw = _read_excel(raw)
    if isinstance(raw, (bytes, str)):
        try:
            raw = pd.read_csv(io.BytesIO(raw) if isinstance(raw, bytes) else io.StringIO(raw), nrows=MAX_ROWS + 1, dtype=str, encoding_errors="replace")
        except Exception:
            raise ValueError("Could not read this file as a CSV.") from None
    if len(raw) > MAX_ROWS:
        raise ValueError(f"Too many rows (limit {MAX_ROWS:,}).")
    df = raw.copy()
    df.columns = [_norm(c) for c in df.columns]
    pick = {}
    for key, names in ALIASES.items():
        for n in names:
            if n in df.columns:
                pick[key] = n
                break
    missing = [k for k in ("symbol", "qty", "price") if k not in pick]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}. Need symbol, quantity, price.")
    out = pd.DataFrame({
        "symbol": df[pick["symbol"]].astype(str).str.strip().str.upper(),
        "qty": pd.to_numeric(df[pick["qty"]].astype(str).str.replace(",", ""), errors="coerce"),
        "price": pd.to_numeric(df[pick["price"]].astype(str).str.replace(",", ""), errors="coerce"),
    })
    if "date" in pick:
        out["date"] = parse_dates(df[pick["date"]])
    else:
        out["date"] = pd.NaT
    if default_date is not None:
        out["date"] = out["date"].fillna(pd.Timestamp(default_date))
    if "side" in pick:
        s = df[pick["side"]].astype(str).str.lower()
        out["side"] = np.where(s.str.contains("sell|^s$"), -1, 1)
    else:
        out["side"] = 1
    out["symbol"] = out["symbol"].str.replace(r"\.(NS|BO)$", "", regex=True).str.replace(r"-(EQ|BE)$", "", regex=True)
    out = out.dropna(subset=["qty", "price"])
    out = out[(out["qty"] > 0) & (out["price"] > 0) & (out["qty"] <= MAX_QTY) & (out["price"] <= MAX_PRICE)]
    out = out[out["symbol"].str.match(SYMBOL_OK)]                                    # drops rows with markup, formulas or junk in the symbol
    if out.empty:
        raise ValueError("No valid rows found. Check the symbol, quantity and price columns.")
    # map ISIN / company names if needed
    uni = load_universe()
    known = set(uni["symbol"])
    by_isin = dict(zip(uni["isin"], uni["symbol"]))
    by_name = {n.lower(): s for n, s in zip(uni["name"], uni["symbol"])}
    out["symbol"] = out["symbol"].map(lambda s: s if s in known else by_isin.get(s, by_name.get(s.lower(), s)))
    out["ticker"] = out["symbol"].map(symbol_to_ticker)
    return out[TXN_COLS + ["ticker"]].reset_index(drop=True)


def unknown_symbols(txns: pd.DataFrame, close: pd.DataFrame) -> list[str]:
    return sorted(set(txns["ticker"]) - set(close.columns))


def positions(txns: pd.DataFrame) -> pd.DataFrame:
    """Average-cost positions from transactions (chronological)."""
    rows = {}
    for t in txns.sort_values("date", na_position="first").itertuples():
        p = rows.setdefault(t.ticker, {"symbol": t.symbol, "qty": 0.0, "cost": 0.0, "first_buy": pd.NaT, "realized": 0.0})
        if t.side > 0:
            p["qty"] += t.qty
            p["cost"] += t.qty * t.price
            if pd.isna(p["first_buy"]):
                p["first_buy"] = t.date
        else:
            q = min(t.qty, p["qty"])
            avg = p["cost"] / p["qty"] if p["qty"] else t.price
            p["realized"] += q * (t.price - avg)
            p["qty"] -= q
            p["cost"] -= q * avg
    df = pd.DataFrame.from_dict(rows, orient="index")
    df.index.name = "ticker"
    df = df[df["qty"] > 1e-9].copy()
    df["avg_price"] = df["cost"] / df["qty"]
    return df.reset_index()


def valuation(pos: pd.DataFrame, prices: pd.Series, meta: pd.DataFrame | None = None) -> pd.DataFrame:
    v = pos.copy()
    v["ltp"] = v["ticker"].map(prices)
    v["value"] = v["qty"] * v["ltp"]
    v["invested"] = v["cost"]
    v["pnl"] = v["value"] - v["invested"]
    v["pnl_pct"] = v["pnl"] / v["invested"]
    v["weight"] = v["value"] / v["value"].sum()
    if meta is not None:
        v = v.merge(meta[["ticker", "name", "sector"]], on="ticker", how="left")
        v["sector"] = v["sector"].fillna("Other")
    return v


def xirr(cashflows: pd.Series) -> float:
    """cashflows indexed by date; negative = invested, positive = received/terminal value."""
    cf = cashflows.groupby(level=0).sum().sort_index()
    if len(cf) < 2 or not ((cf < 0).any() and (cf > 0).any()):
        return float("nan")
    t = (cf.index - cf.index[0]).days.values / 365.0
    v = cf.values

    def f(r):
        return np.sum(v / (1 + r) ** t)

    try:
        return brentq(f, -0.99, 100, maxiter=500)
    except ValueError:
        return float("nan")


def portfolio_xirr(txns: pd.DataFrame, current_value: float, asof: pd.Timestamp) -> float:
    """NaN unless every row has a date: leaving undated buys out would make the return look far better than it is."""
    t = txns.dropna(subset=["date"])
    if t.empty or len(t) < len(txns):
        return float("nan")
    flows = pd.Series((-t["side"] * t["qty"] * t["price"]).values, index=pd.DatetimeIndex(t["date"]))
    flows.loc[asof] = flows.get(asof, 0) + current_value
    return xirr(flows)


def daily_values(txns: pd.DataFrame, close: pd.DataFrame) -> pd.DataFrame:
    """Quantity held per ticker per day (shares), aligned to trading days."""
    t = txns.dropna(subset=["date"]).copy()
    t["signed"] = t["side"] * t["qty"]
    idx = close.index[close.index >= t["date"].min()]
    q = (t.pivot_table(index="date", columns="ticker", values="signed", aggfunc="sum")
          .reindex(idx.union(t["date"].unique())).fillna(0).cumsum().reindex(idx))
    return q


def portfolio_returns(txns: pd.DataFrame, close: pd.DataFrame) -> pd.Series:
    """Daily time-weighted return: yesterday's holdings × today's price move / yesterday's value."""
    q = daily_values(txns, close)
    px = close[q.columns].reindex(q.index).ffill()
    val = (q * px).sum(axis=1)
    pnl = (q.shift(1) * px.diff()).sum(axis=1)
    r = (pnl / val.shift(1)).replace([np.inf, -np.inf], np.nan).dropna()
    return r


def value_history(txns: pd.DataFrame, close: pd.DataFrame, bench: pd.Series) -> pd.DataFrame:
    """Per trading day: value of the holdings, net money put in, and what the same cash flows in the benchmark would be worth.
    Empty unless every row has a date, because undated buys would distort all three."""
    t = txns.dropna(subset=["date"])
    if t.empty or len(t) < len(txns):
        return pd.DataFrame(columns=["value", "put_in", "bench"])
    q = daily_values(t, close)
    b = bench.reindex(q.index).ffill().bfill()
    pos = q.index.searchsorted(pd.DatetimeIndex(t["date"]))                    # weekend trades count from the next trading day
    ok = pos < len(q.index)
    flow = pd.Series((t["side"] * t["qty"] * t["price"]).values[ok], index=q.index[pos[ok]]).groupby(level=0).sum().reindex(q.index).fillna(0)
    px = close[q.columns].reindex(q.index).ffill()
    return pd.DataFrame({"value": (q * px).sum(axis=1), "put_in": flow.cumsum(), "bench": (flow / b).cumsum() * b})


def current_weights_returns(weights: pd.Series, close: pd.DataFrame, lookback: int = 756) -> pd.Series:
    """Hypothetical return history if today's weights had been held (daily rebalanced)."""
    r = close[weights.index].pct_change(fill_method=None).tail(lookback)
    w = weights.reindex(r.columns)
    avail = r.notna()
    wn = avail.mul(w, axis=1)
    wn = wn.div(wn.sum(axis=1), axis=0)
    return (r.fillna(0) * wn).sum(axis=1)


def fetch_splits(tickers: list[str]) -> dict[str, pd.Series]:
    """Split/bonus events from Yahoo (bonus issues appear as split ratios). Empty on failure."""
    import yfinance as yf
    out = {}
    for t in tickers:
        try:
            sp = yf.Ticker(t).splits
            if sp is not None and len(sp):
                sp.index = pd.to_datetime(sp.index).tz_localize(None).normalize()
                out[t] = sp
        except Exception:
            pass
    return out


SPLIT_CACHE = C.DATA / "cache" / "splits.json"
SPLIT_TTL_DAYS = 7


def splits_for(tickers: list[str]) -> dict[str, pd.Series]:
    """Split and bonus events, cached on disk for a week so the page does not hit Yahoo on every run."""
    import json
    import time
    cache = {}
    if SPLIT_CACHE.exists():
        try:
            cache = json.loads(SPLIT_CACHE.read_text())
        except Exception:
            cache = {}
    now = time.time()
    need = [t for t in tickers if t not in cache or now - cache[t].get("ts", 0) > SPLIT_TTL_DAYS * 86400]
    if need:
        got = fetch_splits(need)
        for t in need:
            sp = got.get(t)
            cache[t] = {"ts": now, "events": {str(d.date()): float(r) for d, r in (sp.items() if sp is not None else [])}}
        SPLIT_CACHE.parent.mkdir(parents=True, exist_ok=True)
        SPLIT_CACHE.write_text(json.dumps(cache))
    out = {}
    for t in tickers:
        ev = cache.get(t, {}).get("events", {})
        if ev:
            out[t] = pd.Series(ev, dtype=float).rename_axis("date")
            out[t].index = pd.to_datetime(out[t].index)
    return out


def adjust_for_splits(txns: pd.DataFrame, splits: dict[str, pd.Series]) -> pd.DataFrame:
    """Restate pre-split trades in today's share terms so quantity matches adjusted prices."""
    t = txns.copy()
    for tk, sp in splits.items():
        m = (t["ticker"] == tk) & t["date"].notna()
        for d, ratio in sp.items():
            mm = m & (t["date"] < d)
            t.loc[mm, "qty"] *= ratio
            t.loc[mm, "price"] /= ratio
    return t
