# SAFETRADE hourly verification — 2027-01-01 08:37 UTC

## Scope and safety
Discrete monitor check only; not continuous execution. Research-only. No production configuration, broker, hosted Streamlit state, protected `paper_state.json`, live account, AWS account, or credentials were accessed. No orders, merges, or deployments were performed. Approved risk settings remain 0.5% per trade, 1% daily loss limit, 20% maximum position fraction, and 5% maximum drawdown. V24 remains rejected.

## V64 branch and CI
Current branch head at check: `79ead69d89b61e9f14d6ba9ec0dbc94c6eb61e7b` (commit dated 2027-01-01 07:39:34 UTC; message: Record PR #7 startup failure retry result). The branch is unprotected.

Latest V64 workflow returned by GitHub: [51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), completed success on 2026-12-24, tested older commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`, job `159267378918`. Its steps completed successfully, including independent V64 reference/FX regressions and corrected historical audit. No Actions run is associated with the current branch head `79ead69d...` (GitHub query returned total_count 0). Thus current head has no fresh CI evidence.

## Market data source discovery
Newly reviewed public providers:
- [Market History quickstart](https://getmarkethistory.com/docs/quickstart) documents free no-key US daily bars, with date-range access limited to two years; requests are rate-limited to one dated request per address every 30 seconds. The docs do not by themselves establish a raw source lineage or corporate-action methodology adequate for V64.
- [MarketParquet](https://marketparquet.com/) states its free daily sample covers only the last year, while its complete archive is $79. Its public page shows a daily sample through 2026-12-31, including AAPL and MSFT, and describes split-adjusted OHLCV. The full archive was not purchased. A direct attempt to download the public sample file failed in this environment; no raw file or SHA-256 is claimed.
- [Tiingo FX documentation](https://www.tiingo.com/documentation/forex) describes historical intraday FX bars but requires a token. No credential was requested or used.
- [FXMacroData point-in-time reference rates](https://fxmacrodata.com/documentation/fx-fixing-timeline) requires a subscriber key for intraday reference-rate retrieval.
- [London Stock Exchange historical data](https://www.londonstockexchange.com/) remains a paid/permissioned route for full historical datasets.

No provider's public web page is treated as a substitute for retrieved raw data. No complete independent historical OHLC set was obtained for any of the four required instruments in this check. Dataset status: VUSA.L DATA REJECTED; VUAG.L DATA REJECTED; MSFT DATA REJECTED; AAPL DATA REJECTED. No hashes or download timestamps are claimed for files not retrieved.

## ETF anomalies and expected sessions
The prior archived V64 audit inventory remains the current evidence:
- VUSA.L: 36 finite OHLC inversions, one additional non-finite row, zero zero-volume rows.
- VUAG.L: 161 finite OHLC inversions, one additional non-finite row, 45 zero-volume rows and 46 rows with volume <= 1.
- Previously disputed XLON sessions: 2025-10-24 and 2026-03-06. Both are weekdays and are not listed among the LSE public holidays; the LSE says it generally operates each weekday except its published non-trading holidays. This supports treating them as expected sessions, but does not establish whether individual ETF price rows are vendor adjustment effects, corporate actions, or invalid data.
Official calendar reference: [LSE business days](https://www.londonstockexchange.com/en/resources/markets-products/business-days). No row was silently repaired, interpolated, or removed. Row-level classification remains unresolved pending independent raw source files and corporate-action evidence.

## State-store CI matrix
Workflow [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649) is completed success on PR #7 head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa` (2026-12-24). GitHub job metadata shows all three completed jobs succeeded:
- macOS job `162920767420`
- Windows job `162920769763`
- Ubuntu job `162920770795`
Each completed the revisioned JSON store multiprocessing/crash tests, ECDSA and isolated restore adversarial tests, dashboard-to-PaperBroker accounting reconciliation, and compilation steps. The run is historical evidence for that PR head, not a fresh run for V64 head.

## PR #7
[PR #7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open and draft, head branch `safetrade-s3-backup-recovery`, head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`, updated 2026-12-24 13:55:52 UTC.
- Push state-store workflow 51599282649: success.
- Pull-request S3 integration workflow 51599289469: success.
- Pull-request general workflow 51599289520: success.
- Pull-request state-store workflow 51599289455: startup_failure; jobs endpoint returns zero jobs, so no job log exists to inspect.
No retry or merge was performed in this check. AWS remains design-only; no resource configuration or live restore is claimed.

## Indicator, execution ledger, and stop diagnostics
The latest successful V64 reference run remains 51534174718 on the older commit above. The current V64 head has no new CI run. PR #18 (head `11208ccb220392951202a586d206c29f6a8f88ec`) has two failed workflows from 2026-12-09; PR #19 (head `7a4308234685cc1735278caa768ab8dfe414c8fd`) has a successful S3 workflow and a failed Pillow/security workflow from 2026-12-24. Both remain draft; neither is accepted as completed indicator/ledger evidence. Production execution-date and itemised-fee reconciliation remains incomplete. No profitability claims or OOS acceptance metrics are issued. Synthetic stop-loss work remains research-only.

## Repository protection and security
GitHub branch metadata confirms `main` head `219caa5e9069c35b9859e1791365a66f7bd71057` and `protected: false`; V64 feature branch is also `protected: false`. Rulesets endpoint returned an empty list. Direct branch-protection endpoint requests returned 403 (admin permission unavailable), so the metadata is the available evidence; settings were not changed. PR #7 S3 integration workflow passed, but this does not establish AWS deployment or account security.

## FX and currency
No exact US-session-close timestamp USD/GBP observations were retrieved. Daily reference rates, hourly bar-start labels, and providers requiring tokens/subscriptions are not accepted as synchronized close evidence. GBP/GBp/GBX/GBXP metadata and one-time scaling remain unresolved for the ETF source.

## Trade gate
OVERALL NO-GO — NO TRADE. Every instrument remains DATA REJECTED until complete independent raw history, exchange-session reconciliation, currency metadata/scaling, and (for USD assets) synchronized FX are accepted. Full production ledger/fee/date reconciliation and an approved read-only hosted paper-account export are also outstanding. No current signal or proposed order is presented. The protected paper account remains untouched.
