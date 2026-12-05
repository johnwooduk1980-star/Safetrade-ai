# SAFETRADE V50/V51 — Independent Release-Readiness Audit

V50 audit branch: v50-independent-release-readiness
V51 follow-on branch: v51-risk-deploy-hardening
V51 baseline: V50 successful audit commit a546df0cb9471a80f51eb8f8fc96e0f45c33253f
Baseline: V49 commit 347592a7d776bbd8b7a798de34986fcae4432de8
Baseline verification: workflow 47495861198 completed successfully on 5 December 2026.

## Release decision

NOT APPROVED FOR RELEASE OR LIVE TRADING. V49 synthetic engineering verification is a useful baseline, not proof of live-market execution, operational security, or strategy profitability. V50 is audit-only. Do not merge it, connect a live broker, enable live orders, or alter the protected paper account.

## 1. Independent review of V49 evidence

The completed V49 workflow reports 7/7 jobs successful: Ubuntu, Windows and macOS regressions; independent clean-runner recovery/accounting/stop audit; native calendar and FX audit; dashboard 30/90/180-day stress; independent 365-day soak; repeated uncertain-commit and three 32-session races; and dashboard compilation.

Retrieved job logs independently show: 6 independent restart/stop/race tests passed; 3 tests in the 180-day audit passed, including depleted-cash/fee-boundary and eight-loss lock recovery; 1 repeated recovery/race test passed; 10 dashboard integration/uncertainty/recovery tests passed; the 365-day soak passed in 236.850 seconds. Cross-platform logs include 113 PaperBroker sandbox tests, 26 revisioned-store tests and 8 session-adapter tests per platform.

The first V49 365-day attempt failed because the test expected 30 trades while its schedule produced 60. The expected count was corrected on the isolated V49 branch and the corrected run passed. This correction is disclosed. CI proves assertions passed on clean runners; it does not prove all test assumptions, market-data quality, or live execution.

## 2. Accounting and fee reconciliation

Source review: cost_per_side is 0.001 (0.10%). Entry cash debit includes entry notional plus fee; exit proceeds deduct the exit fee; trade P&L is rounded to two decimals in history. Existing tests reconcile five fresh-process round trips, 180-day ledger state, cash, open-position cost, realized P&L and fees.

Remaining limitations: trade-history P&L is rounded while cash retains floating-point precision; tests do not model broker minimum commissions, spread, FX conversion spread, stamp duty, withholding tax, partial fills or broker rejects. This is not broker-reconciled accounting.

## 3. Historical stop-loss gaps

V49 tested synthetic severe gaps. V50 adds documented SPY daily OHLC fixtures for three actual March 2020 sessions. Yahoo Finance historical rows are used for raw Open/High/Low/Close; opening-gap percentages are cross-checked against an independent gap-day summary:

- 9 March 2020: prior close 297.46, open 275.30, gap about -7.45%.
- 12 March 2020: prior close 274.36, open 256.00, gap about -6.69%.
- 16 March 2020: prior close 269.32, open 241.18, gap about -10.45%.

For a pre-existing stop above each open, the daily-bar stop-market model must fill at the worse executable session open, not at the stop or later intraday low.

Sources: https://finance.yahoo.com/quote/SPY/history/?period1=1577836800&period2=1609372800 and https://index.dinsightlab.com/sp500-gap-days/

Limitation: daily bars are not tick/order-book data. These fixtures validate event ordering and gap-open assumptions only; they do not establish actual broker fills, bid/ask execution, intraday path, market impact, or GBP FX translation.

## 4. Security, configuration and state-file protection

Positive controls observed: paper_state.json and .env are in .gitignore; the V49 tree does not contain paper_state.json; .env.example has blank API key/secret values; the app declares paper mode and inspected app/broker source has no Trading 212 order endpoint or HTTP order-post connector. The revisioned store uses an OS file lock, compare-and-swap revision, temporary-file write, file fsync, atomic replacement and POSIX parent-directory fsync. Stale browser writes fail closed.

Release blockers and limitations:

1. V51 restores the owner-confirmed paper configuration to 1% risk per trade and a 2% daily-loss lock. Maximum position allocation remains 20% and maximum drawdown lock remains 5%. The change is isolated to the V51 branch and must pass the new config assertion and full regression workflow. It does not change the protected paper account or enable live trading.
2. .gitignore reduces accidental commits but does not enforce OS permissions, encryption at rest, secure backups, host isolation or deployed-state access control.
3. GitHub returned protected=false for both main and v51-risk-deploy-hardening. The repository rulesets endpoint returned an empty list. Branch protection is therefore confirmed absent on the inspected branches; this is a security blocker, not an unknown setting.
4. V51's new assurance workflow pins checkout and setup-python to the exact action commit SHAs observed in the successful V50 run. Earlier V49/V50 workflows still contain version tags. Dependencies remain ranged rather than locked; V51 adds weekly Dependabot updates and a pip-audit gate, but a successful scan is still required.
5. Windows does not receive the POSIX parent-directory fsync guarantee; atomic replacement is tested, but durability differs by OS.

