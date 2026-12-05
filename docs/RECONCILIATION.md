# Read-only account reconciliation

The V63 reconciliation module compares a normalized broker snapshot with the
local paper-ledger snapshot. It never mutates either snapshot and has no order
placement, amendment, cancellation or persistence capability.

## Canonical input contract

The raw Trading 212 response is deliberately not guessed or silently mapped.
An integration layer must explicitly normalize broker positions to objects
with `ticker` and `quantity`, and supply broker cash in the broker account's
primary currency. The caller must also supply the currency code. Local paper
positions are read from `state["positions"]`; local cash from `state["cash"]`.

## Review rules

- Missing/extra tickers or quantity differences beyond tolerance require review.
- Cash is compared only when broker and local currency codes match.
- Any pending broker order requires review; it is not netted against positions.
- Invalid, duplicate, non-finite, boolean or negative position quantities fail
  closed.
- The result always sets `safe_to_auto_trade` to false. A match is not an
  authorization to place orders.

## Test

```bash
python -m unittest tests.test_reconciliation -v
```
