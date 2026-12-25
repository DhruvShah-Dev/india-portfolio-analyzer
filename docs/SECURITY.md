# Security

Scope: a **single-user, local** Streamlit app that reads your broker file (Excel or CSV), downloads public prices, trains models and shows analysis. This file lists what is protected, how, what is not, and what you must do yourself. Legal duties are in [LEGAL_COMPLIANCE.md](LEGAL_COMPLIANCE.md).

## 1. What we protect
| Asset | Sensitivity |
|---|---|
| Your holdings and trades (`data/portfolio.csv`, session state, exports) | High: reveals your wealth and positions; financial information |
| Model files (`*.joblib`, `*.pt`) | Medium: can execute code if swapped (pickle) |
| The machine itself | High |
| Market data, predictions, strategy results | Low (public inputs, no personal data) |

Not present, by design: broker passwords, API keys, TOTP seeds, PAN, bank details, order placement, user accounts, databases, cloud storage.

## 2. Threat model
Realistic threats for a personal local tool:
1. **Someone on your network reaches the app** (default Streamlit can bind to all interfaces).
2. **A malicious or malformed CSV** (a file from the web, a shared tradebook): script or formula injection, huge files, binary junk.
3. **A tampered model file** (shared folder, malware, bad backup): pickle loading runs code.
4. **Supply chain**: a poisoned PyPI package or a typo-squat.
5. **Data leaving the machine**: telemetry, logs, public repository uploads.
6. **Theft or loss of the computer**, or a shared user account.
7. **Misuse of output** (forwarding signals): a legal risk, covered in the legal guide.

Out of scope: nation-state attackers, a compromised OS or browser, physical coercion.

## 3. Controls implemented

| # | Threat | Control | Where | Test |
|---|---|---|---|---|
| 1 | Network exposure | Server binds to `127.0.0.1` only; XSRF protection on; CORS on; static file serving off; run-on-save off | `.streamlit/config.toml` | manual |
| 2 | Telemetry | `gatherUsageStats = false`; no third-party scripts, fonts or analytics | `.streamlit/config.toml`, `common.CSS` | review |
| 3 | Information leak in errors | `showErrorDetails = "none"`; upload errors are generic; internal errors do not echo file contents | `.streamlit/config.toml`, `views/0_Portfolio.py` | manual |
| 4 | Oversized or junk upload | 5 MB limit in Streamlit and in the parser; at most 50,000 rows; CSV read as text with replacement for bad bytes; non-CSV input gives a clean error | `portfolio.parse_upload` | `test_upload_limits` |
| 5 | Markup or formula in uploaded symbols | Symbols must match `^[A-Z0-9][A-Z0-9 &.\-_]{0,39}$`; anything with `<`, `=`, quotes and similar is dropped; quantity and price capped at sane maxima | `portfolio.parse_upload` | `test_upload_drops_markup_and_formula_symbols` |
| 6 | CSV injection in the export | Text cells starting with `= + - @` tab or CR get a leading `'` before export | `portfolio.csv_safe`, `views/0_Portfolio.py`, `views/3_Optimize.py`, `views/8_Simulation.py` | `test_csv_export_neutralises_formulas` |
| 7 | Tampered model files | SHA-256 sidecar written with every model; verified before each load; mismatch raises and refuses; unstamped legacy files are trusted once with a warning, then stamped | `src/ipa/safeio.py` | `test_model_file_tamper_is_refused`, `test_unstamped_file_is_stamped_once` |
| 8 | HTML injection | `unsafe_allow_html` is used only with strings built from fixed templates and model numbers; user-controlled text (symbols) is sanitised at the parser | `common.py`, `sim_theme.py`, `views/` | see 5 |
| 9 | Accidental publication | `.gitignore` excludes all of `data/`, logs, `.env`, model files, checksums | `.gitignore` | review |
| 10 | Unknowing acceptance of risk | First-run Terms screen with version and timestamp; one-line notice in every sidebar | `common._terms_gate` | AppTest uses `IPA_SKIP_TERMS=1` |
| 11 | Data retention | "Replace portfolio" deletes `data/portfolio.csv`; the Simulation page keeps your saved rules in `data/my_strategies.json`; nothing else stores holdings; the prediction log holds market predictions only | `common.set_txns` | review |
| 12 | Secrets in code | None needed. No API keys, no credentials, no `.env` | repo | `grep` review |
| 13 | Outbound network | Only: `yfinance` (Yahoo Finance) and `archives.nseindia.com` over HTTPS with timeouts. Requests carry tickers, never holdings | `data.py`, `universe.py`, `intraday_data.py` | review |
| 14 | Unsafe deserialisation (torch) | Deep-model weights are saved as plain `state_dict` tensors; if you add `torch.load`, use `weights_only=True` | `dl/train.py` | review |

