# SAFETRADE hourly verification — 2026-12-31 17:39 UTC

## Disposition

**DATA REJECTED / NO-GO / NO TRADE.** This is one discrete scheduled check. No order, broker session, protected production paper-state file, AWS account, deployment or production configuration was accessed. No strategy parameters were changed.

## Fresh public-source findings

### London ETF spot checks — EODData

Fresh search surfaced EODData daily history pages for both London ETFs:

- VUAG: https://eoddata.com/stockquote/LSE/VUAG.htm
- VUSA: https://www.eoddata.com/stockquote/LSE/VUSA.htm

The pages currently display recent daily OHLCV rows, but not a complete downloadable full-history file. Observations include:
- VUAG 2026-12-30: O 112.8, H 113.2, L 112.1, C 112.2, volume 227.2K (display rounded to one decimal).
- VUSA page currently reaches 2026-12-29, not 2026-12-30.
- Both pages display zero-volume carry-forward rows on 2026-12-25 and 2026-12-28. Those dates are not to be treated as genuine traded sessions/candles without official calendar and source semantics.
- Both pages show non-zero-volume records for 2026-12-18 and 2026-12-21. This conflicts with the prior Yahoo/yfinance artifact's expected-session missing-row flags for those two dates. It is evidence of a Yahoo-source/export omission candidate, not final adjudication; exact full OHLC rows, source metadata and official venue evidence are still required.

EODData's bulk-download page states registration is required for downloads, and its full historical archive is a paid product. No account, subscription, trial or purchase was attempted:
https://eoddata.com/Download.aspx?e=LSE

The public snapshots are rounded and cannot establish the complete row-level comparison, currency metadata, raw-byte hash, adjustment basis or full ten-year coverage.

### US daily OHLC — Market History

Current official provider docs confirm free no-key dated daily US stock downloads only for the latest two years, one request per address every 30 seconds. The dataset advertises longer coverage from 2016, but full-history/bulk access requires a key/paid bars. The documented CSV endpoints for AAPL and MSFT were attempted in this run; the web retrieval tool returned inaccessible/internal errors. No bytes, row counts, source timestamps or hashes were obtained.

- https://getmarkethistory.com/docs/guides/download-historical-price-data/
- https://getmarkethistory.com/data/stocks/us/

No credentials, account or paid access were requested.

### FX exact-time candidate

Dukascopy's public dukascopy-node documentation describes historical tick downloads containing bid and ask with millisecond UTC timestamps. This is a plausible no-key route for building timestamp-aligned FX evidence, but no tick file was downloaded in this check and the correct direct/inverse quote convention for USD-to-GBP still needs to be confirmed and tested.

- https://www.dukascopy-node.app/downloading-tick-data
- https://www.dukascopy-node.app/output-formats
- https://www.dukascopy-node.app/download-free-forex-tick-data

Hourly bar-start times or daily FX candles remain unacceptable substitutes for an exact asset timestamp.

## V64 branch and historical audit

- Research branch: `v64-reproducible-market-audit`.
- The latest inspected documentation commit remains `954ba6ce5b51cadce01c888dc3214177f18d4498`; its report records code-bearing head `5818f9405510bcb92c6d997b012fdad2ba319394`.
- No push workflow was returned for either documentation commit. Therefore there is no new CI evidence for the current report-only head.
- Latest code-bearing V64 audit workflow inspected: [51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), commit `3e0ef3ba10217088a88f9bdef9377e4686edc098), completed 2026-12-24.
- Job `159267378918` completed successfully. Its log records reference/FX tests and audit generation. The 25-test reference suite, compile step and audit step passed in that historical run.
- The log itself confirms production API limitation: `bot._simulate_backtest` does not expose per-trade entry/exit dates or separate fee breakdown. Therefore exact production execution-date and separately exposed fee parity remain unproven.
- The same log documents production ATR as 14-period SMA of true range versus separately reported Wilder ATR; production RSI leaves zero-average-loss cases NaN. These semantics were tested, but the tests are not evidence of an independent provider feed.

Previously recorded Yahoo-only row exceptions remain:
- VUSA.L: 36 finite range inversions plus one non-finite row in the 2026-12-24 artifact.
- VUAG.L: 161 finite range inversions plus one non-finite row; 45 zero-volume observations and 46 volume <= 1.
- The earlier 2026-12-07 artifact's 36/161 counts differ because it did not report the later non-finite row.
- 2025-10-24 and 2026-03-06 remain missing-session candidates requiring independent full-history and official XLON reconciliation.
- 2026-12-18 and 2026-12-21 are now disputed: EODData public pages show non-zero-volume observations, while the Yahoo-only artifact flagged them missing. Do not count them as confirmed missing sessions until reconciled.

No row was interpolated, repaired or silently discarded. No new raw provider file was obtained, so no new source-file SHA-256 or download timestamp is claimed.

## PR #7 and CI

Fresh connected GitHub lookup confirms PR #7:
- https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7
- Open, draft, unmerged.
- The PR body says backups are opt-in and AWS bucket policy, versioning, encryption, IAM, lifecycle retention and real restore are not configured.
- Current head previously reported as `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

Inspected completed PR regression job `159483759036` from run `51599289520`: the job completed successfully. Its verbose log includes 26 revisioned JSON-store tests, 2 state-persistence tests, 14 S3 adapter tests and 9 signed-manifest tests, with dashboard/PaperBroker reconciliation and compilation steps also completed. This is mocked/isolated CI evidence, not live AWS restore evidence.

Previously observed PR run `51599289455` ended `startup_failure` with no jobs created. No new PR run was returned for the known PR head in this check.

The V64 workflow `51534174718` is a historical success, not a fresh CI run for the report-only head. No new CI run was triggered.

## Security and operational boundaries

- Main/feature branch protection: prior metadata said disabled; a current branch-protection endpoint returned 403 through the connected integration. Current protection status is therefore not freshly verified. No settings changed.
- Complete Dependabot/code-scanning alert inventory is unavailable through this integration. The historical PR OSV step is not a substitute for a current repository-wide inventory.
- AWS remains design/research only. No AWS resource, IAM role, KMS key, encryption, Object Lock or real restore is configured or verified.
- Streamlit Community Cloud read-only paper-account export remains outstanding and requires explicit approval. The protected production `paper_state.json` was not accessed.
- Preserve approved risk settings: risk per trade 0.5%, daily loss limit 1%, maximum position fraction 20%, maximum drawdown 5%.
- V24 remains rejected and untouched.

## Instrument readiness

- VUSA.L: **DATA REJECTED** — no complete independent full-history feed; old and new recent snapshots are incomplete/rounded and source rows remain disputed.
- VUAG.L: **DATA REJECTED** — same full-history and row-level exception blockers; recent EODData rows are only a spot-check.
- MSFT: **DATA REJECTED** — no complete independent ten-year feed retrieved; exact-time USD/GBP not validated.
- AAPL: **DATA REJECTED** — same independent-history and exact-time FX blockers.

Do not run the complete three-window OOS, multi-cost (0.10%, 0.25%, 0.50% per side), spread/slippage and matched-cost buy-and-hold acceptance audit until all source data, disputed rows, FX, execution dates, fees and ledger items are reconciled. No profitability claim is made.

**Overall: NO-GO / NO TRADE.**