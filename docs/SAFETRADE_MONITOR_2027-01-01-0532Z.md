# SAFETRADE hourly verification — 2027-01-01 05:32 UTC

## Disposition

**DATA REJECTED / NO-GO / NO TRADE.** This is one discrete check. No broker session, order, production paper-state file, AWS account, deployment, production configuration, main-branch setting or protected repository setting was accessed or changed.

## Fresh public-source research

- StockAnalysis's own data-source documentation says S&P Global Market Intelligence supplies its historical price data, but S&P does not allow downloads. Its public pages are therefore secondary visual/reference evidence, not raw source files suitable for this audit's SHA-256/provenance requirements. The documentation also distinguishes S&P data from Fiscal AI and other downloadable data providers: https://stockanalysis.com/data-sources/ and https://stockanalysis.com/help/data-and-downloads/about-our-data/.
- London Stock Exchange's official historical-data page confirms one-off historical downloads and subscriptions are available through the LSE Data Shop. This is an official route, but no purchase/account was made: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products.
- Public secondary reports now claim Stooq free historical downloads end on 2027-01-01, and independent reports describe browser/API access barriers. These claims were not confirmed by an authoritative Stooq notice in this check. Do not treat Stooq as an available feed until an actual lawful download and terms/access check succeed.
- No raw, complete, independent OHLC files were retrieved in this check. No source-data SHA-256 hashes, complete row counts or adjustment manifest are claimed.

## Four-instrument data status

- VUSA.L: **DATA REJECTED** — no raw independent full-history download; Yahoo row anomalies and session reconciliation remain open.
- VUAG.L: **DATA REJECTED** — no raw independent full-history download; 161 finite range inversions, one non-finite row and the prior 45 zero-volume / 46 volume<=1 observations remain to be reconciled against source rows.
- MSFT: **DATA REJECTED** — no complete accepted independent OHLC history and no timestamp-exact USD/GBP observation at each eligible XNAS close.
- AAPL: **DATA REJECTED** — same blockers.

The previously disputed XLON dates 2025-10-24 and 2026-03-06 remain to be reconciled row-by-row against authoritative source data and exchange sessions. No interpolation, silent repair or exclusion was performed. The prior VUSA count discrepancy (36 finite inversions plus one non-finite row) also remains a report reconciliation item.

## V64 branch and CI

- Branch: `v64-reproducible-market-audit`.
- Last recorded branch head in the prior monitor report: `12e59296370d890c7401e567d2ee857daa473fff`.
- GitHub returned no push or pull_request workflow runs for that commit in this check. Therefore no fresh CI pass is claimed for that branch head.
- Previous successful V64 workflow 51534174718 tested `3e0ef3ba10217088a88f9bdef9377e4686edc098`, not the recorded current head. Its artifact 17746058043 and 25 reference tests remain historical evidence only.
- The original user-referenced workflow 47863153265 / artifact 16079447798 remains historical evidence, not current-head evidence.
- The inspected `bot.py` still has production RSI behaviour that replaces zero average loss with NaN, production ATR uses a rolling SMA, and ADX uses exponentially smoothed components. The separate draft indicator work in PR #18 has not been executed by CI and must not be treated as accepted production behaviour.

## New draft work discovered

- PR #18, "Correct Wilder indicators and add independent out-of-sample validation", remains draft and its own description says its workflow has not yet been executed. It proposes Wilder smoothing and a Yahoo/Stooq reconciliation, but Stooq access/availability and adjustment basis must be established before accepting the dataset.
- PR #19, "Expose dated, fee-level paper and backtest execution ledger", remains draft. Its description records Ubuntu validation but says Windows and macOS remain under validation. It addresses a real V64 blocker: production backtest API does not currently expose the itemised per-trade execution-date/fee detail required for exact reconciliation. Do not merge or deploy either PR.

## PR #7 CI recheck

- PR #7 remains open and draft.
- Pull-request run 51599289520: completed success; job 159483759036 log inspected. Its log shows the S3 backup adapter test group completed (9 passed) and dashboard/PaperBroker integration completed (9 passed), including duplicate-candle idempotency, risk lock, overnight gap fill, prior-close strategy exit precedence, same-session entry/stop and cash/fee/trade-history reconciliation.
- Pull-request run 51599289469: completed success; job 159483758485 log inspected. OSV audit reported no known vulnerabilities; Pillow regression tests 2 passed; full test suite 64 passed plus 4 subtests; compile passed.
- Pull-request run 51599289455: startup_failure; job list is empty. No job logs exist to inspect and no retry was triggered.
- No merge or deployment occurred. The PR diff still requires review for changes outside its backup/restore scope.

## Other controls

- Revisioned JSON store three-platform evidence remains the previously completed run 51599282649. It is not new CI from this check.
- AWS remains design-only; no AWS resources or restore are configured or verified.
- Branch protection/security-alert inventory remains unavailable through the connected integration; no settings changed.
- Hosted Streamlit paper-account export remains outstanding. Protected production `paper_state.json` was not accessed.
- Approved risk settings remain 0.5% risk/trade, 1% daily loss limit, 20% max position fraction and 5% max drawdown.
- V24 remains rejected and untouched.

## Decision

Do not run the full three-window OOS/cost/buy-and-hold audit until all four complete datasets, row-level exceptions, exchange sessions, currency metadata, exact-close FX, execution dates, itemised fees and ledger records reconcile.

**Overall: NO-GO / NO TRADE.** No signal was enabled and no order was submitted.
