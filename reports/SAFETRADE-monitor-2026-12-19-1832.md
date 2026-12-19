# SAFETRADE verification monitor — 2026-12-19 18:32 UTC

## Decision

**DATA REJECTED / NO-GO / NO TRADE.** This was a discrete read-only engineering and source-discovery check. No market-data bytes were successfully downloaded in this check, no market rows were changed, no order or broker action was attempted, and protected Streamlit paper state was not accessed.

## Repository and V64 evidence

- Branch: `v64-reproducible-market-audit`
- Observed HEAD: `49030d375fe5af4d8aba4dce07fb14ef13a5c037` (commit message: record HF Market Data withdrawal and V64 verification status, 2026-12-19 17:32 UTC).
- The last V64 workflow on this branch remains [run 50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), head `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`, completed-successful 2026-12-18 08:33:26 UTC. Its one Ubuntu job and all listed substantive steps completed successfully. This is **not** CI evidence for current HEAD `49030d3`.
- That run's artifact is [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473), SHA-256 `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`.
- The originally referenced [run 47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) and artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798) were checked. The workflow passed on 2026-12-07 at head `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`; its job was Ubuntu only. It is historical evidence, not current-head CI. Its artifact ZIP digest was recorded as `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- The latest source acquisition note already on the branch is `reports/independent-data-acquisition-2026-12-19-1730.md`. This monitor adds no new executable audit or market-data file.

## Independent data-source findings

### AAPL and MSFT

- HF Market Data is **not a functioning provider endpoint**. Its public project README states that the application was removed from its hosting cluster on 2026-09-04, processes stopped and node copy deleted; it says the repository is now the source of truth. The current search result confirms the old site is out of service. No HF Market Data raw AAPL/MSFT bytes were obtained, so no row counts, raw-file hashes, retrieval timestamps or actual downloaded-file adjustment basis can be asserted. The old indexed site example described split-and-dividend-adjusted prices, but that is not proof of the unavailable endpoint's actual file variant. Sources: https://git.spboucher.ai/hfmarketdata and https://www.hfmarketdata.io/.
- Market History documents a no-key US-stock daily CSV preview capped at the latest two years. Its direct AAPL and MSFT CSV endpoint URLs could not be retrieved through the available retrieval path in this check. Even if accessible, a two-year window would not cover the frozen V64 OOS start dates (2023-12-08 for both US tickers) as of 2026-12-19. It is a partial cross-check candidate only, not a substitute for the requested full-history HF files. Source: https://getmarkethistory.com/docs/guides/download-historical-price-data/.
- No AAPL/MSFT independent raw files accepted in this check. Adjustment basis remains unverified for any newly downloaded independent source.

### VUSA.L and VUAG.L

New public candidates were checked, but none meets the required free, no-account, full-history OHLCV standard:

1. **FT/Markit Digital** exposes VUSA:LSE:GBP historical OHLCV but states that only one year's data can be viewed at a time. This is a possible recent-period cross-check, not a full-history source. VUAG is not established by this FT result. Source: https://markets.ft.markitdigital.com/data/etfs/tearsheet/historical?s=VUSA%3ALSE%3AGBP.
2. **EODData** provides LSE EOD downloads, but explicitly requires free registration before downloading. It says up to 30 years of historical data can be purchased; free daily services are distinct from the purchased historical archive. No account was created or data downloaded. Source: https://www.eoddata.com/download.aspx?e=LSE.
3. **Vanguard's official fund directory** shows a large historical price list for VUAG (1,957 prices surfaced), including GBP and USD prices, but the displayed historical series is price/NAV-like data, not daily traded OHLC plus exchange volume. It cannot validate the disputed intraday range bars or zero-volume observations. Source: https://www.vanguard.co.uk/uk-fund-directory/product/etf/equity/9694/sp-500-ucits.
4. **LSEG/London Stock Exchange** describes authoritative unnormalised EOD products with OHLC and volume, but access is via its Data Shop/subscription or one-off historical purchase. Not free under the current constraint. Source: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products.
5. StockAnalysis pages surfaced recent VUSA/VUAG daily history, but the visible page coverage is only six months and source lineage is not sufficiently documented to establish a full-history independent feed. No file was retrieved.

**Result:** no genuinely independent free full-history London ETF feed was secured. No provider file, retrieval timestamp or hash is claimed.

## Unresolved London data exceptions (carried forward; not reclassified)

From the last completed V64 data audit:

- Missing expected XLON dates: **2025-10-24**, **2026-03-06**, and **2026-12-17** for both VUSA.L and VUAG.L. The latter needs careful date-context review: public quote evidence shows a VUAG session on 2026-12-17, so it must not be treated as a holiday. No authoritative raw venue record has yet reconciled these missing rows.
- VUSA.L: 36 material finite OHLC range inversions appear in both adjusted and unadjusted Yahoo source variants. The adjustment transformation alone is not an established cause. All 36 remain unresolved invalid observations.
- VUAG.L: 161 material finite OHLC range inversions also appear in both adjusted and unadjusted Yahoo variants. Additionally 45 zero-volume rows and one further row with volume 1 remain flagged. Low volume is not automatically excluded.
- These exceptions remain source/vendor-invalid pending independent venue records and corporate-action evidence. No row was repaired, interpolated, or silently dropped.
- The prior artifact's audit metadata incorrectly reported zero excluded invalid ETF rows while the extracted CSVs contain 36 VUSA and 161 VUAG invalid rows. Do not accept that zero-exclusion metadata.

## Indicators, FX and ledger

- Existing V64 evidence reports 25 indicator/reference/FX tests passed and EMA, RSI, ATR and ADX comparisons matched the separate recurrence implementation across 2,500 compared rows per instrument. Edge fixtures include all gains, all losses, flat series, zero denominators, gaps and true-range gap handling.
- Production ATR remains a rolling SMA, not Wilder ATR; the two are reported separately. RSI remains NaN when average loss is zero. These software checks do not cure invalid OHLC provenance.
- USD/GBP exact timezone-aware US regular-session-close observations are still not established. Daily/hourly FX bars are not accepted as exact-close evidence.
- Custom ledger parity with `bot._simulate_backtest` exists for trade counts, fee-inclusive net P&L, ending equity and drawdown in the existing run, but production per-trade execution dates and itemised fee components are not exposed for exact independent matching. That remains an open reconciliation gate.
- No multi-cost (0.10%, 0.25%, 0.50% per side), three-period OOS, documented spread/slippage and matched-cost buy-and-hold audit was rerun because the source-data gates remain unresolved.

## CI, PR and security controls

- V64 current-head CI: **not evidenced**. No workflow run for HEAD `49030d375fe5af4d8aba4dce07fb14ef13a5c037` was observed. No platform pass is claimed for this commit.
- PR #7 remains open/draft; no merge or deployment was attempted. Its head and historical successful CI evidence are unchanged from the prior 17:30 report; no fresh PR-head run was observed this check.
- Revisioned JSON store: historical completed Ubuntu, Windows and macOS matrix evidence remains available from earlier runs; no new run for the latest PR head was observed. Do not treat historical evidence as fresh current-head evidence.
- Main branch metadata reports `protected=false` from the accessible branch read. The earlier 17:30 note records the separate protection endpoint as 403; no repository setting was changed. Dependency/code scanning status remains unverified because alert endpoints were inaccessible.
- AWS remains design/research only. No AWS resources, credentials, bucket controls, KMS custody or restore have been configured or verified.

## PaperBroker, stop-loss and account safeguards

No new isolated test execution or log collection was completed in this source-discovery check; no test count is claimed. The existing synthetic stop-loss and PaperBroker work remains separate from live account state. The Streamlit Community Cloud paper-account export is still outstanding. Protected production `paper_state.json` was not read, reset, overwritten or modified. The £50 paper account remains protected. Approved settings remain 0.5% risk per trade, 1% daily loss limit, 20% max position fraction and 5% max drawdown. V24 remains rejected and was not tuned.

## Next evidence required

1. Obtain raw AAPL/MSFT files from a functioning lawful provider, with documented adjustment variant and source terms; HF Market Data cannot currently supply them.
2. Obtain independent full-history VUSA.L/VUAG.L OHLCV with currency/scale and corporate-action metadata.
3. Reconcile all disputed rows and the XLON missing dates against independent venue records.
4. Obtain exact-close timestamped USD/GBP observations.
5. Expose or independently reconcile production execution dates and itemised fees.
6. Run fresh V64 CI on current branch HEAD and inspect full job logs; then obtain fresh PR/matrix evidence as appropriate.

**Overall: NO-GO / NO TRADE.** No instrument is READY FOR USER REVIEW.
