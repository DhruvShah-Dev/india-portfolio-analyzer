# Disclaimer

**Not investment advice. Not SEBI-registered.** This software is for personal analysis and education. The author is not a SEBI-registered Investment Adviser (IA) or Research Analyst (RA) and is not licensed to give investment advice, publish research or manage money.

*Investments in securities markets are subject to market risks. Read all related documents carefully before investing. Past performance is not indicative of future results.*

- BUY / HOLD / SELL, stops, targets, forecast ranges and strategy results are statistical model outputs on past data. They can be wrong and markets can move against any forecast. No returns are assured or guaranteed.
- Do not use it to publish, forward or sell stock recommendations to others. That needs SEBI registration.
- You decide and place your own orders. The software never trades for you.
- Cash equities only. No futures and options signals. SEBI's own studies repeatedly find that most retail derivative and intraday traders lose money.
- Full terms: [TERMS.md](TERMS.md). Legal map: [docs/LEGAL_COMPLIANCE.md](docs/LEGAL_COMPLIANCE.md). Security: [docs/SECURITY.md](docs/SECURITY.md).

Known limits:
- The universe is today's NIFTY 500 constituents, so back-tests suffer survivorship bias (delisted or removed stocks are missing).
- Free, unofficial Yahoo Finance data: gaps, wrong adjustments, delayed quotes. Demergers are not adjusted.
- Price direction is only weakly predictable; ranges and volatility are more reliable.
- The 2020-26 test period was a strong Indian bull market, which flatters long-only strategies.
- Intraday back-tests use hourly bars and an assumed 0.10% round-trip cost; real fills, circuit limits and slippage will differ.
- Tax and charge figures are approximations under 2024-26 rules and are not tax advice.
- Where a model was tuned on a period, only the later untouched period is a clean test; the app labels this.