## 4. What is NOT protected (be aware)
- **No login.** Anyone who can open `http://localhost:8501` on your logged-in computer sees your portfolio. The only barrier is the machine's own account.
- **No encryption at rest.** `data/portfolio.csv` is plain text. Use BitLocker (Windows) or FileVault, and a screen lock.
- **Checksums are tamper-evidence, not authentication.** An attacker who can write both the model and its `.sha256` file defeats them. They stop accidents, swaps and partial tampering, not an attacker with full write access.
- **Yahoo and NSE data is trusted.** A poisoned data response would not be detected beyond the glitch filter (jump and gap checks).
- **Dependencies are trusted** once installed (see 6).
- **Browser extensions** can read the page. Use a clean profile.
- **Streamlit session state** holds your holdings in memory while the app runs.

## 5. Safe operation checklist
1. Run `streamlit run app/Home.py` (the config already binds to localhost). Never use `--server.address 0.0.0.0`, port forwarding, ngrok, Cloudflare Tunnel or a cloud host.
2. Keep Windows Firewall on. Do not open port 8501.
3. Turn on disk encryption and a lock screen; use a normal (non-admin) Windows account.
4. Remove PAN, client ID, mobile and email columns from broker exports before uploading, or just upload the minimal columns. Delete the original export afterwards.
5. Never paste broker passwords, API keys or OTP seeds into this project.
6. Do not commit `data/`. If you put the code on GitHub, check `git status` first; `data/` is ignored but verify.
7. Back up `data/portfolio.csv` only to encrypted storage.
8. Do not open model files from other people. Never run `joblib.load` on a file you did not create.
9. Close the app and delete `data/portfolio.csv` if you share the computer.

## 6. Supply chain and updates
- Install in a virtual environment: `python -m venv .venv`.
- Prefer exact versions: after a working install, record them with `pip freeze > requirements.lock` and install from that file on a new machine.
- Check for known vulnerabilities regularly: `pip install pip-audit` then `pip-audit -r requirements.txt`.
- Static check for risky patterns: `pip install bandit` then `bandit -r src app scripts -q`.
- Update Streamlit and `requests` first (they parse untrusted input); rerun the tests after any upgrade.
- Only install packages from PyPI by exact name; watch for look-alike names.
- Review `yfinance` release notes: it scrapes an unofficial endpoint and changes often.

## 7. Incident response (personal scale)
| Event | Do this |
|---|---|
| Computer lost or stolen | Change broker, email and bank passwords from another device; revoke broker API keys and sessions; report to police if sensitive data was unencrypted. |
| You uploaded the wrong file or shared an export | Delete it; if it had PAN or client ID, tell your broker and watch for misuse; consider a PAN-misuse complaint if abused. |
| Model checksum error | Do not load it. Check the folder for unexpected changes; delete the model, its `.sha256`, and retrain from clean data; scan the machine. |
| Suspected malware or leaked data | Disconnect, run a full scan, change passwords, rotate API keys, and report cyber crime at cybercrime.gov.in or helpline 1930. |
| Hosting this for others (not supported) | CERT-In requires reporting listed incidents within 6 hours; the DPDP Act requires notifying the Data Protection Board and affected people; get legal advice. |

## 8. If you ever host it for others (not supported)
At minimum: real authentication (SSO or password with MFA), per-user data separation, TLS, a reverse proxy with rate limits and security headers, encrypted storage, secrets management, audit logging with 180-day retention, dependency scanning in CI, backups, a privacy notice and consent flow, a grievance officer, a breach plan, and the SEBI position described in LEGAL_COMPLIANCE.md. Streamlit alone is not enough.

## 9. Verification
Run `python -m pytest tests -q`. Security tests are in `tests/test_security.py`. After changing `.streamlit/config.toml`, restart the server and confirm it is only reachable via `localhost` (for example `netstat -ano | findstr :8501` should show `127.0.0.1:8501`, not `0.0.0.0:8501`).
