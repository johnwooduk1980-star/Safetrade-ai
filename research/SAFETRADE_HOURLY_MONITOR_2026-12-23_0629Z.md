# SAFETRADE hourly verification monitor — 2026-12-23 06:29 UTC

## Disposition

**DATA REJECTED / NO-GO / NO TRADE.** Research and paper-only. No signal was enabled and no order was submitted. No production state, Streamlit account, broker, AWS account or credential was accessed. No code or strategy parameter was changed in this check.

## V64 reproducible audit

- Current research branch head at check: `bb4ebf3e4445a732a97b265348e4b828d0110130`.
- Latest code-bearing audit run: [workflow 50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), commit `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`; Ubuntu job `155008480301` completed successfully. The branch commits after that code-bearing commit are report-only; no fresh code CI is attributed to them.
- Artifact `17209360473`, ZIP SHA-256 `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`. The original artifact `16079447798` from workflow `47863153265` remains preserved; ZIP SHA-256 `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- The 18 December artifact contains 25 tests in `tests/test_v64_reproducible_audit.py`; actual job log reports **25 tests passed**. This validates the covered fixtures, not the full trading/data gate.

### Source manifest and exceptions

All four files are from Yahoo Finance via yfinance. Adjusted and unadjusted pulls are two transformations from one provider, not independent feeds. Adjusted CSV provenance:

| Instrument | Quote currency metadata | Rows | Adjusted download completed UTC | SHA-256 |
|---|---|---:|---|---|
| VUSA.L | GBP | 2,524 | 2026-12-18 08:33:11.031657 | `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39` |
| VUAG.L | GBP | 1,920 | 2026-12-18 08:33:13.663940 | `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec` |
| MSFT | USD | 2,513 | 2026-12-18 08:33:15.751212 | `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2` |
| AAPL | USD | 2,513 | 2026-12-18 08:33:18.469710 | `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869a7e6eeb0f2ec5ae617ae3` |

- VUSA.L: **36** material OHLC range inversions; each also occurs in the unadjusted Yahoo response. No zero/one-volume rows. One of the 36 has a same-session dividend field, but its unadjusted OHLC is also invalid; the corporate action is not established as cause.
- VUAG.L: **161** material OHLC range inversions, also present in unadjusted Yahoo; **45 zero-volume** and **1 one-unit-volume** observation. The low/zero-volume rows are flagged and retained in source observations; cause is unresolved without independent exchange/tape data.
- No duplicate dates or non-finite OHLC values were recorded for the two ETFs. Row-level exception files are in artifact `VUSA_L-excluded-rows.csv` and `VUAG_L-excluded-rows.csv`. Exclusions are explicit: 36 VUSA invalid rows plus one incomplete session; 161 VUAG invalid rows plus one incomplete session. Do not repair or drop silently.
- Candidate XLON missing sessions still unresolved: **2025-10-24** and **2026-03-06** for both ETFs. **2026-12-17** was absent in the 18 December snapshot but is now visible on public historical pages; classify it as a source-snapshot discrepancy requiring a fresh source download, not a confirmed exchange omission. The 18 December partial candle was excluded as incomplete.
- MSFT/AAPL rows reconciled to the report's resolved **XNYS** calendar (2,513/2,513, no missing rows). The requested XNAS venue/calendar identity has not been independently established; this calendar-label discrepancy remains a validation item.

### Indicators and execution ledger

- The reference code is separate from pandas `ewm`; the 25-test suite covers all-gains RSI NaN, all-loss RSI zero, flat-series RSI/ADX NaN and zero ATR, overnight-gap true range, SMA ATR versus Wilder ATR divergence, and exact-timestamp FX rejection.
- Production ATR is a rolling SMA of true range, not Wilder ATR. Production RSI retains NaN when average loss is zero (including all-gains and flat cases); no substitute value is assumed. Remaining requested directional-movement tie and missing-OHLC gap fixtures are not all evidenced.
- The `production-ledger-reconciliation.csv` has 20 rows (four instruments × five segments). Custom ledger versus `bot._simulate_backtest`: all 20 match trade count, ordered net P&L, equity curve, ending equity and max drawdown. `bot.run_backtest`: 12 available full/dynamic rows match; the eight frozen train/OOS rows are not exposed by that API.
- Production API still does not expose per-trade execution timestamps or a separate fee breakdown. Ledger fee arithmetic is internally consistent, but direct production execution-date and fee-by-fee reconciliation remains **unproven**.
- Three chronological OOS periods, the 0.10% / 0.25% / 0.50% per-side cost matrix, documented spread/slippage and exactly matched buy-and-hold results have not been completed. No profitability conclusion is permitted.

### Independent source and FX

A current public documentation search confirms GetMarketHistory offers no-key US daily bars for any US ticker over only the latest two years; its US daily bars represent regular-session consolidated-tape data and are stored raw with corporate actions separate. The documented endpoint was not retrievable through this run's browser/download route, so **no raw CSV, retrieval timestamp, row count or file hash was obtained**. It cannot cover the full frozen V64 history, London ETFs, or exact-close FX. See [no-key download limits](https://getmarkethistory.com/docs/guides/download-historical-price-data) and [US stock feed and adjustment documentation](https://getmarkethistory.com/docs/guides/historical-stock-market-data).

- No compliant independent full-history source for VUSA.L/VUAG.L was obtained without registration, keys or payment.
- MSFT/AAPL USD-to-GBP conversion remains blocked: daily FX candles do not prove one timestamp-aligned quote at each eligible US close. The production selector requires exactly one matching timezone-aware timestamp.
- GBP metadata is reported for the ETFs and USD for the US shares, but the full independent GBP/GBp/GBX scale validation is not complete.

## PR #7 / revisioned state store

PR #7 remains open and draft: [PR #7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7), head `6c9046111b04f31a73f001e560f01effb2c40e00`.

- Pull-request run `47923539068`: completed success; state-store, backup, signature and dashboard integration steps completed. Job log includes 26 unittest cases, 23 manifest/S3 pytest cases, and 9 dashboard integration tests (4 subtests).
- Pull-request S3 run `47923539230`: completed success; pip-audit, compile and pytest steps completed.
- Revisioned-store PR run `47923539109`: Ubuntu and Windows jobs completed successfully; macOS was cancelled and a rerun was requested. New macOS job `158360910696` is **queued**, not passed.
- Push S3 run `47923529127` failed at `pip-audit`: Pillow 13.0.0, CVE-2026-137940; no fixed version was listed in that report. The later pull-request S3 run passed pip-audit, so the discrepancy needs reconciliation; do not suppress or declare the vulnerability resolved.
- Push revisioned-store run `47923529121`: Ubuntu and Windows passed; macOS cancelled. No platform is marked passed without completed logs.

## Controls and blockers

- Main/feature branch-protection read returned GitHub **403 Resource not accessible by integration**; settings were not changed. Previous recorded state was disabled, but this run could not independently re-verify it.
- Dependabot/code-scanning alert endpoints were not accessible through the current GitHub integration; the pip-audit result above is the concrete security finding.
- AWS remains design/research only; no AWS resources, permissions, KMS keys or restore environment are claimed configured or verified.
- Real Streamlit Community Cloud paper-account export remains outstanding. Protected `paper_state.json` was not read or written. Preserve the approved settings: 0.5% risk per trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown. V24 remains rejected.
- Synthetic daily-bar stop-loss research and PaperBroker regression were not rerun in this check; no new result is claimed. Existing PR CI evidence is reported above.

**Gate result: NO TRADE.** Independent full-history feeds, XLON exception reconciliation, exact-close USD/GBP, direct production execution-date/fee trace, three-period/cost/benchmark audit, and approved read-only paper-account state are still unresolved. No demo order may be proposed until all user-defined gates pass; any individual demo order still requires explicit user approval.
