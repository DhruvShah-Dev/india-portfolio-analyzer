"""NIFTY 500 constituents (symbol, name, industry, ISIN)."""
import pandas as pd
import requests

from .config import NSE_LIST_URL, UNIVERSE_CSV


def refresh_universe() -> pd.DataFrame:
    r = requests.get(NSE_LIST_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    UNIVERSE_CSV.write_bytes(r.content)
    return load_universe()


def load_universe() -> pd.DataFrame:
    df = pd.read_csv(UNIVERSE_CSV)
    df = df.rename(columns={"Company Name": "name", "Industry": "sector", "Symbol": "symbol", "ISIN Code": "isin"})
    df["ticker"] = df["symbol"].str.strip() + ".NS"
    return df[["symbol", "ticker", "name", "sector", "isin"]].drop_duplicates("symbol").reset_index(drop=True)


def symbol_to_ticker(symbol: str) -> str:
    s = symbol.strip().upper().replace(".NS", "").replace("NSE:", "")
    return s + ".NS"
