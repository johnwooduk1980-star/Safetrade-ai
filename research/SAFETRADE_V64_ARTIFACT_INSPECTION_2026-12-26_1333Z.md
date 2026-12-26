# SAFETRADE V64 artifact inspection — 2026-12-26 13:33 UTC

## Decision

**NO-GO / NO TRADE.** This is a documentation-only inspection of the existing V64 artifact. No strategy, production configuration, broker, hosted paper account, or live state was changed or accessed. No source market data was downloaded in this run.

## Exact artifact and repository provenance

- Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265
- Workflow ID: 47863153265; completed success on 2026-12-07 16:11:14 UTC; head commit: `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`.
- Artifact ID: 16079447798; name: `safetrade-v64-reproducible-audit`; created 2026-12-07 16:11:10 UTC; 1,268,715 bytes.
- GitHub artifact digest and independently recomputed downloaded ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53` (match).
- Artifact retrieval/inspection: 2026-12-26 13:33 UTC.
- Research branch at inspection: `v64-reproducible-market-audit`, head `9573eb25fe54286194bf6652849d4bd0427b7479`; branch protection reports disabled. This branch head is newer than the audit workflow's head and the prior 06:32 report commit.

## Archived CSV inventory and hashes

These are hashes of the files inside the downloaded GitHub artifact, **not** original provider-response hashes. CSV row counts exclude the header.

| File | Data rows | Bytes | SHA-256 |
|---|---:|---:|---|
| `VUSA_L-adjusted-ohlc.csv` | 2,523 | 248,902 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| `VUAG_L-adjusted-ohlc.csv` | 1,911 | 181,304 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| `MSFT-adjusted-ohlc.csv` | 2,512 | 254,568 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| `AAPL-adjusted-ohlc.csv` | 2,512 | 256,624 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| `indicator-comparison.csv` | 9,406 | 2,232,468 | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| `trade-by-trade-ledger.csv` | 1,005 | 214,910 | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |
| `equity-curves.csv` | 18,804 | 1,625,121 | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |

The source metadata says Yahoo Finance via yfinance, daily interval, `auto_adjust=True`, `actions=True`, generated 2026-12-07 16:11:09 UTC. The archive contains adjusted CSV exports but no original raw HTTP response, vendor revision ID, provider response hash, retrieval timestamp for the original download, or explicit exchange-calendar reconciliation. The archived files are therefore reproducible artifacts, not independently sourced market history.

## Row and data-quality observations

- CSV counts are exactly one below the `audit.json` `source_rows` values for all four symbols: VUSA.L 2,523 vs 2,524; VUAG.L 1,911 vs 1,912; MSFT 2,512 vs 2,513; AAPL 2,512 vs 2,513. The report does not identify the missing source row or explain this one-row discrepancy. No row is reconstructed.
- The VUAG file contains 46 observations with volume <= 1 (45 zero-volume and one volume-one observation); dates range from 2019-05-14 to 2019-10-23. These are preserved in the archive. This inspection does not prove whether they represent vendor placeholders, listing/liquidity behaviour, or invalid records; exchange trade/volume records are needed.
- A simple OHLC invariant check on the four exported files found no rows where high was below the open/close/low, low was above the open/close/high, or any OHLC value was non-positive. This does **not** clear the previously reported 36 VUSA.L and 161 VUAG.L adjusted-range anomalies: their original anomaly predicate and row-level exception table are not included in the archived JSON summary, so they remain unresolved and DATA REJECTED.
- No duplicate source dates were found in these four CSVs. That is not a substitute for reconciling expected XLON/XNAS sessions.
- Candidate missing XLON dates 2025-10-24 and 2026-03-06 remain unverified against an authoritative exchange calendar and trade tape. They are not asserted to be confirmed missing sessions.
- No OHLC rows were interpolated, repaired, excluded, or silently dropped during this inspection.

## Indicator evidence in the archived audit

The JSON reports zero maximum absolute difference for EMA fast/slow/trend and for reported RSI/ATR/ADX numeric overlaps. However, the comparison uses implementations of the same stated formulas, and the audit itself says this is not a canonical-formula validation. It also reports independent missing values: RSI 1–3 rows depending on instrument, ATR 13 rows per instrument, ADX 1 row per instrument. The documented RSI zero-loss NaN behaviour remains a known edge case, not a validated intended trading convention. Production ATR SMA versus Wilder ATR has not been independently resolved. All-gain, all-loss, flat, zero-denominator and gap fixtures have not been evidenced as separately run in this artifact. Indicator gate remains OPEN.

## Trade-ledger evidence

The archive contains 1,005 trade rows, but its summary does not publish a three-way reconciliation of custom ledger, `bot._simulate_backtest` and `bot.run_backtest` by instrument and segment, including execution dates, fees, ending equity and drawdown. Prior one-trade train/OOS versus full-period count differences remain outstanding. No claim of ledger parity is made. The full backtest/ledger gate remains OPEN.

The original audit summary used one per-side cost of 0.10%, and the strategy snapshot includes EMA20/EMA50/EMA200, RSI, ADX and ATR stop/trailing settings. This is not the required multi-cost 0.10%/0.25%/0.50% per-side audit with documented spread/slippage and matching buy-and-hold. No profitability conclusion is drawn.

## Independent data and FX blockers

- HF Market Data remains a candidate keyless provider, but the live API and documentation endpoints returned inaccessible errors in this run; the container also failed DNS resolution for `www.hfmarketdata.io`. No raw response or data hash was produced.
- LSE's official historical catalogue offers source historical products through its Data Shop, including one-off purchase or subscription. No purchase/account was made. Its free T+1 total-market-volume report is volume corroboration only, not daily OHLC.
- No exact US session-close USD/GBP observations were retrieved. Daily UTC end-of-day FX and hourly bar-start values do not satisfy the exact timestamp requirement.
- Currency metadata and GBP/GBp/GBX/GBXP scale for all source files has not been fully established from an independent provider.

## CI and platform status

No workflow was returned for the current V64 branch head `9573eb25fe54286194bf6652849d4bd0427b7479` on push or pull_request. The successful historical V64 workflow is the 2026-12-07 run linked above; it is not evidence of current platform status.

Latest inspected PR #7 head remains `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`, open and draft, not merged. Its 2026-12-24 push and pull_request workflows completed successfully (S3 integration and PR workflow), but the separate revisioned-store matrix runs on that head had macOS cancelled, not passed. Ubuntu and Windows jobs completed successfully in those matrix runs. No current macOS success is established. The PR includes material strategy changes (EMA200/ADX filters and changed exit/stop rules), so it is not backup-only and must not be treated as the unchanged approved strategy. No merge/deploy was made.

## Final gate

- VUSA.L: **DATA REJECTED** — independent OHLC, 36 historic anomalies, expected XLON sessions and currency/scale evidence unresolved.
- VUAG.L: **DATA REJECTED** — independent OHLC, 161 historic anomalies, 46 low/zero-volume rows, expected XLON sessions and currency/scale evidence unresolved.
- MSFT: **DATA REJECTED** — independent full history and exact-close USD/GBP unavailable.
- AAPL: **DATA REJECTED** — independent full history and exact-close USD/GBP unavailable.

Overall **NO-GO / NO TRADE**. Do not run the complete backtest or issue readiness alerts until every instrument's data, calendar, FX, currency, indicator and ledger gates are independently evidenced. PaperBroker and dashboard tests must remain isolated; no live Streamlit `paper_state.json` was read or modified. AWS remains design-only, with no credentials/resources/restore verified. Preserve approved risk settings: 0.5% risk/trade, 1% daily loss limit, 20% max position fraction and 5% max drawdown. V24 remains rejected.
