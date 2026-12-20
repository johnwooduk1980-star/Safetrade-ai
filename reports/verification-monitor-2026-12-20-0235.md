# SAFETRADE verification monitor — 2026-12-20 02:35 UTC

## Decision

**NO-GO / NO TRADE.** This was a discrete evidence check. No signal was enabled, no order was submitted, no broker or Trading 212 account was accessed, and no production state, deployment, configuration or AWS resource was touched. V24 remains rejected.

## V64 audit evidence and calendar recheck

- Research branch: `v64-reproducible-market-audit`.
- Current HEAD before this report: `19236cee671ae8cd12ada0372cc99e02754ae81b` (01:37:34 UTC, report-only documentation commit).
- The requested historical run [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) remains a successful 2026-12-07 run on `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`. Its single Ubuntu job completed all steps. Artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798) is unexpired (1,268,715 bytes), with ZIP SHA-256 `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- The artifact was downloaded and inspected in this check. It remains the older Yahoo Finance / yfinance `auto_adjust=True` bundle, not an independent-source dataset. The exported OHLC files contain 2,523 VUSA.L rows, 1,911 VUAG.L rows, 2,512 MSFT rows and 2,512 AAPL rows. Their hashes and exception counts are recorded in the 2026-12-19 artifact-review report.
- Calendar recheck with the XLON session calendar confirms **2025-10-24** and **2026-03-06** were expected XLON sessions. Both dates are absent from both ETF CSVs. They remain unresolved source omissions; no synthetic rows were inserted.
- VUSA.L retains 36 material OHLC range inversions. VUAG.L retains 161 material inversions, 45 zero-volume rows and 56 rows with volume <=100. The old artifact lacks unadjusted source rows and download provenance; these cannot be classified as harmless adjustment behaviour. They remain invalid/unresolved.
- The current V64 workflow definition includes source manifests, row-level exceptions, missing-session output and production reconciliation. However, no current-code V64 workflow run was found for HEAD `19236cee...`; the successful 2026-12-07 artifact is not fresh evidence for the current code. No new audit or backtest was run.

## Independent data provider check

No qualifying raw files were obtained in this check.

- **HF Market Data:** its public repository README says the hosted application was removed from its hosting cluster on **2026-09-04**, and that source access is on request. The old public website search result still advertises a keyless API, but conflicts with the repository's explicit service-withdrawal notice. No API response or raw AAPL/MSFT file was retrieved, and no source access was requested. Do not treat the old endpoint/example as a functioning data source. Evidence: https://git.spboucher.ai/hfmarketdata and https://git.spboucher.ai/hfmarketdata/blob/main/README.md.
- **London Stock Exchange / LSEG:** the official Data Shop describes straight-from-source historical products and an End of Day Summary with open/high/low/close and volume, but requires a one-off download or subscription. The Data Shop factsheet lists EOD summary history from March 2022, so it would not alone cover VUSA.L's 2016 start. No purchase or account was made. Evidence: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products and https://www.londonstockexchange.com/content/dam/lse/en_us/documents/fact-sheets/data-shop-factsheet.pdf.
- **EODData:** the LSE download flow requires registration for free EOD services and says historical data can be purchased. No registration or purchase was made: https://www.eoddata.com/download.aspx?e=LSE.
- **Vanguard:** the public fund page exposes a long price-history download and confirms VUAG's London listing, GBP trading currency and ISIN, but the visible series is fund price/NAV information, not a verified full-history XLON traded OHLCV feed. It cannot replace exchange candles: https://www.vanguard.co.uk/professional/product/etf/equity/9694/sp-500-ucits-etf-usd-accumulating.
- Public LSE quote pages and other historical-price pages provide useful spot checks, not a complete raw file with a reproducible download, row count and hash. They do not resolve the 36/161 row exceptions or the two older missing sessions.

**Result:** no independent full-history OHLCV feed has been established for VUSA.L or VUAG.L, and no lawful raw independent AAPL/MSFT files were downloaded. Exact-close USD/GBP observations and independent currency-scale validation also remain outstanding.

## Indicators, ledger and OOS gates

The original artifact's formula-matched indicator comparison is not a canonical independent validation. Later branch tests document EMA/RSI/ATR/ADX fixtures, production ATR as rolling SMA rather than Wilder ATR, and RSI NaN when average loss is zero. Those tests validate formula behaviour only; they do not validate the Yahoo market data. Exact production per-trade execution dates and separate fee components remain unavailable, so the detailed three-way ledger reconciliation is incomplete.

The frozen OOS starts remain VUSA.L 2023-12-12, VUAG.L 2024-09-04, MSFT 2023-12-08 and AAPL 2023-12-08. No three-fold OOS, multi-cost (0.10% / 0.25% / 0.50% per side), spread/slippage or matched-cost buy-and-hold rerun was performed because the source and reconciliation prerequisites remain unresolved. No profitability claim is made.

## PR #7, CI and repository controls

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft, unmerged and undeployed at head `6c9046111b04f31a73f001e560f01effb2c40e00`.

The latest discovered completed historical CI runs for that unchanged PR head are:
- [47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109): Ubuntu, Windows and macOS matrix all completed successfully. Each platform log reports 26 revisioned-store tests, 23 signed-manifest/S3 tests, and 9 dashboard/PaperBroker tests plus 4 subtests.
- [47923539068](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539068): PR persistence/backup job completed successfully: 26 state-store tests, 2 state-persistence tests, 14 S3 backup tests, 9 signed-manifest tests and 9 dashboard/PaperBroker tests.
- [47923539230](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539230): S3 integration job completed; `pip-audit` reported no known vulnerabilities, compilation passed and the full suite reported 62 passed plus 4 subtests.

These are completed historical logs, not fresh CI for 2026-12-20. No queued jobs were observed. No merge/deploy or production action was taken.

GitHub branch metadata reports `protected=false` for both `main` and `v64-reproducible-market-audit`. No settings were changed. The latest accessible pip-audit result is successful, but current Dependabot/code-scanning alert status is not exposed by the available read interface and remains unverified.

AWS backup remains design-only: no AWS credentials, account access, bucket policy, IAM, KMS signing service, encryption, versioning, Object Lock, retention, TLS enforcement or real restore has been configured or verified.

## Protected paper account and risk settings

The real Streamlit Community Cloud export remains outstanding. Protected production `paper_state.json` was not read, reset, written or modified. The £50 paper account was not accessed. Approved settings remain risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%.

## Remaining blockers

1. Independent, full-history VUSA.L and VUAG.L OHLCV files.
2. Independent, full-history AAPL and MSFT raw files with confirmed adjustment basis.
3. Row-level resolution of 36 VUSA.L and 161 VUAG.L OHLC anomalies, VUAG volume anomalies, and the XLON omissions on 2025-10-24 and 2026-03-06.
4. Exact eligible US-close USD/GBP observations and verified GBP/GBp/GBX/GBXP scaling.
5. Production per-trade execution-date and itemised-fee reconciliation.
6. Fresh V64 CI evidence for the current code-bearing branch head.
7. Fresh PR #7 CI evidence for its current head.
8. Approved read-only Streamlit paper-account export.
9. Current dependency/security alert status.

**Overall: DATA REJECTED / NO-GO / NO TRADE** for VUSA.L, VUAG.L, MSFT and AAPL. None is READY FOR USER REVIEW.
