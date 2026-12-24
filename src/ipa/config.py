from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
MODELS = DATA / "models"
LOG = DATA / "log"
UNIVERSE_CSV = DATA / "nifty500.csv"
NSE_LIST_URL = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"

START_DATE = "2016-01-01"
BENCHMARK = "^NSEI"          # NIFTY 50
VIX = "^INDIAVIX"
EXTRA_SERIES = {"USDINR": "INR=X", "CRUDE": "BZ=F", "SP500": "^GSPC", "BANKNIFTY": "^NSEBANK"}

TRADING_DAYS = 252
RISK_FREE = 0.07             # annual, ~10y G-Sec / T-bill proxy
HORIZONS = (1, 5, 21, 63)    # trading days

# Delivery-equity costs (approximate; verify against your broker)
STT = 0.001                  # on buy and sell
EXCH_TXN = 0.0000297
SEBI_FEE = 0.000001
STAMP_BUY = 0.00015
GST = 0.18
DP_CHARGE_SELL = 15.93       # INR per scrip sold
SLIPPAGE = 0.0005

# Capital gains (Budget 2024 rules, verify current)
STCG_RATE = 0.20
LTCG_RATE = 0.125
LTCG_EXEMPT = 125_000
