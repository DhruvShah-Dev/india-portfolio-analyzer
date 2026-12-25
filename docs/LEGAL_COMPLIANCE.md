# Legal compliance map: India

**Read this first.** This is a research summary by the project author, not legal advice. Indian securities, tax and data law changes often; items marked **(verify)** were fast-moving or phased in when this was written (December 2026). Before sharing the software, charging for it, or putting it online, get advice from a lawyer who handles SEBI matters. Registration rules and fees below are described in outline only.

The compliance position depends on **who uses the software and how**. Almost everything in this file turns on three questions:

1. Is it only you, on your own money, on your own computer? (the current design)
2. Do you give its output to anyone else, free or paid?
3. Does it place orders, or run as a service others can reach?

| Use | Position in short |
|---|---|
| A. You, your own money, your own PC | Outside SEBI's advisory regime. Tax law, data-source terms and common sense apply. |
| A2. The code is public and others run it on their own PC (since December 2026) | Each person runs their own copy on data they download. The author does not send them signals. But the code itself produces buy, sell and target output, and disclaimers alone do not settle how SEBI would view that. Get a lawyer's view. |
| B. You show or send signals to family, friends, a group or followers | Likely "investment advice" or "research" without registration. Do not do this. |
| C. You sell or subscribe-gate the tool or its output | Needs SEBI registration as an IA or RA (or must stay a pure software tool with no recommendations), plus GST, consumer law and privacy compliance. |
| D. Software places orders through a broker API | SEBI retail algo-trading framework and the broker's rules apply **(verify)**. Not built; do not add without reading section 3. |
| E. Hosted for other users | Adds DPDP Act duties (data fiduciary), IT Act security duties, CERT-In rules, and probably B or C. Needs authentication and encryption that this project does not have. |

The project is built and documented for each person's own use (**A**, and **A2** for people who download it). The terms (TERMS.md) forbid B to E without further work.

---

## 1. Securities regulation (SEBI)

### 1.1 SEBI Act, 1992 and SEBI (Investment Advisers) Regulations, 2013
- Section 12 of the SEBI Act: no one may act as an intermediary (including investment adviser) without registration.
- The IA Regulations define *investment advice* as advice relating to investing in, buying, selling or dealing in securities or investment products, and *investment adviser* as someone who gives it **for consideration** (including indirect consideration). The SEBI view in several orders is that free advice that feeds another business (for example a paid group, course or referral) can count.
- Registered advisers must meet qualification and certification norms (NISM series), net-worth norms, fee caps, risk profiling, suitability, disclosure, record-keeping and audit rules. Individual and non-individual advisers have different net-worth and fee-limit thresholds **(verify the current numbers)**.
- Impact here: you analysing your own money is not advice. The moment output is handed to others in a way that looks like a recommendation, registration risk starts. TERMS.md section 5 forbids it. No disclaimer can guarantee protection from a claim or a regulator.

### 1.2 SEBI (Research Analysts) Regulations, 2014
- Anyone who prepares or publishes research reports, buy/sell views or target prices on listed securities for others needs RA registration (NISM-Series-XV), with disclosure of conflicts and holdings, and standards for publishing.
- Impact: a screener output posted online ("top 25 picks") is research. Do not publish it.

### 1.3 SEBI (Prohibition of Fraudulent and Unfair Trade Practices) Regulations, 2003
- Bans misleading statements, guaranteed-return claims, and manipulation. Penalties under SEBI Act sections 15HA and 24 and possible criminal exposure.
- Impact: never describe a back-test as a promise. Any marketing line like "assured 45% a year" would breach this. The app labels back-tests as simulations with survivorship bias.

### 1.4 Insider trading: SEBI (Prohibition of Insider Trading) Regulations, 2015
- Trading while holding unpublished price-sensitive information is prohibited.
- Impact: the software uses only public market data. Do not add private feeds, leaked data or "channel checks".

