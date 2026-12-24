# India Portfolio Analyzer

Local Streamlit app for NIFTY 500 investors (personal use, not investment advice; see [TERMS.md](TERMS.md)): upload holdings, see P&L / XIRR / risk, get 1-week to 3-month forecast ranges, BUY / HOLD / SELL signals, and optimizer trades. Single user, runs on your machine, free data (Yahoo Finance + NSE index list).

## Run

```bash
pip install -r requirements.txt
python scripts/update_data.py     # NIFTY 500 list + ~10y prices (≈3 min)
python scripts/train.py           # walk-forward evaluation + final models (≈25 min)
python scripts/backtest.py        # picks backtest for the Scorecard page
# deep models (needs torch; GPU recommended, ~50 min walk-forward on an RTX 2060)
python scripts/train_dl.py --wf --final      # out-of-sample + final GRU / TFT-lite ensembles (resumable)
python scripts/compare_models.py             # LightGBM vs deep vs blend, weights chosen on tuning period only
python scripts/backtest_timing.py            # buy/sell timing system backtest + meta-model
python scripts/make_plan.py                  # today's blended forecasts + entry / stop / size per stock
python scripts/daily.py                      # every day after the close: all of the daily steps (≈2 min)
streamlit run app/Home.py
python scripts/update_intraday.py         # hourly + 15-min bars for the 50 most liquid stocks (Yahoo keeps ~2 years / 60 days)
python scripts/run_strategies.py           # all strategies, train/test results, forecasts (about 1 minute)
python -m pytest tests            # 54 tests, run update_data.py first
```
**Daily routine:** `python scripts/daily.py` after the market closes, best the next morning before 9:15 am IST, because Yahoo can publish Indian prices more than 10 hours late. It updates prices and features, makes new predictions with the saved models, rebuilds the trade plan, and logs and scores predictions. Retrain monthly (`train.py`, `train_dl.py --wf --final`, `compare_models.py`, `backtest.py`, `backtest_timing.py`, `make_plan.py`), refresh strategies with `update_intraday.py` + `run_strategies.py`.

Legal and security: [TERMS.md](TERMS.md), [DISCLAIMER.md](DISCLAIMER.md), [docs/LEGAL_COMPLIANCE.md](docs/LEGAL_COMPLIANCE.md), [docs/SECURITY.md](docs/SECURITY.md).

## Pages
First launch asks you to accept the Terms of Use (once per terms version). The sidebar has two groups: **My portfolio** (Portfolio, Risk, Forecast, Optimize) and **Market & models** (Screener, Strategy, Scorecard, Track Record). Every page shows how old the price data is.

| Page | What |
|---|---|
| Portfolio | Upload CSV (holdings or tradebook). Value, P&L, XIRR, today, a one-line summary of actions, per-stock action (ADD / HOLD / TRIM / SELL) with stop and target, click a row to open it in the Screener, sector mix, vs NIFTY |
| Risk | Vol, beta, Sharpe, max drawdown, VaR/CVaR in ₹, risk share per stock, correlation, stress tests (NIFTY shocks, COVID, 2022, election day) |
| Forecast | Market regime, tomorrow's GARCH vol, Monte Carlo fan chart (1w–1y), chance of loss / target, per-stock 1M & 3M ranges |
| Optimize | Max Sharpe / min variance / risk parity / HRP, frontier, whole-share trades with estimated charges |
| Screener | All NIFTY 500 signals, filters, stock detail |
| Scorecard | Out-of-sample model accuracy, LightGBM vs deep-model comparison, costed backtests of the simple rule and the timing system. Read this before trusting a signal |
| Strategy | Intraday and long-term strategies from well-known firms and traders plus our own: train/test leaderboard, equity curves, forecast fans, trader charts (candles, VWAP, Supertrend, pivots/CPR) |
| Track Record | Predicted vs actual: calibration by score decile, range reliability, volatility scatter, what happened after BUY/HOLD/SELL, plus live predictions as they mature |

CSV columns (any common broker export works): `symbol, quantity, price` + optional `date, buy/sell`. Example: `sample/sample_holdings.csv`.

