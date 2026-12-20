# SAFETRADE verification monitor — 2026-12-20 09:34 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** This was a discrete check. No demo or live order, broker action, deployment, merge, production configuration change, AWS operation, or access to the protected Streamlit Community Cloud `paper_state.json` occurred. V24 remains rejected. Approved risk settings remain unchanged: 0.5% risk per trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown.

## V64 branch and reproducible audit

- Branch: `v64-reproducible-market-audit`
- Current branch HEAD at check: `5b8993054967c374d7da87f064331a541849ec2a` (2026-12-20 08:35:31 UTC).
- Branch protection: GitHub branch metadata reports `protected=false`; no settings changed.
- No V64 push workflow run is associated with the current HEAD. The only retrieved workflow run `47863153265` is from older head `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`, completed successfully on 2026-12-07. Its artifact `16079447798` remains available.
- Run: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265
- Artifact: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798
- Artifact ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- The ZIP was downloaded and its eight members inspected. The four OHLC CSV member hashes are recorded in `reports/V64-artifact-evidence-review-2026-12-20.md`.

### Independent calendar reconciliation of the delivered artifact

Using `exchange_calendars 4.13.1` and the requested XLON/XNAS session calendars over each CSV's actual date range:

| Instrument | Calendar | Expected sessions | Observed sessions | Missing |
|---|---|---:|---:|---|
| VUSA.L | XLON | 2,525 | 2,523 | 2025-10-24; 2026-03-06 |
| VUAG.L | XLON | 1,913 | 1,911 | 2025-10-24; 2026-03-06 |
| MSFT | XNAS (library resolves to XNYS alias) | 2,512 | 2,512 | None |
| AAPL | XNAS (library resolves to XNYS alias) | 2,512 | 2,512 | None |

The two XLON dates are weekdays and appear in the expected-session output; they are missing from both ETF files. They remain unresolved missing observations, not holidays. The XNAS/XNYS library alias is documented in the branch's calendar tests; this still needs authoritative Nasdaq-calendar provenance before claiming independent venue validation.

### Raw ETF exception counts

The predicate used was `High >= max(Open, Close, Low)` and `Low <= min(Open, Close, High)`. Original values were retained.

- **VUSA.L:** 36 material OHLC range violations / 2,523 rows; zero zero-volume rows; zero rows with volume <=100. The anomaly cause cannot be conclusively assigned from this adjusted-only artifact.
- **VUAG.L:** 161 material OHLC range violations / 1,911 rows; 45 zero-volume rows; 56 rows with volume <=100 (46 rows have volume <=1). These are not silently repaired or excluded.
- **MSFT/AAPL:** no OHLC range violations in the delivered CSVs.
- All four audit JSON source-row counts exceed the matching delivered CSV row counts by one. The missing/unaccounted row is not identified in the artifact's exclusion details.

The old artifact contains adjusted data from Yahoo Finance via yfinance only. It does not establish whether the ETF anomalies are vendor field construction, corporate-action treatment, or underlying invalid observations. The current branch script has richer raw/adjusted request, hash, download-time and calendar-manifest logic, but no new current-HEAD run/artifact was produced in this check. The artifact's old evidence is therefore not upgraded by the current script's presence.

## Independent data and FX acquisition

A public HF Market Data page advertises no-signup daily bars since 2010 for stocks, ETFs and FX, with AAPL daily sample output. The API endpoint could not be retrieved through the available execution path during this check, so no raw file, retrieval timestamp, row count or hash is claimed: https://www.hfmarketdata.io/.

For London ETF history, the Financial Times historical page advertises a one-year-at-a-time view, not the required full-history downloadable raw file: https://markets.ft.markitdigital.com/data/etfs/tearsheet/historical?s=VUSA%3ALSE%3AGBP. EODData says registration is required for downloads and historical data may be purchased; no registration or purchase was attempted: https://www.eoddata.com/download.aspx?e=LSE. The public LSE instrument page provides current quote/instrument metadata but not a full-history file in the retrieved page: https://www.londonstockexchange.com/en/quote/etps/VUSA/vanguard-funds-plc.

