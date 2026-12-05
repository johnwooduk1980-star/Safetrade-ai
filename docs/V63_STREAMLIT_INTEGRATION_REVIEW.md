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


## Privacy-minimised DEMO diagnostics service

V63 now includes `integrations.demo_diagnostics.collect_demo_diagnostics(client)`. It performs read-only account summary, instrument, position and pending-order reads and returns only endpoint success, record counts, record-shape checks and allowlisted field-presence flags. It does not return ticker values, balances, quantities, account identifiers, raw payloads or exception messages. Exceptions are reduced to their type and produce a manual-review status.

The field-presence list is a diagnostic checklist only; it is not proof that the live DEMO API uses those exact field names or that values have been reconciled correctly. Actual account schema and ticker identity still require an authenticated DEMO response and a separate verified mapping/reconciliation pass. This service is not wired into `app.py`; no dashboard execution or state path is changed.