## How it works
- **Data** (`src/ipa/data.py`): dividend/split-adjusted OHLCV for 500 stocks, NIFTY, India VIX, USDINR, Brent, S&P 500. Glitch filter, ffill ≤5 days.
- **Features** (`features.py`): 56 per stock-day (40 at first, 16 added later): momentum, vol, RSI/MACD/Bollinger, 52w distance, liquidity, beta, relative strength, market/macro, cross-sectional ranks. Test proves no look-ahead.
- **Models** (`models.py`, LightGBM panel across all stocks), horizons 1W / 1M / 3M:
  - *Rank model*: where the stock lands vs peers → BUY/SELL signal.
  - *Quantile models* (10/50/90%): return ranges, stock-specific features only, widened by conformal calibration.
  - *Volatility model*: next-21-day realised vol.
  - Portfolio level: GJR-GARCH-t (1-day), Markov regime (calm/turbulent), Student-t Monte Carlo with correlation.
- **Validation**: expanding-window walk-forward 2020–2026, purged by horizon, test years untouched. Final models retrain on all data.
- **Signal**: BUY = top 20% blended 1M/3M rank, positive 3M median, not in a downtrend, liquid. SELL = bottom 20% or negative median with weak upside. TRIM when one stock > 15%.

## Deep models, timing, predicted vs actual (phase 2)
- **Extra features** (16): Garman-Klass / Parkinson / Yang-Zhang vol, gaps, variance-ratio (Hurst proxy), residual momentum, sector-relative returns, fractional differentiation (d=0.4), Kalman trend slope. All covered by the no-look-ahead test.
- **Deep models** (`src/ipa/dl/`): GRU + attention and a TFT-lite (variable-selection gate, LSTM, self-attention) on 60-day windows, rank-gauss normalised per day. Multi-task: ranking (ListNet + correlation loss), quantiles (pinball, non-crossing), volatility (Student-t NLL), triple-barrier outcome. Uncertainty-weighted losses, AdamW one-cycle, AMP, early stopping on a purged validation block, checkpoint averaging, 3-seed ensembles. Under 70k parameters each.
- **Out-of-sample result** (blend weights chosen on 2020–Sep 2025 only): 3-month rank IC ≈ 0.10 vs 0.04 for LightGBM on the tuning period, and ≈ 0.06 vs −0.02 on the last 12 months, which were never used to choose anything. 1-month is slightly better, 1-week slightly worse, quantile accuracy and volatility about equal (Diebold-Mariano p > 0.1). Scores use the GRU+TFT average; quantiles and volatility use a mixed blend.
- **Timing system** (`timing.py`): triple-barrier labels, a meta-model (P(target first) / P(stop first) / timeout) on the primary score, regime filter (NIFTY vs 200-day, India VIX percentile), equal-risk sizing (~1/20 of book per name, inverse-vol tilt, 10% cap), stop at −1σ over 21 days that trails up (chandelier 3×ATR), buy limit not above close + 0.5σ, hysteresis exit (rank below top 30%), correlation-aware picks.
  - Findings on 2022–24 data: hard profit targets destroyed the edge (Sharpe 0.06 vs 0.95 trailing only in the first tests; 0.33 vs 0.73 over 2022–26 after the exit rule was fixed), Kelly-sized small bets left half the book in cash. Both are reported on the Scorecard with all other variants and a deflated-Sharpe probability.
  - **Result: it cuts the worst drawdown (≈ −13% vs −19%) but earns less than the simple monthly top-25 rule, including on 2025+.** Treat stops and sizes as risk control, not extra return.
- **Predicted vs actual**: `evaluate.py` joins every out-of-sample prediction to the realised outcome (calibration, band reliability, PIT, Newey-West IC t-stats, DM tests). `log_predictions.py` / `score_predictions.py` build a live record; it only becomes meaningful after weeks to months.

## Strategy page
Two sections, each rule set tuned on an early block and scored on a later one it never saw.
- **Intraday**: 49 liquid stocks, hourly bars (yfinance keeps ~2 years), 0.10% cost per round trip. ORB, VWAP reversion, gap fill, gap and go, momentum, plus our LightGBM "AlphaStack Intraday". Test result: **nothing beats costs** (gross edge 0 to 0.09% per trade vs 0.10% cost).
- **Long term**: nine classics (momentum 12-1, 52-week high, low vol, reversal, RSI-2, Turtle, Trend Template, dual momentum, Faber) and three of ours, tuned 2017-2021, tested 2022+. Several hold up; reversal and RSI-2 lose.
- Forecast fans resample the strategy's own returns with half the historical edge. They are not predictions.
- Caveat: today's NIFTY 500 members (survivorship) and the 2020-26 rally flatter every row. Our own models are only cleanly tested after September 2025.
- Refresh: `python scripts/update_intraday.py` then `python scripts/run_strategies.py` (about 1 minute).

