# SAFETRADE hourly verification — 2026-12-31 16:33 UTC

## Disposition

**DATA REJECTED / NO-GO. NO TRADE.** This is a discrete verification update. No signal was enabled, no order was submitted, and no production paper-state file, hosted account, broker, credentials, AWS resource or production configuration was accessed.

## Repository and CI state

- Research branch: `v64-reproducible-market-audit`, current observed head `5818f9405510bcb92c6d997b012fdad2ba319394` (15:35:48Z, documentation/monitor record).
- Latest V64 code-bearing workflow located: [run 51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`, completed success 2026-12-24 07:16Z. It is not CI evidence for the current branch head.
- V64 job `159267378918`: 25 independent-reference/FX unit tests passed; compile step and audit step completed. The test log explicitly covers all-gains RSI NaN, all-loss RSI=0, flat RSI/ATR, gap handling, SMA-vs-Wilder ATR, exact-time FX and currency conversion rejection.
- Artifact `17746058043`, ZIP SHA-256 `f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`. Artifact generated 2026-12-24 07:16:44Z. It records normalized CSV hashes, not original provider HTTP payload hashes (unavailable through yfinance's parsed-DataFrame acquisition path).
- Earlier requested artifact `16079447798` remains available; ZIP SHA-256 `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`. Its 2026-12-07 data is older and has unexplained one-row source/export count differences. The 2026-12-24 artifact is the stronger reproducibility record, but neither is an independent provider feed.
- PR #7 remains draft, open and unmerged at head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`. Its 2026-12-24 push and pull-request S3 tests succeeded; PR persistence/backup job succeeded. The revisioned JSON store CI matrix passed on Ubuntu, Windows and macOS. A separate PR workflow run `51599289455` ended `startup_failure` and returned no job records; this is not a test failure with a readable test log, but remains a workflow-startup blocker to investigate.
- Logged test counts from the completed PR7 runs: 64 passed plus 4 subtests for full suite; revisioned-store job showed 23 passed and dashboard/PaperBroker integration 9 passed plus 4 subtests on each OS; dedicated dashboard job ran 9 tests successfully. S3 adapter tests and pip-audit step completed successfully. No AWS integration or real restore was performed.
- Main and research/PR feature branches report `protected=false`; repository rulesets endpoint returned an empty list. No protection setting was changed. Dependabot/code-scanning alert endpoints were not available through the current GitHub integration, so alert inventory is not verified.

## V64 data-quality results (single provider: Yahoo Finance via yfinance)

The 2026-12-24 artifact requested adjusted and unadjusted 10-year daily data. Both downloads are the same provider and are **not independent sources**. Provider download completion timestamps are recorded in the artifact; raw response bytes and raw-payload hashes are unavailable. Hashes are SHA-256 of normalized CSV serialization.

- VUSA.L: 2,522 adjusted and 2,522 unadjusted rows; 37 excluded range-invalid/nonfinite rows (36 material finite range inversions plus 1 nonfinite row); no zero/low volume rows. Adjusted and unadjusted source rows both exhibit the 37 exceptions, so this artifact does not attribute them to the adjustment transform. No vendor/corporate-action cause is proven.
- VUAG.L: 1,922 adjusted and 1,922 unadjusted rows; 162 excluded rows (161 finite range inversions plus 1 nonfinite row); 45 zero-volume and 46 volume<=1 observations. All 162 range exceptions appear in both adjusted and unadjusted series. Low/zero-volume observations are retained in source-observation records; cause remains unproven.
- MSFT and AAPL: 2,512 source rows each, no OHLC range, duplicate-date, zero-volume or calendar exceptions reported in this artifact.
- XLON expected-session exceptions for both ETFs: **2025-10-24, 2026-03-06, 2026-12-18, 2026-12-21**. No synthetic rows were inserted. XNYS calendar reconciliation for MSFT/AAPL reported no missing sessions. These findings are from a Yahoo-only snapshot and still need independent venue evidence.
- Currency metadata in this snapshot: VUSA.L/VUAG.L GBP; MSFT/AAPL USD. GBP/GBp/GBX scaling must remain explicit. USD-to-GBP production conversion is blocked because daily FX data does not prove an observation at the exact eligible US asset timestamp.

## Indicator and execution reconciliation

The reference test module passed 25 cases. The production ATR is a 14-period rolling SMA of true range; Wilder ATR is a different recursive smoothing and a fixture confirms divergence. Production RSI intentionally retains NaN when average loss is zero (all-gains and flat edge cases); all-loss RSI is zero. These behaviours are documented and tested, not silently normalized. Independent formula tests reproduce production recurrences but are not a third-party indicator oracle.

The artifact's 20-row reconciliation (four instruments x five segments) reports matching custom-ledger versus `bot._simulate_backtest` trade counts, per-trade net P&L sequences, equity curves, ending equity and max drawdown; `bot.run_backtest` trade counts, ending equity and drawdown also match. Fee arithmetic matches the research ledger. However, production APIs do not expose per-trade execution timestamps or a separate fee breakdown, so direct production execution-date/fee parity remains unproven. The preserved frozen OOS starts are VUSA.L 2023-12-12, VUAG.L 2024-09-04, MSFT 2023-12-08 and AAPL 2023-12-08. The required three chronological OOS windows, three cost levels (0.10%, 0.25%, 0.50% per side), documented spread/slippage and matched-cost buy-and-hold comparison are not established.

## Public-source check on 2026-12-31

A fresh web check surfaced StockAnalysis historical pages identifying S&P Global Market Intelligence as the data source. The public pages show only a 6-month table, not a downloadable full-history source file with preserved bytes and reproducible metadata. They are a short-window cross-check only and cannot clear the ten-year independent-feed gate. The 31-Dec observations displayed during the check were intraday/partial, not completed daily candles: VUSA.L page 10:28 GMT; VUAG.L page 08:00 GMT; MSFT page 10:42 EST; AAPL page 09:31 EST. They are not used for signal screening.

Official LSE historical analytics products include source-level historical data, but access is via the LSE Data Shop and one-off purchase/subscription; no purchase or account creation was attempted. TrueFX historical tick material advertises timestamped FX data, but current archive access requires account registration according to public documentation; no account was created and no FX file was downloaded. No same-time USD/GBP observations have been validated.

## Remaining blockers and safety

1. No complete, independent, no-account/no-key/no-payment daily OHLC feed for all four instruments has been retrieved.
2. All VUSA.L/VUAG.L row exceptions and the four listed XLON session gaps remain unresolved against independent venue data.
3. USD/GBP exact-close timestamp alignment and quote-currency/scale verification remain blocked.
4. Production per-trade execution-date and separately exposed fee parity remain unproven.
5. Three OOS windows, multi-cost/slippage analysis and matching-cost buy-and-hold are not complete.
6. Current Streamlit Community Cloud paper-account export remains outstanding and requires explicit approval. The protected `paper_state.json` was not read or modified.
7. AWS remains design-only; no resources, roles, KMS keys, bucket controls or restore were configured or verified.
8. PR #7 remains draft; no merge/deploy. One workflow startup failure remains unresolved.
9. Main and feature branch protection remain disabled; no settings changed. Dependency/security alert inventory remains unverified through the available integration.

Preserve the approved risk configuration unchanged: risk per trade 0.5%, daily loss limit 1%, maximum position fraction 20%, maximum drawdown 5%. V24 remains rejected and untouched. No profitability claim is made.
