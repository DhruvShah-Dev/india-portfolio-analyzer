# Terms of Use

Version 2026-12. Read together with [DISCLAIMER.md](DISCLAIMER.md). By using this software you accept both. If you do not accept, do not use it.

This is a plain-language document written by the project author, not a lawyer. It does not replace legal advice. See [docs/LEGAL_COMPLIANCE.md](docs/LEGAL_COMPLIANCE.md) for the Indian rules behind it.

## 1. What this software is
A local analytics tool for Indian listed equities. It reads your holdings, computes profit and loss, risk, forecasts and statistical signals (BUY / HOLD / SELL, stop and target levels, strategy back-tests). It does not place orders, connect to your broker, hold your money or give personalised advice.

## 2. Not investment advice
- The author is **not** registered with SEBI as an Investment Adviser or a Research Analyst, a stock broker, a portfolio manager or any other intermediary.
- Nothing shown is a recommendation, solicitation or offer to buy or sell any security. Signals are the output of statistical models on past prices.
- You alone decide whether to trade, and you place any order yourself. If you want advice, hire a SEBI-registered adviser (check the SEBI "Intermediaries" list).
- *Investments in securities markets are subject to market risks. Read all related documents carefully before investing. Past performance is not indicative of future results.*

## 3. Risk you accept
- You can lose some or all of your money.
- Back-tests are simulations. They use today's NIFTY 500 members (survivorship bias), free unofficial data, assumed costs and a rising 2020-26 market. Real results will usually be worse.
- Forecast ranges can be wrong, and extreme moves are more likely than any model says.
- Intraday and short-selling strategies shown in the Strategy page are research output. In our own tests none of the intraday strategies beat trading costs. Intraday income is taxed as speculative business income and carries higher risk. Do not treat the page as a trading system.
- Models are retrained from time to time and can change. A signal today may differ tomorrow.

## 4. Your permitted use
- Personal, non-commercial use on your own computer, for your own money.
- Education and research.

## 5. What you must not do
- Publish, sell, post or forward the signals, forecasts or "picks" to other people (including in WhatsApp or Telegram groups, social media or paid communities). In India that can amount to unregistered investment advice or research under SEBI rules.
- Present results as guaranteed, "assured" or risk-free, or advertise a track record taken from back-tests.
- Use it to manipulate prices, front-run, or trade on unpublished price-sensitive information (SEBI PIT and PFUTP rules).
- Run it as a public or multi-user service, or put it on the internet, without first adding authentication, encryption and the registrations and privacy compliance described in the legal guide.
- Connect it to a broker's order API for automated trading without reading SEBI's retail algorithmic trading framework and your broker's terms.
- Remove or hide the disclaimers.
- Use it to break any law.

## 6. Your data
- Portfolio files, models and logs stay in the project's `data/` folder on your machine. The app does not upload them anywhere and has no analytics (`gatherUsageStats` is off).
- The app fetches public market data from Yahoo Finance and the NSE archive. Those requests contain stock tickers, never your holdings or quantities.
- You are responsible for protecting the computer, for removing sensitive columns (PAN, client ID, bank details) from broker files before upload, and for deleting `data/portfolio.csv` when you are done (the sidebar "Replace portfolio" button does this).
- Details: [docs/SECURITY.md](docs/SECURITY.md).

## 7. Third-party data and names
- Prices come from Yahoo Finance through the open-source `yfinance` library. Yahoo's terms allow personal use only and the data is unofficial, delayed and sometimes wrong. The project is not affiliated with or endorsed by Yahoo.
- The NIFTY 500 constituent list comes from NSE Indices Limited's public file. NIFTY, NIFTY 50 and NIFTY 500 are trademarks of NSE Indices Limited. Use here is descriptive only; no affiliation. Do not redistribute NSE or Yahoo data.
- Other product names (Zerodha, Groww, Upstox and so on) appear only to describe file formats and belong to their owners.
- Open-source libraries are used under their own licences (see docs/LEGAL_COMPLIANCE.md, section 9).

## 8. No warranty, limit of liability
To the maximum extent the law of India allows, the software is provided "as is" and "as available". The author gives no warranty of accuracy, completeness, fitness for a purpose or uninterrupted operation, and is not liable for any loss (trading loss, lost profit, tax penalty, data loss) arising from its use or from decisions made using it. Nothing here excludes liability that cannot be excluded by law.

## 9. Tax and charges
Charges and tax rates (STT, stamp duty, exchange fees, GST, STCG 20%, LTCG 12.5% above Rs 1.25 lakh) follow rules as understood in December 2026 and are approximations. They change in each Budget and the Income-tax Act, 2025 now governs. This is not tax advice; check with a Chartered Accountant.

## 10. Changes, governing law
Terms may change; the version number is shown on first launch and you are asked to accept again when it changes. These terms are governed by the laws of India. Disputes fall under the courts at the author's place of residence, subject to any mandatory consumer or other rights you have.

## 11. Contact
Raise issues in the project repository or contact the author directly.