## Legal and security
- **Personal use only.** Not investment advice; the author is not SEBI-registered. Sharing signals with others or selling them can need SEBI registration (Investment Adviser or Research Analyst). First launch shows Terms of Use you must accept.
- **Local only.** The server binds to 127.0.0.1, has no login and no telemetry. Holdings never leave your machine; only public tickers go to Yahoo Finance and NSE.
- **Hardened inputs and files.** CSV upload is size-, row- and symbol-validated, exports are formula-safe, and model files are checksum-verified before loading.
- **You must:** encrypt your disk, never expose the port, strip PAN/client IDs from exports, and re-check tax and SEBI rules yearly. Details and India rule map: `docs/LEGAL_COMPLIANCE.md`, `docs/SECURITY.md`.

## Key results
| | Number |
|---|---|
| Rank IC, LightGBM 1W / 1M / 3M (2020-26 walk-forward) | 0.054 / 0.051 / 0.038 |
| 3M IC, deep blend vs LightGBM (frozen last 12 months) | 0.061 vs -0.017 |
| Volatility error vs "same as last month" | 0.266 vs 0.332 |
| 80% range coverage (target 80%) | 71-77% |
| Top-25 monthly 2022-26: return / Sharpe / worst drop | 45% / 1.85 / -19% |
| Equal-weight 500, NIFTY 50 (same period, Sharpe) | 0.94-0.98, 0.04-0.09 |
| Timing system: return / worst drop (2022-26) | 14.8% / -13.1% |
| Intraday strategies beating 0.10% cost | 0 of 6 |
| Long-term classics holding up on test | 4 of 9 (2 lose money) |
| Tests | 54 passing |

## Honest limits
- All out-of-sample numbers above use today's NIFTY 500 members. Survivorship favours momentum-type signals, which may flatter the deep models' 3-month edge more than LightGBM's. The live log is the real test.
- Direction is barely predictable. Rank IC ≈ 0.05 at 1 month; 3-month is inconsistent by year. The 3-month direction call (55% right) is worse than just assuming "up" (60%) because Indian stocks rose in the test years; AUC 0.54 means it ranks slightly better than chance. Volatility and ranges are the reliable parts (vol forecasts beat "same as last month" every test year).
- First version of the range model used market-level features and scored *worse than naive* out of sample; it was removed (`qfeats` in `models.py`).
- Backtests use today's NIFTY 500 members → survivorship bias, plus the 2020–26 small-cap rally. Compare picks with equal-weight 500, not NIFTY 50.
- Yahoo can be late, and a failed download can drop a stock until the next run. This app does not yet retry or rebuild missing days (the [US version](https://github.com/DhruvShah-Dev/portfolio-analyzer) does). Check the price date shown on each page.
- The timing result changes a little with the random seed: 13.2% to 16.9% a year over nine seeds.
- Yahoo data is unofficial. Splits/bonuses are applied to dated trades (looked up from Yahoo, cached a week in `data/cache/splits.json`; offline it falls back to raw trades); demergers (e.g. Tata Motors) are not, so a "check cost price" warning appears when cost and price differ >3x.
- Charges and tax use Budget-2024 rates; verify before acting. See DISCLAIMER.md.

## Layout
```
app/Home.py is the router (st.navigation); pages live in app/pages/.
src/ipa/  config universe data features models forecast signals backtest portfolio risk optimize costs evaluate ensemble timing safeio dl/ strategies/
app/      Home.py, pages/ (Streamlit), strategy_charts.py
scripts/  update_data train train_dl compare_models backtest backtest_timing daily build_panel predict make_plan log/score_predictions update_intraday run_strategies
tests/    unit, security + page smoke tests    docs/  LEGAL_COMPLIANCE.md, SECURITY.md
root      TERMS.md, DISCLAIMER.md
data/     raw parquet, models, strategies, log (git-ignored)
```

## Licence
Code: [MIT](LICENSE), provided as is, without warranty. Market data is not included and stays under its providers' terms.
