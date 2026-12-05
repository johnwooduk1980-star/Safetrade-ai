# Trading 212 DEMO integration — V63 foundation

## Scope of this branch

This branch adds a deliberately read-only adapter for the Trading 212 DEMO
environment. It is a foundation for account discovery and reconciliation,
not an autonomous order executor.

- Host is fixed to `https://demo.trading212.com/api/v0`.
- Credentials are read from `TRADING212_DEMO_API_KEY` and
  `TRADING212_DEMO_API_SECRET`.
- Authentication uses HTTP Basic authentication as documented by Trading 212.
- Available methods: account summary, open positions, pending orders and
  instrument metadata.
- No live host, order placement, order modification or cancellation method is
  present in this branch.

## API constraints to preserve

Trading 212's public API is in beta and currently supports Invest and Stocks
ISA accounts. Orders execute only in the account's primary currency; multi-
currency account support is not available through the API. Sell order
quantities are negative. The API documents per-endpoint rate limits and
non-idempotent order-creation calls. Do not automatically retry a timed-out
order submission: first reconcile pending and historical orders.

## Local tests

Run:

```bash
python -m unittest tests.test_trading212_demo -v
```

The tests use a fake HTTP opener. They do not connect to Trading 212 and do not
require credentials.

## Next gates

1. Validate DEMO credentials with read-only account summary and position calls.
2. Map Trading 212 instrument identifiers to the existing SAFETRADE watchlist;
   do not assume Yahoo Finance symbols are broker tickers.
3. Build a read-only account reconciliation view and compare broker state with
   the revisioned local ledger.
4. Add order-intent persistence and uncertain-commit recovery before any
   order-creation method is considered.
5. Keep LIVE integration absent until separate explicit approval and a formal
   release-readiness review.
