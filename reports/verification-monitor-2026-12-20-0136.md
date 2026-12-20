# SAFETRADE verification monitor — 2026-12-20 01:36 UTC

## Decision

**NO-GO / NO TRADE.** This is a discrete evidence check. No signal was enabled, no order was submitted, no broker or Trading 212 account was accessed, and no production state, deployment, configuration or AWS resource was touched. V24 remains rejected.

## V64 branch and original artifact review

- Branch: `v64-reproducible-market-audit`
- Branch HEAD before this report: `471eae85e9760e24ccf64a80426c57c0e1257542` (report-only commit, 2026-12-20 00:40:07 UTC).
- Requested workflow [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) completed successfully on 2026-12-07 at `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`. Its single job completed all steps successfully.
- Artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) is present, not expired, 1,268,715 bytes. Downloaded ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- The artifact is Yahoo Finance via yfinance, `auto_adjust=True`, daily, generated `2026-12-07T16:11:09Z`. It contains adjusted OHLC only; no unadjusted source files, row-exception export, missing-session list, or source download provenance manifest. It cannot qualify as independent market data.

Direct inspection of the four CSV payloads in that ZIP produced these hashes and counts:

| Instrument | CSV rows | SHA-256 | Range inversions | Zero volume | Volume = 1 |
|---|---:|---|---:|---:|---:|
| VUSA.L | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` | 36 | 0 | 0 |
| VUAG.L | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` | 161 | 45 | 1 |
| MSFT | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` | 0 | 0 | 0 |
| AAPL | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` | 0 | 0 | 0 |

Each CSV has zero duplicate dates. The audit.json source_rows field is one greater than the corresponding exported CSV row count for all four instruments; the recorded excluded-row count is zero. That one-row difference is unexplained and must be reconciled before the artifact is treated as complete.

VUSA.L and VUAG.L OHLC violations are material, not floating-point noise. The prior independent review found the same 36 and 161 anomalies in the same-provider unadjusted variants; this does not establish adjustment logic or corporate actions as the cause. Classify them as unresolved source/vendor OHLC invalidity pending venue records, not as confirmed corporate-action effects. Preserve all affected rows. VUAG.L's 45 zero-volume and one volume-one observations remain unresolved and must not be silently discarded.

Previously established XLON missing-session exceptions remain:
- 2025-10-24 — both ETFs
- 2026-03-06 — both ETFs
- 2026-12-17 — both ETFs (limited independent spot evidence suggests a Yahoo omission, but not a full-history resolution)

No row-level repair or interpolation is permitted. The older two dates remain unresolved.

## Indicators and trade ledger

The original artifact reports zero numerical difference against its formula-matched reference on compared rows, but its missing-reference counts include RSI zero-loss NaNs, ATR warm-up rows and ADX initialisation. Later V64 review records 25 indicator regression tests, including all-gain/all-loss/flat/zero-denominator/gap fixtures. Production ATR is a rolling SMA, not Wilder ATR; Wilder ATR is a separate comparison. RSI with zero average loss remains NaN. These checks establish formula behaviour only, not market-data validity. No indicator tests were rerun in this check.

The custom ledger previously reconciled aggregate trade counts, fee-inclusive P&L, equity curves, ending equity and drawdown against exposed production backtest outputs. Exact production per-trade execution dates and itemised fee components remain unavailable; date-by-date execution and fee reconciliation is therefore incomplete. The frozen OOS starts remain VUSA.L 2023-12-12, VUAG.L 2024-09-04, MSFT 2023-12-08 and AAPL 2023-12-08. No new backtest or profitability claim is made.

## Independent data acquisition

No qualifying raw independent files were retrieved in this check.

- Market History documents no-key daily US-stock downloads only over the last two years; the frozen dataset begins in 2016, so this cannot alone provide the required full-history AAPL/MSFT series. Its no-key endpoint is not a full-history substitute. See [download guide](https://getmarkethistory.com/docs/guides/download-historical-price-data/) and [US equities guide](https://getmarkethistory.com/docs/guides/historical-stock-market-data).
- No independent free no-account full-history VUSA.L/VUAG.L OHLCV feed has been established. The London Stock Exchange/LSEG historical product is commercial; EODData requires registration/purchase. No account, trial, subscription, key or password was created or requested.
- HF Market Data remains unavailable: its public repository says the hosted application was removed in September 2026. No raw AAPL/MSFT file or file-level adjustment metadata was obtained.
- Exact timestamped USD/GBP observations at each eligible US regular-session close were not obtained. Daily or hourly FX bars are not acceptable evidence of exact-close alignment.
- GBP/GBp/GBX/GBXP scale has not been established with complete provider metadata and independent price-scale checks.

Accordingly, all four instruments remain **DATA REJECTED** for signal use. No full indicator/backtest rerun, three-period OOS analysis, 0.10%/0.25%/0.50% per-side cost matrix, spread/slippage model or matched-cost buy-and-hold comparison was run.

## PR #7, state-store CI and repository controls

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft, unmerged and undeployed at head `6c9046111b04f31a73f001e560f01effb2c40e00`.

The latest discovered push and pull_request runs for that PR head are historical completed successes:
- [47923529121](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923529121) — revisioned JSON state-store matrix: Ubuntu, Windows and macOS all completed successfully. Each platform log reports 26 state-store tests, 23 signed-manifest/S3 tests, and 9 dashboard/PaperBroker tests plus 4 subtests.
- [47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109) — same three-platform matrix; all three jobs completed successfully with the same test counts.
- [47923539068](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539068) — PR persistence/backup job completed successfully: 26 state-store, 2 state-persistence, 14 S3 backup, 9 signed-manifest and 9 dashboard/PaperBroker tests.
- [47923539230](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539230) — S3 integration job completed successfully: `pip-audit` reported no known vulnerabilities, compilation passed, and the full suite reported 62 passed plus 4 subtests.

These are historical logs, not fresh current-head evidence. No new PR #7 run was observed in this check. AWS signing-key custody, IAM, bucket policy, encryption, versioning, Object Lock, lifecycle retention, TLS enforcement and real restore remain unconfigured/unverified. Mock-key tests are not AWS deployment evidence.

GitHub branch metadata reports `protected=false` for both `main` and the V64 branch. No protection setting was changed. Current dependency/code-scanning alert status remains unverified because the available read connection does not expose those alert endpoints.

## Remaining blockers and trade gate

1. Independent full-history VUSA.L/VUAG.L OHLCV.
2. Independent full-history AAPL/MSFT files and confirmed adjustment basis.
3. Row-level resolution of 36 VUSA.L and 161 VUAG.L OHLC violations, VUAG volume anomalies, and all missing XLON sessions.
4. Exact-close synchronized USD/GBP and confirmed currency scaling.
5. Production per-trade execution-date and fee-component reconciliation.
6. Fresh V64 CI for a current code-bearing head; current V64 HEAD has no workflow evidence.
7. Fresh PR #7/state-store CI for its unchanged current head.
8. Approved read-only Streamlit paper-account export remains outstanding. Protected production `paper_state.json` was not read or changed.
9. Current dependency/security alert state remains unverified.

Approved risk settings remain 0.5% risk/trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown. No fresh completed-candle signal was accepted. **NO TRADE** for VUSA.L, VUAG.L, MSFT and AAPL; none is READY FOR USER REVIEW.
