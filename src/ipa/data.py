"""Price data: download (yfinance, adjusted), validate, cache as parquet, load."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import yfinance as yf

from . import config as C
from .universe import load_universe

FIELDS = ["Open", "High", "Low", "Close", "Volume"]


def _download(tickers: list[str], start: str, retries: int = 3) -> pd.DataFrame:
    for i in range(retries):
        try:
            d = yf.download(tickers, start=start, auto_adjust=True, progress=False,
                            group_by="column", threads=True)
            if d is not None and len(d):
                return d
        except Exception:
            pass
        time.sleep(2 * (i + 1))
    return pd.DataFrame()


def clean_prices(close: pd.DataFrame, max_abs_ret: float = 0.6) -> pd.DataFrame:
    """Drop empty rows, forward-fill short gaps, null out split-glitch jumps (|1d ret| > 60%)."""
    close = close.dropna(how="all").sort_index()
    close = close[~close.index.duplicated()]
    r = close.pct_change(fill_method=None)
    glitch = (r.abs() > max_abs_ret) & (close.shift(-1).div(close.shift(1)).sub(1).abs() < 0.3)
    close = close.mask(glitch)  # one-day spikes that revert
    return close.ffill(limit=5)


def update_prices(batch: int = 40, start: str = C.START_DATE, universe_limit: int | None = None) -> None:
    C.RAW.mkdir(parents=True, exist_ok=True)
    uni = load_universe()
    tickers = uni["ticker"].tolist()[:universe_limit]
    frames: dict[str, list[pd.DataFrame]] = {f: [] for f in FIELDS}
    for i in range(0, len(tickers), batch):
        d = _download(tickers[i:i + batch], start)
        if d.empty:
            continue
        for f in FIELDS:
            if f in d.columns.get_level_values(0):
                frames[f].append(d[f])
        print(f"downloaded {min(i + batch, len(tickers))}/{len(tickers)}", flush=True)
    for f in FIELDS:
        wide = pd.concat(frames[f], axis=1)
        wide = wide.loc[:, ~wide.columns.duplicated()]
        wide.index = pd.to_datetime(wide.index).tz_localize(None)
        if f == "Close":
            wide = clean_prices(wide)
        wide.to_parquet(C.RAW / f"{f.lower()}.parquet")
    # market series
    series = {"NIFTY": C.BENCHMARK, "VIX": C.VIX, **C.EXTRA_SERIES}
    d = _download(list(series.values()), start)
    m = d["Close"].rename(columns={v: k for k, v in series.items()})
    m.index = pd.to_datetime(m.index).tz_localize(None)
    m.dropna(subset=["NIFTY"]).ffill(limit=5).to_parquet(C.RAW / "market.parquet")
    print("saved", C.RAW)


def load(field: str = "close") -> pd.DataFrame:
    return pd.read_parquet(C.RAW / f"{field}.parquet")


def load_market() -> pd.DataFrame:
    m = pd.read_parquet(C.RAW / "market.parquet")
    return m.loc[m.index.isin(load("close").index)]  # only real Indian trading days


def data_ready() -> bool:
    return (C.RAW / "close.parquet").exists() and (C.RAW / "market.parquet").exists()


def last_data_date() -> pd.Timestamp:
    return load("close").index.max()


def live_quotes(tickers: list[str]) -> pd.Series:
    """Latest available close per ticker (delayed). Falls back to cached prices."""
    cached = load("close").ffill().iloc[-1]
    try:
        d = yf.download(tickers, period="5d", auto_adjust=True, progress=False)["Close"]
        if isinstance(d, pd.Series):
            d = d.to_frame(tickers[0])
        live = d.ffill().iloc[-1]
        return live.combine_first(cached.reindex(tickers))
    except Exception:
        return cached.reindex(tickers)
