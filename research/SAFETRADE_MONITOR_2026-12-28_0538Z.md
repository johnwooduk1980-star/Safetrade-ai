# SAFETRADE discrete verification report — 2026-12-28 05:38 UTC

## Scope and safety
One discrete check only. Paper/research-only. No production configuration, protected live `paper_state.json`, Streamlit Community Cloud export, broker credentials, Trading 212 account, AWS resources, orders, deployment or merge were accessed or changed. Approved risk settings remain 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown.

## V64 reproducible audit
- Target branch: `v64-reproducible-market-audit`.
- Branch exists in GitHub branch search. A current branch-head SHA was not exposed by the available branch-search response; do not infer one from prior reports.
- Original workflow: `47863153265`; artifact: `16079447798`; original audit commit: `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`.
- No new independent OHLC files were retrieved in this check. Therefore no new hashes, download timestamps or row counts can honestly be reported.
- Outstanding prior exceptions remain: 36 VUSA.L OHLC range anomalies; 161 VUAG.L OHLC range anomalies; 45 VUAG.L zero-volume observations; candidate missing XLON sessions 2025-10-24 and 2026-03-06. These remain unclassified until row-level independent source and corporate-action evidence is available. No rows were repaired or dropped.

## New source-access findings
- Market History documentation describes a no-key route for US daily bars: newest 100 bars, and dated daily ranges over the latest two years. Its US bars are stored raw/as-traded; split-adjusted and split-plus-dividend-adjusted views are distinct explicit options. This is potentially suitable for independent MSFT/AAPL research, but no data payload could be retrieved through the current web/API retrieval path, so no data file/hash is claimed.
- Market History documentation distinguishes its FX dataset from US equities. The no-key dated-range allowance is documented for US stocks and crypto, not as proof of free historical intraday FX. No exact-close USD/GBP observations were retrieved; FX remains blocked.
- The LSE official historical-data page states that its historical products are straight-from-source and unnormalised and are available through the LSE Data Shop as subscriptions or one-off history downloads. Its End of Day Summary includes opening/closing prices, high/low and cumulative volumes. Its Total Market Volume report is described as having no subscription charge, but this is not a substitute for full OHLC history. No LSE Data Shop account, purchase or download was made.
- API endpoint opens for AAPL, MSFT, VUSA.L and VUAG.L were inaccessible via the current web retrieval route. This is a retrieval-channel failure, not evidence that the provider lacks the symbols.

## CI and PR #7
- PR #7 remains open and draft: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7. No merge or deployment.
- PR head previously observed in the current workflow records: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.
- PR workflow `51599289520`: completed success. Actual job log `159483759036` confirms 9 dashboard/PaperBroker integration tests passed, 4 subtests passed, and compileall completed. Covered duplicate-candle idempotency, gap and intraday stops, prior-close strategy-exit precedence, invalid OHLC rejection, same-session entry/stop, risk lock, cash, fees and ledger reconciliation.
- S3 integration workflow `51599289469`: completed success. Actual job log `159483758485` confirms OSV: no known vulnerabilities; Pillow regression: 2 passed; full test suite: 64 passed plus 4 subtests.
- Revisioned state-store push workflow `51599282649`: Ubuntu and Windows completed successfully. macOS job was cancelled on the previous attempt; a retry was accepted and the latest jobs query now shows macOS job `161525456626` queued. It is not passed.
- Revisioned state-store PR workflow `51599289455`: workflow-level `startup_failure`; jobs endpoint still returns no jobs after a retry request. Treat PR-event state-store CI as blocked/unverified.
- The completed Ubuntu/Windows job step summaries show multiprocessing/crash tests, genuine ECDSA and isolated restore adversarial tests, dashboard-to-PaperBroker accounting reconciliation and compilation. Do not infer a platform-wide pass for macOS until its queued job completes and its logs are inspected.

## Security and operational blockers
- The current run did not independently query branch-protection settings. Previous check reported main and V64 branch protection disabled; no settings were changed.
- OSV audit in S3 workflow passed with no known vulnerabilities. Dependabot and GitHub code-scanning alert inventory remains unverified through the available connector.
- AWS backup remains design-only; no AWS account or credentials were used.
- Streamlit Community Cloud paper-account export remains outstanding. Protected production state was not read or changed.
- Indicator independent-reference fixtures, production ATR SMA vs Wilder difference, RSI zero-loss NaN behaviour, full custom-ledger reconciliation and three-segment out-of-sample/backtest comparisons were not rerun because independent complete input datasets and FX are unavailable.
- VUSA.L, VUAG.L, MSFT and AAPL remain DATA REJECTED for the requested full audit. No profitability claims.

## Decision
**NO-GO / NO TRADE.** Independent complete OHLC, all disputed ETF rows, missing-session explanations, verified currency scale, exact-close FX for USD signals, indicator/ledger reconciliation and approved read-only paper-account state are not all evidenced. No signal or order was generated or submitted.