### 1.5 Finfluencer rules **(verify)**
- SEBI has restricted regulated entities (brokers, advisers, mutual funds and others) from any association with unregistered persons who give securities-related advice or claim performance, and has used enforcement against unregistered "tips" channels, including on Telegram and YouTube.
- Impact: do not post signals, screenshots of the Screener, or performance claims on social media or messaging channels. The stock-level images in the README use invented companies, prices and signals for this reason.

### 1.6 Algorithmic trading for retail **(verify)**
- SEBI's 2025 framework for safer participation of retail investors in algorithmic trading puts responsibility on brokers, requires algorithms offered to retail to be tagged, registered with the exchange above a threshold of orders per second, and routed through broker-approved APIs; algo providers must be empanelled. Implementation dates were extended more than once.
- Impact: this project is analysis only. It has **no order placement and no broker connection**. If you add either, you must follow the broker's API terms and the framework, including exchange-approved algo IDs, static IP rules and no sharing of API keys.

### 1.7 AI and model governance **(verify)**
- SEBI has required regulated intermediaries to report AI/ML systems since 2019 and has consulted on guidelines for responsible use of AI/ML in the securities market (model governance, testing, disclosure of limitations, no misleading claims about AI).
- Impact: not binding on a personal tool, but the project already follows the spirit: out-of-sample tests, a frozen hold-out, honest limitation text, no performance promises, an audit log of predictions.

### 1.8 Market structure rules that shape the numbers
- **Cash equity only.** SEBI studies on equity derivatives found that most retail F&O traders lose money. The app has no F&O signals.
- **Settlement is T+1.** Delivery sales need shares in the demat account.
- **Intraday shorting** is allowed only intraday in cash (MIS) and naked short selling by retail on a delivery basis is not. The intraday back-test includes short trades for research; they are not a recommendation.
- **Circuit limits, ASM/GSM surveillance, T2T segment, trade-for-trade stocks** can block or restrict trades; the screener's liquidity filter reduces but does not remove this.
- **Peak margin** and **upfront margin** rules apply for intraday leverage; back-tests assume no leverage.

### 1.9 Required wording used in the product
"Investments in securities markets are subject to market risks. Read all related documents carefully before investing." Shown in DISCLAIMER.md and TERMS.md and summarised on first launch. SEBI-mandated disclosures (registration number, complaint redressal, SCORES) do **not** apply because the author is not registered; the product says so explicitly.

---

## 2. Tax

### 2.1 Income tax **(verify, law changed)**
- The **Income-tax Act, 2025** replaced the 1961 Act with effect from 1 April 2026. Rates quoted in the app (STCG 20%, LTCG 12.5% above Rs 1.25 lakh on listed equity with STT paid, from Budget 2024) were carried forward in the headline rates at the time of writing, but section numbers, forms and thresholds changed. Re-check before relying on any figure.
- **Intraday equity trading** (squared off the same day) is **speculative business income** under the old s.43(5) concept; losses can be set off only against speculative income and carried forward 4 years. **F&O** is non-speculative business income. Delivery-based trades are capital gains. The app models delivery costs for long-term strategies and a flat 0.10% for intraday research.
- Frequent trading can lead the tax department to treat you as a trader (business income, ITR-3, books and possibly a tax audit above the turnover limits). The app does not decide this for you.
- **Advance tax, ITR forms and Schedule 112A** reporting for capital gains remain your responsibility. The app's P&L is not a tax computation.

### 2.2 STT, stamp duty, exchange and SEBI fees, GST, DP charges
- Rates in `src/ipa/config.py` are approximations and change by notification and Budget. They are only used for estimates.
- If the author ever charged for advice or software: **GST at 18%** on services, with registration above the service-turnover threshold, plus invoicing.

### 2.3 Not tax advice
TERMS.md section 9 states this. Use a Chartered Accountant.

---

## 3. Data protection and IT law