## 5. Paper-only deployment and monitoring

The repository describes a local, button-triggered Streamlit scanner, not a continuously running service. No production deployment, persistent-host hardening, uptime monitor, alert routing, backup/restore drill or incident-response runbook was evidenced by the reviewed V49 workflow.

Before hosted paper deployment require explicit host/persistent-volume confirmation; state-file permission and secret-store verification; health checks and scan freshness/stale-price/FX-age/failed-commit alerts; a backup/restore drill with revision and ledger reconciliation; a kill switch and recovery procedure; and proof that no live credentials or order endpoint are in the deployed artifact.

## V50 status (baseline)

V50 run 47496560224 completed successfully on commit a546df0cb9471a80f51eb8f8fc96e0f45c33253f. Its recorded 180-day recovery stage (3 tests), repeated uncertain-commit/concurrency test (1), and dashboard integration suite (65) passed; the earlier independent fee/accounting step also passed. V50's 1%/2% mismatch was a release blocker, now addressed only in V51.

## V51 follow-on status

- Paper configuration: restored on V51 branch to 1% risk per trade and 2% daily loss lock. The approved-settings test passed on V51 commit 89bc566476c153b398fe1812325594c4de2d6b3c.
- Deployment: runbook and temporary backup/restore test added. An existing Streamlit Community Cloud app is known at https://safetrade-ai-nz7squiegg5cn35gumjg9u.streamlit.app; prior setup recorded main/app.py. The app's current settings and logs could not be accessed. Streamlit states local file storage is not guaranteed to persist and may be deleted; this app's account store is local paper_state.json. A durable external state store and real cloud backup/restore are therefore release blockers. Private/public sharing, Streamlit secrets, TLS/app settings and monitoring routes remain unverified.
- Branch protection: repository rulesets endpoint returned an empty list; branch protection API returned 403 for this integration. Required branch protection is therefore NOT independently confirmed.
- Dependencies: pip-audit on V51 commit 89bc566476c153b398fe1812325594c4de2d6b3c reported no known vulnerabilities for the resolved requirements set. Weekly Dependabot configuration and immutable SHA-pinned actions were added on the V51 branch. Dependabot configuration is not active on the default branch until this branch is reviewed and merged; requirements remain broad version ranges with no committed lockfile.
- Market data and execution: current implementation uses Yahoo Finance daily OHLC and daily FX closes; it has no bid/ask feed, order-book depth, quote-level timestamp/latency measurement, live broker fills, partial-fill simulation or market-impact model. Daily-bar stop fills are modelling assumptions, not executable broker evidence. Point-in-time FX alignment and stale FX rejection passed 5 conversion tests and 15 FX alignment tests on V51 commit 89bc566476c153b398fe1812325594c4de2d6b3c. Yahoo lists LSE .L as 20-minute delayed; this is not an execution-grade feed.

### External cost and API constraints reviewed

- Trading 212 Invest/Stocks ISA fee schedule currently states 0.15% FX fee, no platform commission/custody fee, 0.5% UK stamp duty on qualifying LSE share purchases (ETFs are exempt), and specified regulatory fees. The bot's generic 0.10% per-side assumption does not accurately represent these instrument/account-specific costs. For US shares converted from GBP, FX cost can apply on conversion; US sale regulatory fees may also apply. Fund ongoing charges and market bid/ask spread are not modelled. These are account/instrument dependent and do not replace an instrument-level cost review: https://helpcentre.trading212.com/hc/en-us/articles/11471996799517-What-are-the-fees-in-the-Invest-ISAs-and-SIPP
- Trading 212's API is documented as beta, restricted to Invest and Stocks ISA, and order execution is limited to the primary account currency: https://docs.trading212.com/api/section/general-information/quickstart
- Trading 212's order-cost screen is an estimate and actual execution costs may differ: https://helpcentre.trading212.com/hc/en-us/articles/37664081239709-How-can-I-see-the-cost-of-a-trade-before-I-place-it
- SAFETRADE does not currently connect to that API; no API keys or live endpoints are added by V51.

## V50 status

| Workstream | Initial finding | Status |
|---|---|---|
| V49 evidence review | 7/7 jobs passed; first soak failure and correction disclosed | Reviewed; assumptions still need challenge |
| Cash, P&L and fees | Existing multi-process tests pass; V50 adds fee-focused checks | In progress |
| Historical market gaps | Three documented SPY sessions added as fixtures | In progress |
| Security/config/state | State file absent from tree; config drift identified | V51 config change pending CI; branch protection still unverified |
| Paper deployment/monitoring | No production deployment or monitoring evidence found | Runbook and local drill added; host-level controls not demonstrated |

## Safety boundary

All V50/V51 tests use temporary directories and synthetic/in-memory paper state. Do not read or write the protected paper_state.json, change the £50 paper account, add broker credentials, connect Trading 212, place orders, or merge to main. A green CI run is not authorization for live trading.