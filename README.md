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

The V63 branch contains `integrations/trading212_demo.py`, a read-only client
pinned to `https://demo.trading212.com/api/v0`. It can retrieve the account
summary, open positions, pending orders and instrument metadata. It has no
order placement, cancellation or live-environment methods.

Credentials are read only from deployment secrets:
- `TRADING212_DEMO_API_KEY`
- `TRADING212_DEMO_API_SECRET`

Never paste API credentials into chat, source code, logs or Git. Do not use
LIVE credentials in this adapter.

Run its offline unit tests with:

```bash
python -m unittest tests.test_trading212_demo -v
```

The tests use a fake HTTP transport and do not contact Trading 212.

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
