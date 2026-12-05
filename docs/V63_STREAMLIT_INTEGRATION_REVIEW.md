# V63 dashboard integration review

## Findings

The current Streamlit entry point (app.py) constructs one PaperBroker(state) and routes scanner BUY/SELL decisions only through broker.buy() and broker.sell(). Paper account state is loaded and persisted through the existing revisioned JSON state adapter. The app has no Trading 212 client import, API credentials lookup, broker order submission, or account snapshot reconciliation call.

## Integration boundary retained

The Trading 212 DEMO adapter and reconciliation modules remain separate from the Streamlit PaperBroker execution path. No changes were made to the PaperBroker, strategy signals, position sizing, stops, cash accounting, risk locks, scan idempotency or paper-state persistence.

This is deliberate: the Trading 212 DEMO connection is a read-only observation/reconciliation surface, not a replacement execution broker. Broker cash and positions must never be copied into the simulated PaperBroker ledger. Pending orders must remain visible as reconciliation exceptions.

## Safe next dashboard step

Once the user configures TRADING212_DEMO_API_KEY and TRADING212_DEMO_API_SECRET in the hosted app's secret manager, a separately labelled, user-triggered DEMO diagnostics panel can read account summary, instruments, positions and pending orders. It should:
- be explicitly labelled DEMO / READ ONLY;
- use a manual refresh button and respect the API rate limit;
- show mapping and field-validation failures without guessing;
- never mutate PaperBroker state or trigger simulated orders;
- never print credentials or raw private account payloads;
- avoid automatic retries after HTTP 429 or uncertain transport failures.

No account-specific verification can be claimed until the configured secrets produce successful authenticated DEMO responses.
