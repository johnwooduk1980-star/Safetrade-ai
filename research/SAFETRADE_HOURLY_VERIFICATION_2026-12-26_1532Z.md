# SAFETRADE hourly verification — 2026-12-26 15:32 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** Research-only. No orders, broker connectivity, deployment, merge, production changes, or access to the protected Streamlit paper account occurred. No current completed-candle alert can be issued.

## New independent data-source finding

The earlier HF Market Data candidate is no longer a viable feed on the evidence now available. Its own public project README says the live URL is out of service and the application was removed from its hosting cluster on **2026-09-04**; the repository describes itself as the remaining source of truth. The README's stated historical lake is built from FirstRate Data archives, not Yahoo, but the live API is unavailable and the raw lake is not included in the public repository. Public reference: https://git.spboucher.ai/hfmarketdata/blob/main/README.md . Direct web opens of https://www.hfmarketdata.io/ and https://www.hfmarketdata.io/v1/status failed in this run. No data was downloaded, so no row count or SHA-256 is claimed.

The official LSE Data Shop confirms that historical source datasets include end-of-day OHLC/volume and are available by one-off purchase or subscription. Its free total-market-volume report is not a substitute for daily OHLC. No purchase, account, or trial was made. Sources:
- https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products
- https://marketdata.londonstockexchange.com/historical-home

LSEG's global ordinary-share EOD product advertises both raw and corporate-action-adjusted OHLCV histories, but access is through commercial products/delivery channels; this is not a free lawful downloadable route established in this check: https://www.lseg.com/en/data-catalogue/equities/pricing/equities-ordinary-shares-eod-historical-data

Alpha Vantage's published full daily history is behind a premium API key, and its documentation requires an API key; the user has prohibited creating accounts or requesting/storing keys. It is not used: https://www.alphavantage.co/documentation/

Therefore VUSA.L, VUAG.L, MSFT and AAPL remain **DATA REJECTED** for the independent-data audit. Existing V64 Yahoo-derived data remains useful only as research evidence, not an independent source.

## CI and PR #7 — fresh inspection

PR #7 remains open, draft, unmerged. Head: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.
https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7

Latest pull_request runs for this head:
- Revisioned JSON store / backup authentication: [run 51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455) — overall failure because macOS job was **cancelled**; Ubuntu and Windows jobs completed successfully.
- S3 integration: [run 51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469) — success.
- PR persistence/backup regression: [run 51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520) — success.

Latest push runs:
- Revisioned JSON store / backup authentication: [run 51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649) — macOS cancelled; Ubuntu and Windows completed successfully.
- S3 integration: [run 51599282749](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282749) — success.

Actual completed logs were retrieved:
- Ubuntu and Windows: revisioned JSON state-store **26 tests**, ECDSA/signed-manifest plus S3 adversarial tests **23 passed**, dashboard/PaperBroker integration **9 passed plus 4 subtests**.
- PR persistence job: state persistence **2 passed**, S3 adapter **14 passed**, signed manifest **9 passed**; overall job completed successfully.
- S3 integration job: OSV pip-audit reports **“No known vulnerabilities found”**; Pillow regression **2 passed**; full test suite **64 passed, 4 subtests passed**.
- macOS: both latest matrix jobs were cancelled, so macOS is **NOT PASSED**. No inference from Ubuntu/Windows results.

The successful runs above are specific to 24 December 2026. No new V64 code test was run in this check. The latest V64 report-only commit `a709bddfcadb867bd439b7e36ee442d8b6004d97` had no push workflow returned for its exact SHA.

## V64 findings retained

The 24 December artifact `17746058043` from [V64 run 51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718) remains the latest inspected audit bundle. It uses Yahoo Finance/yfinance, so all four independent-data gates remain rejected. It records:
- VUSA.L: 36 material finite OHLC range inversions plus one non-finite row.
- VUAG.L: 161 material finite OHLC range inversions plus one non-finite row; 45 zero-volume and one volume-one observation flagged.
- Four candidate XLON sessions absent in both Yahoo-derived ETF datasets: 2025-10-24, 2026-03-06, 2026-12-18, 2026-12-21. These remain vendor-source absences against the audit calendar, not independently proven exchange-wide missing sessions.
- Indicator reference regressions and 20 aggregate ledger segments match within their recorded checks, but direct production per-trade execution-date and fee breakdown evidence remains unavailable.
- MSFT/AAPL exact US close-aligned USD/GBP observations and independent currency-scale confirmation remain missing.

No interpolation, repair, or silent exclusion was performed. The complete multi-cost and matching buy-and-hold audit was not run because the data gate has not passed.

## Remaining blockers and boundaries

1. Independent, lawful, retrievable OHLC for all four instruments, including exchange/source confirmation for each disputed ETF row and expected-session exception.
2. Exact timestamp-aligned USD/GBP observations for each eligible US close.
3. Independent authoritative GBP/GBp/GBX/GBXP metadata and scale validation.
4. Direct production per-trade execution-date and fee trace.
5. macOS CI completion.
6. Fresh branch-protection/security-administration evidence remains unavailable through the connected integration; no repository settings were changed.
7. AWS remains design-only. No AWS bucket, KMS, IAM, Object Lock, versioning, encryption, or restore has been configured or verified.
8. Streamlit Community Cloud paper-account export remains outstanding. The protected live `paper_state.json` was not read or written.

Keep risk controls unchanged: risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%. V24 remains rejected. Do not tune the strategy.

**Final: DATA REJECTED / NO-GO / NO TRADE.** No READY FOR USER REVIEW alert. This was a discrete verification pass; no continuous execution is claimed.