### 3.1 Digital Personal Data Protection Act, 2023 and DPDP Rules **(verify commencement dates)**
- The Act and the 2025 Rules apply in phases. Duties for data fiduciaries (notice, consent, purpose limitation, security safeguards, breach notice, erasure, grievance officer) start in later phases.
- **Personal-use exemption:** the Act does not apply to personal data processed by an individual for a personal or domestic purpose. Your own holdings on your own computer fall inside this.
- **Triggers that remove the exemption:** processing other people's holdings (family members, clients, friends) for any non-domestic purpose, or hosting the app for others. Then you are a *data fiduciary* with the duties above and penalties of up to Rs 250 crore for security failures.
- Impact: current design keeps the data local (see docs/SECURITY.md). Do not collect other people's portfolios.

### 3.2 Information Technology Act, 2000 and rules
- Sections 43, 66 and 66C/66D: unauthorised access, data theft, identity theft and cheating by personation are offences and give compensation rights. Relevant if your file is stolen, or if you obtain someone else's broker credentials.
- **IT (Reasonable Security Practices and Sensitive Personal Data) Rules, 2011:** financial information (bank, card, payment details) is "sensitive personal data"; a body corporate handling it must have reasonable security (ISO 27001 style) and a privacy policy. This was replaced in part by the DPDP regime as it commences **(verify)**.
- **CERT-In Directions (April 2022):** service providers, intermediaries and body corporates must report listed cyber incidents to CERT-In within 6 hours and keep logs for 180 days. Not applicable to a private individual running a local tool; applies if you operate a service.
- Do not put broker passwords, TOTP seeds or API secrets in this app. It never asks for them.

### 3.3 Broker file contents
Tradebooks and holdings statements can contain PAN, client ID, DP ID, mobile and email. The app reads only symbol, quantity, price, date and side and does not store the rest, but the original file remains on your disk. Delete or secure it.

---

## 4. Intellectual property and data licences

### 4.1 Market data
- **Yahoo Finance via `yfinance`:** Yahoo's terms limit use to personal, non-commercial purposes and forbid redistribution. `yfinance` is an unofficial scraper, not affiliated with Yahoo. Data can be wrong or withdrawn. Do not publish the downloaded data or a product built on it.
- **NSE Indices constituent file:** published on nseindia.com. Use for personal analysis only. NSE and NSE Indices Limited restrict commercial use, redistribution and derivative products built on their index data; a commercial product would need a data licence.
- **"NIFTY", "NIFTY 50", "NIFTY 500"** are registered marks of NSE Indices Limited. The app uses the names only descriptively (no logo, no endorsement claim). Do not name a commercial product with these marks.
- **India VIX, USDINR, Brent, S&P 500, Bank NIFTY** series come through Yahoo under the same terms. S&P and other index names belong to their owners.

### 4.2 Software
- Source code written for this project: the author's copyright under the Copyright Act, 1957. Released under the MIT licence (see [LICENSE](../LICENSE)). The licence covers the code only, not market data, index names or trademarks.
- Third-party libraries (all open source, installed from PyPI). Typical licences: pandas, numpy, scipy, scikit-learn, statsmodels, pyarrow, PyTorch (BSD-style); LightGBM, Plotly, optuna (MIT); Streamlit, yfinance, requests (Apache-2.0); arch (NCSA/UIUC). None is copyleft; each requires its notice be kept. **(verify each against the version you install; `pip-licenses` prints them.)**
- Strategy names (Turtle, Minervini Trend Template, Connors RSI-2, Faber, Antonacci dual momentum, Crabel ORB and so on) describe published ideas. The implementations here are original and are not endorsed by, or copied from, those people or firms. Do not imply association.

### 4.3 Models and outputs
The trained models are derived from the data above. Treat them as personal analysis artifacts. Do not sell or publish them.

---

