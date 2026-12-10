# Live broker readiness review (research-only)

Status: NOT APPROVED FOR LIVE USE. This document is a design and verification gate only. It does not add a broker connector, submit orders, or change the Streamlit deployment.

## Verified Trading 212 API contract (checked 2026-12-07)

- The Public API is documented as beta and is available for Invest and Stocks ISA account types.
- Demo base URL: https://demo.trading212.com/api/v0
- Live base URL: https://live.trading212.com/api/v0
- Requests use HTTP Basic authentication formed from API_KEY:API_SECRET.
- The API supports per-key permission selection and optional IP restrictions; secrets are shown once and must be stored securely.
- Rate limits are per account; responses expose x-ratelimit-limit, x-ratelimit-period, x-ratelimit-remaining, x-ratelimit-reset and x-ratelimit-used.
- Collection endpoints use cursor pagination; follow nextPagePath until null.
- The API documentation says order execution is only in the account's primary currency; multi-currency accounts are not supported by the API.
- The API documentation says sell order quantity is negative.
- The docs are beta and may change. Revalidate the live OpenAPI schema and terms immediately before any integration.

Sources:
- https://docs.trading212.com/api
- https://docs.trading212.com/api/section/authentication
- https://docs.trading212.com/api/section/rate-limiting
- https://helpcentre.trading212.com/hc/en-us/articles/14584770928157-Trading-212-API-key

## Hard architectural boundary

1. Keep the current Streamlit paper broker independent. No live credentials, live base URL, or live execution code in the paper app.
2. Build any future broker adapter as a separate package/service with an explicit environment allowlist. Default and test configuration must resolve to demo only.
3. Live mode must fail closed unless a separately provisioned deployment, independently reviewed configuration, explicit operator enablement, and account-specific limits are all present.
4. Never put API secrets in source, GitHub Actions logs, screenshots, chat, or client-side/browser state. Do not reuse a demo key for live.
5. Read-only credentials should be used for initial account/portfolio/history reconciliation. Order permission must be absent until separately approved.
6. Do not automatically retry an order POST after timeout or uncertain response. First reconcile broker order/history state; otherwise duplicate execution is possible.
7. Persist a unique internal intent ID and durable state transitions before network submission. Treat broker response timeout after submission as UNKNOWN, not FAILED.
8. Emergency stop must disable new entries immediately, preserve read-only reconciliation, and never assume cancelling an order or liquidating a position is safe without verified broker state.

## Required verification matrix (all currently NOT RUN against Trading 212)

### Authentication and environment isolation
- Demo credentials accepted; invalid, revoked, missing and wrong-environment credentials fail closed.
- Verify permission scope is read-only during discovery.
- Confirm no live host can be selected by demo configuration, UI input, environment variable typo or URL override.
- Verify TLS certificate validation, secret redaction and no credential leakage in exceptions/logs.
- Verify IP restrictions and hosting egress-IP compatibility before considering them.

### Order validation (offline contract tests first; demo only afterwards)
- Allowlist instruments and verify broker instrument identifiers.
- Reject zero, negative/NaN/infinite quantity, wrong-side quantity, precision/tick-size violations, unsupported order types, stale quotes, out-of-session requests, insufficient cash and notional above configured cap.
- Check primary-currency-only constraint and reject unsupported multi-currency conversion.
- Validate market/limit/stop/stop-limit fields against the current official OpenAPI schema.
- Verify sell quantity sign convention from current docs and demo behavior.
- Enforce maximum open orders and per-instrument pending-order cap; handle 429 using reset headers.

### Execution lifecycle and reconciliation
- Model INTENT_CREATED -> SUBMITTING -> ACKNOWLEDGED or UNKNOWN -> PARTIALLY_FILLED -> FILLED/CANCEL_PENDING/CANCELLED/REJECTED/EXPIRED.
- Persist broker order ID, client intent ID, timestamps, requested/filled/remaining quantity, average fill price, fees and currency.
- Reconcile account summary, open positions, pending orders, order history and transaction history using complete cursor pagination.
- Detect duplicate submissions, partial fills, out-of-order events, stale snapshots, cancel/replace races and process restart during every transition.
- Never create a second order to resolve an UNKNOWN submission until broker history proves the first intent did not execute.
- Compare broker cash/positions/trades against the internal ledger; block new orders on any unexplained difference.

### Hard risk limits
- Independent pre-trade and post-fill checks; limits enforced outside strategy code.
- Per-order notional cap, per-position cap, total gross exposure cap, daily realised+unrealised loss lock, peak-to-trough drawdown lock, maximum concurrent positions and maximum pending orders.
- Calculate risk using conservative fees, spread, FX where supported, and gap/slippage stress; do not treat stop orders as guaranteed loss caps.
- Durable kill switch survives app restarts and cannot be cleared by ordinary strategy/UI actions.
- On loss of data, broker connectivity, clock integrity, reconciliation, or risk-state persistence: block new orders.

### Emergency shutdown
- Stop new entries first; disable all strategy scheduling and order submission.
- Reconcile open/pending orders; cancel only with verified broker IDs and state.
- Confirm cancellations from broker state; do not assume a successful request means cancellation completed.
- Preserve a separate, audited manual recovery path. Liquidation is a separate explicit decision, never an automatic side effect of kill switch.
- Test kill switch under network timeout, rate limit, process crash, stale UI, partial fill and duplicate event.

## Current project blockers

- No Trading 212 API credentials or permission configuration has been supplied to the engineering environment; no authentication request has been made.
- No demo API integration or broker contract tests have been run.
- No live API integration, order placement or execution reconciliation exists or has been verified.
- No independent durable live risk engine, operator identity control, or emergency shutdown has been verified.
- The current app is a simulated PaperBroker. Its £50 display is not a Trading 212 broker account balance.
- Existing backup/export pull requests remain draft and unmerged; do not deploy them as part of this work.
- Main branch protection and dependency scanning remain separate governance checks.

## Release gates

A future live release requires, in order:
1. Complete offline unit/contract tests using mocked HTTP and fault injection.
2. Complete authenticated demo read-only tests with read-only credentials.
3. Complete demo order lifecycle tests with deliberately tiny simulated amounts and full reconciliation.
4. Independent review of risk engine, durable kill switch, secret handling, dependency/security scan and hosting architecture.
5. Written approval of exact account, instruments, order types, caps, loss limits and operational procedure.
6. Separate live deployment and explicit live enablement. No live key is provisioned by this review.

Until all gates pass, status remains PAPER/RESEARCH ONLY.
