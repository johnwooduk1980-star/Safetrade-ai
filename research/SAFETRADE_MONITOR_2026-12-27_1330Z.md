# SAFETRADE monitor — 2026-12-27 13:30 UTC

## Decision

**NO-GO / NO TRADE.** Discrete monitor check only. No orders, broker connection, deployment, merge, production change, or access to protected `paper_state.json`.

## New independent-source findings

### Official London Stock Exchange pages

The current LSE pages identify both target lines as GBP-traded and provide the 24 December 2026 close:

- VUSA: GBP 109.595, ISIN IE00B3XXRP09, MIC XLON; source says closed 24 Dec 2026.
- VUAG: GBP 112.22, ISIN IE00BFMXXD54, MIC XLON; source says closed 24 Dec 2026.
- VUAG daily trade recap shows 1,179 trades on 21 Dec 2026 and 823 trades on 18 Dec 2026.

These are official listing/price and trade-recap cross-checks, not complete daily OHLCV history. They do establish that 18 and 21 December 2026 were active VUAG trading dates; if absent from the archived VUAG daily file, the absence is a vendor/data omission, not an XLON closure. The current LSE page does not establish the complete VUSA OHLCV for those dates.

Sources:
- https://www.londonstockexchange.com/en/quote/etps/VUSA/vanguard-funds-plc
- https://www.londonstockexchange.com/en/quote/etps/VUAG/vanguard-funds-plc

### Free US historical candidate

Market History documentation now explicitly states that no-key daily bars for US stocks are available for the last two years, with one dated request per IP address every 30 seconds. Longer history and bulk data require a key and paid bar credits. This may supply a lawful partial cross-check for MSFT/AAPL, but it does not preserve the older full-history/OOS period required by V64. Attempts to open the documented AAPL and MSFT CSV endpoints through the available retrieval interface failed; no data file, row count or hash was obtained.

Documentation: https://getmarkethistory.com/docs/guides/download-historical-price-data

### Timestamped FX candidate

Dukascopy-node documents tick downloads with millisecond timestamps and bid/ask values. This is a candidate for exact US-close matching, but it is an open-source client of publicly available APIs, not independent verification of a completed FX dataset. No FX ticks were retrieved or hashed in this check.

Documentation: https://www.dukascopy-node.app/downloading-tick-data

## Audit evidence reconciliation

The mounted row-exception CSV from the prior evidence bundle was independently inspected.

- CSV rows: 291.
- SHA-256: `2fabcd41bb325c283002a3548d81ba3a64e46ba95482cb8e0a2c8c4b06e61358`.
- VUSA.L: 36 OHLC_RANGE rows.
- VUAG.L: 161 OHLC_RANGE rows, 45 ZERO_VOLUME rows, 49 LOW_VOLUME_LT_1000 rows.
- The 45 zero-volume rows plus 49 low-volume rows account for 94 low/zero-volume observations; overlapping OHLC flags are retained as separate exception rows.
- All 291 records are classified `UNRESOLVED_DATA_REJECTED`.

**Evidence mismatch requiring correction:** the 11:31 machine audit report describes 37 VUSA and 162 VUAG adjusted OHLC exceptions, including one non-finite row per instrument, whereas the attached exception CSV contains 36 VUSA and 161 VUAG OHLC_RANGE rows and no separate non-finite exception records. The CSV and report therefore do not reconcile. Neither count is silently preferred; the audit bundle needs to emit the non-finite rows explicitly and regenerate a single consistent exception register.

The older artifact review recorded two missing XLON sessions (2025-10-24 and 2026-03-06); the later 11:31 machine report recorded four (also 2026-12-18 and 2026-12-21). LSE's VUAG trade recap now independently confirms activity on the latter two dates. The full expected-session reconciliation and original CSV row sets must be rerun to determine exact missing bars for both ETF lines. Do not classify the latter two dates as exchange holidays.

## GitHub connected-app verification

- V64 branch head: `c02c40aa1f8d48279760e91034afea0941081624`, unprotected.
- Latest V64 audit-code workflow: [51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`, completed success; job `reproducible-audit` and all steps completed. The later V64 branch head contains documentation commits, not a rerun of the audit code.
- PR #7 remains open, draft, unmerged; head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.
- PR #7 S3 integration run [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed success.
- PR verification run [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed success.
- Revisioned-store push [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): Ubuntu success, Windows success, macOS cancelled; overall failure.
- Revisioned-store pull request [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): Ubuntu success, Windows success, macOS cancelled; overall failure.
- Previously mentioned retry IDs `161105383797` and `161105379964` return GitHub 404 when fetched as workflow-run IDs and do not appear in the latest branch workflow-run listing. They are not accepted as evidence of queued or completed reruns.
- Main branch protection endpoint returned 403 (integration lacks permission); current main protection cannot be freshly confirmed. V64 branch endpoint reports `protected=false`.
- Dependabot/code-scanning alert endpoints are not exposed by the connected GitHub fetch interface in this run; current alert status remains unverified.

## Remaining blockers

1. Reconcile the row-exception CSV (36/161) with machine report counts (37/162), including non-finite rows.
2. Re-run XLON calendar matching on exact source CSV dates and independently validate all four missing dates.
3. Obtain full independent daily OHLC for VUSA/VUAG; LSE quote/trade recap is not OHLCV history.
4. Obtain full history for MSFT/AAPL; no-key Market History covers only two years and the endpoint retrieval failed here.
5. Obtain timestamp-aligned USD/GBP tick observations for every eligible XNAS close; no FX file was retrieved.
6. Complete independent indicator edge fixtures and production execution-date/fee ledger reconciliation.
7. Complete the three-period OOS, 0.10%/0.25%/0.50% cost and matched buy-and-hold comparison only after data gates pass.
8. Complete successful macOS logs for the current PR #7 revisioned-store matrix.
9. Reverify main protection/security alerts with an authorized GitHub view.
10. Approved read-only Streamlit paper-account export remains outstanding; protected live state was not accessed.

## Trade gate

**NO TRADE — VUSA.L, VUAG.L, MSFT and AAPL all remain DATA REJECTED for decision-making.** No signal or order is authorised. Approved risk settings remain 0.5% per trade, 1% daily loss limit, 20% max position fraction and 5% max drawdown. V24 remains rejected.
