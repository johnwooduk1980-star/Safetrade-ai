# SAFETRADE AI — paper trading and broker-integration foundation

SAFETRADE AI is an experimental Streamlit trading research project. The
existing strategy and PaperBroker remain the research baseline. The
`v63-trading212-demo-foundation` branch adds a separate, read-only Trading 212
DEMO adapter; it does not place orders.

## Current research configuration

The V62 baseline currently uses:
- Daily market candles and 20/50/200 EMA trend alignment.
- RSI(14) entry range 45–68 and ADX(14) minimum 20.
- ATR-based initial stop estimate, bounded between 3% and 15%.
- Risk budget: 0.5% of paper equity per position.
- Maximum position allocation: 20% of paper equity.
- Daily loss lock: 1%; peak-to-trough drawdown lock: 5%.
- Estimated transaction cost: 0.1% per side.

These are research parameters, not a proven profitable strategy or a promise
that losses will be limited to the risk budget.

## Run locally

1. Install Python 3.10 or newer.
2. Create and activate a virtual environment.
3. Install: `pip install -r requirements.txt`.
4. Launch: `streamlit run app.py`.

## Trading 212 DEMO integration

The V63 branch contains a read-only client pinned to
`https://demo.trading212.com/api/v0`, explicit ISIN-based watchlist mapping,
strict account/position normalization, and read-only reconciliation. The
client can also retrieve historical order pages for recovery checks. It has
no order placement, cancellation or live-environment methods.

The four Yahoo symbols are identified by ISIN/type/currency, then mapped to
the exact broker ticker returned by the authenticated instrument list:
VUSA.L (IE00B3XXRP09), VUAG.L (IE00BFMXXD54), MSFT (US5949181045), and
AAPL (US0378331005). Missing or ambiguous matches stop the integration;
broker ticker suffixes are never guessed. The live DEMO account's actual
broker ticker values remain unverified until its instrument list is retrieved.

Credentials are read only from deployment secrets:
- `TRADING212_DEMO_API_KEY`
- `TRADING212_DEMO_API_SECRET`

Never paste API credentials into chat, source code, logs or Git. Do not use
LIVE credentials in this adapter.

Run the offline V63 integration and recovery suite with:

```bash
python -m unittest tests.test_trading212_demo tests.test_reconciliation tests.test_instrument_mapping tests.test_broker_snapshot tests.test_order_recovery -v
```

The tests use fake HTTP payloads and temporary local files; they do not contact
Trading 212 and do not require credentials.

## API constraints

Trading 212's Public API is in beta and currently supports Invest and Stocks
ISA accounts. Orders are executed only in the account's primary currency;
multi-currency accounts are not supported by the API. Sell quantities are
negative. The API documents endpoint-specific rate limits. Its order-creation
endpoints are not idempotent, so an uncertain submission must be reconciled
before any retry.

Official reference: https://docs.trading212.com/api

## Release gates

1. Validate DEMO credentials using read-only requests.
2. Map the existing Yahoo Finance symbols to exact Trading 212 instrument IDs.
3. Reconcile broker balances, positions, pending orders and fills with the
   revisioned local ledger.
4. Design durable order intents and uncertain-commit recovery.
5. Complete end-to-end DEMO tests before considering any order-writing code.
6. Keep LIVE execution disabled until a separate, explicit approval and
   independent release-readiness review.

## Known limitations

- Yahoo Finance data may be delayed, adjusted or incomplete.
- Research fills cannot reproduce actual spreads, slippage, FX, liquidity,
  taxes or market impact perfectly.
- Paper results do not guarantee future performance.
- A Streamlit dashboard alone is not a continuously running execution service.