No independent complete four-instrument OHLC set was retrieved. No exact timestamped USD/GBP observation aligned to each eligible US close was retrieved. GBP/GBp/GBX/GBXP scale has not been proven from a second source. Therefore no historical backtest, multi-cost run, matched-cost buy-and-hold comparison or current signal screen can pass the user's prerequisites.

## Indicator and ledger status

The current branch includes a separately implemented recursive indicator reference, Wilder ATR alongside production's rolling-SMA ATR, and fixtures covering all-gain/all-loss/flat cases, zero denominators, missing observations, true-range gaps and exact-time FX rejection. Production RSI's zero-average-loss result remains NaN; production ATR remains simple rolling SMA, not Wilder ATR. These are software-reference checks only; they do not cure rejected market data.

The dated custom ledger compares counts, fee-inclusive net P&L, equity curves and drawdown against `bot._simulate_backtest` and `bot.run_backtest`. However, the production API does not expose per-trade execution dates or itemised fee components; the existing check that ledger dates fall on production curve sessions is not an exact event-by-event execution-date reconciliation. That remains an open gate.

## PR #7 and CI evidence

PR #7 remains open, draft, unmerged and undeployed, head `6c9046111b04f31a73f001e560f01effb2c40e00`: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7.

The latest retrieved completed runs for that PR head are still historical 2026-12-07/08 runs:

- Revisioned JSON store matrix run `47923539109`: Ubuntu, Windows and macOS jobs all completed successfully. Each platform log reports 26 revisioned-store tests, 23 signed-manifest/S3 tests and 9 dashboard/PaperBroker tests; compile step succeeded. Windows reports two skipped tests in the 26-test suite.
- PR persistence/backup run `47923539068`: completed successfully; state persistence, S3 adapter, signature/restore, dashboard/PaperBroker and compile steps completed.
- S3 integration run `47923539230`: completed successfully; `pip-audit` reported “No known vulnerabilities found”; pytest reported 62 passed and 4 subtests passed.
- No fresh CI run for the current PR head was found in this check. These historical logs are not described as fresh current-day CI.

The matrix exercises isolated revisioned state, concurrent/stale revisions, crash/recovery, duplicate-candle idempotency, signing/restore boundaries, PaperBroker cash/fees/sizing/risk-lock reconciliation, stop-gap/intraday/next-open precedence, invalid OHLC and same-session entry-stop behaviour. No real AWS or paper-account resources were used.

## Repository protection and security scanning

- GitHub branch metadata reports `main.protected=false` and `v64-reproducible-market-audit.protected=false`. No protection settings were changed.
- The latest inspected `pip-audit` CI run found no known vulnerabilities in the tested requirements file. Current Dependabot/code-scanning alert inventory was not accessible through this read-only connection; no claim is made that repository-wide alerts are clear.
- AWS remains design/research only. No AWS account credentials, KMS signer, IAM, bucket policy, versioning, Object Lock, TLS-only policy, lifecycle retention, or genuine restore evidence is available.

## Gate decision

**VUSA.L — DATA REJECTED.** 36 invalid OHLC rows and two missing XLON sessions; independent full-history feed, currency provenance and latest completed candle not evidenced.

**VUAG.L — DATA REJECTED.** 161 invalid OHLC rows, 45 zero-volume rows, 56 rows with volume <=100 and two missing XLON sessions; independent full-history feed and currency provenance not evidenced.

**MSFT — DATA REJECTED.** Yahoo-only full history in the reviewed artifact; no independently retrieved dataset or exact-close synchronized USD/GBP observations.

**AAPL — DATA REJECTED.** Yahoo-only full history in the reviewed artifact; no independently retrieved dataset or exact-close synchronized USD/GBP observations.

**NO TRADE.** Data provenance, ETF row exceptions, FX timestamp alignment, exact production execution-date/fee reconciliation and approved read-only paper-account export remain unresolved. No order was submitted and the protected production `paper_state.json` was not accessed or modified.