## 5. Consumer, contract and criminal law
- **Consumer Protection Act, 2019:** if the software or signals were sold, buyers could claim for deficiency of service and misleading advertisement (the CCPA has also acted on misleading financial-advice ads). Disclaimers do not remove statutory consumer rights.
- **Indian Contract Act, 1872 and IT Act s10A:** click-through acceptance is valid. The first-run Terms screen records version and time in `data/.terms_accepted`.
- **Bharatiya Nyaya Sanhita, 2023:** cheating, criminal breach of trust and forgery provisions apply to anyone who induces others to trade or invest on false claims.
- **Companies Act / LLP / Partnership rules:** if you run this commercially, choose an entity and register it. Not covered here.
- **Advertising:** the ASCI guidelines for financial products and influencer disclosures apply to any promotion.

---

## 6. If you ever want to share or sell it (a rough roadmap)
1. Decide what you sell: (a) a **pure analytics tool** that shows data and lets the user define rules, with no buy/sell/target output, or (b) **advice or research**.
2. For (b), register as an IA or RA with SEBI (through BASL) and meet qualification, net-worth, capital, audit, disclosure and record-keeping rules, then display your registration number and the mandated disclaimers on every output.
3. Obtain data licences from NSE Indices and a commercial market-data vendor; stop using Yahoo.
4. Add authentication, TLS, encryption at rest, a privacy notice, consent, a grievance officer, retention and erasure, a breach process and a CERT-In-ready logging plan.
5. Register for GST and set up consumer terms, refunds and complaints handling.
6. Get independent legal review of terms and marketing copy.

---

## 7. What the project already does for compliance
| Obligation | What the project does | Where |
|---|---|---|
| Do not give advice without registration | States "not advice, not SEBI-registered" on first launch (with three separate confirmations), in the sidebar of every page, above the Optimize result, in the README and in two documents; the terms forbid sharing signals | `TERMS.md`, `DISCLAIMER.md`, `app/common.py` |
| No misleading claims | Labels back-tests as simulations; flags survivorship; shows costs and failure (intraday: none beat costs); forecast uses half the historical edge | Strategy, Scorecard, README, LEARNINGS |
| Standard risk wording | Present | `DISCLAIMER.md`, `TERMS.md` |
| Informed acceptance | First-run acceptance with version and timestamp | `common._terms_gate` |
| No order placement or credentials | None built | whole repo |
| Public data only | Yahoo Finance, NSE public file | `data.py`, `universe.py` |
| No tracking | Streamlit usage stats off | `.streamlit/config.toml` |
| Data minimisation | Only symbol, quantity, price, date, side are parsed | `portfolio.py` |
| Local only | Server binds to 127.0.0.1 | `.streamlit/config.toml` |
| Auditability | Every prediction is logged with model version and later scored against actuals | `evaluate.py`, `scripts/log_predictions.py` |
| Honest tax wording | "Approximate, verify, not tax advice" | `TERMS.md` section 9 |

## 8. Things you must do yourself
- Keep the software for personal use. Never post or forward signals.
- Re-check tax rates and SEBI circulars each year (Budget, new SEBI circulars). Update `config.py`.
- File your own taxes (speculative income for intraday, capital gains for delivery).
- Secure the computer (disk encryption, screen lock, updates) and delete exported files you no longer need.
- Read your broker's API terms before connecting anything to it.

## 9. Sources to check (authoritative, free)
- SEBI: sebi.gov.in, Legal section: Acts, Regulations (IA 2013, RA 2014, PFUTP 2003, PIT 2015), Circulars and Master Circulars (retail algo trading, finfluencer association, AI/ML).
- NSE: nseindia.com terms of use and NSE Indices data licensing; niftyindices.com.
- Income-tax department: incometax.gov.in (Income-tax Act 2025, rules, forms); Union Budget documents.
- MeitY: DPDP Act 2023 and Rules; CERT-In Directions 2022 (cert-in.org.in).
- Yahoo Finance terms (legal.yahoo.com) and the `yfinance` project page.
