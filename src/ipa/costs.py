"""Transaction costs and capital-gains tax (India, delivery equity)."""
from . import config as C


def trade_cost(value: float, side: str, brokerage: float = 0.0) -> float:
    """Total charges in INR for one delivery trade of `value`."""
    stt = C.STT * value
    exch = C.EXCH_TXN * value
    sebi = C.SEBI_FEE * value
    gst = C.GST * (brokerage + exch + sebi)
    stamp = C.STAMP_BUY * value if side.upper() == "BUY" else 0.0
    dp = C.DP_CHARGE_SELL if side.upper() == "SELL" else 0.0
    return brokerage + stt + exch + sebi + gst + stamp + dp


def capital_gains_tax(stcg: float, ltcg: float) -> float:
    """Tax on realised gains (losses offset within same class, STCL can offset LTCG)."""
    if stcg < 0 and ltcg > 0:
        ltcg += stcg
        stcg = 0
    elif ltcg < 0 and stcg > 0:
        stcg += ltcg
        ltcg = 0
    return max(stcg, 0) * C.STCG_RATE + max(ltcg - C.LTCG_EXEMPT, 0) * C.LTCG_RATE
