# Trading 212 DEMO integration — V63 foundation

## Scope and safety

This branch contains a read-only Trading 212 DEMO adapter. It has no live host,
order placement, amendment or cancellation method. API credentials are read
only from `TRADING212_DEMO_API_KEY` and `TRADING212_DEMO_API_SECRET`.

## Watchlist identity mapping

The four SAFETRADE Yahoo symbols are identified by security ISIN, expected
instrument type and trading currency. The broker ticker is never constructed
from the Yahoo symbol: it is copied from the authenticated Trading 212
`/equity/metadata/instruments` response.

| SAFETRADE symbol | Security identity (ISIN) | Expected type | Expected instrument currency |
|---|---|---|---|
| VUSA.L | IE00B3XXRP09 | ETF | GBP |
| VUAG.L | IE00BFMXXD54 | ETF | GBP |
| MSFT | US5949181045 | STOCK | USD |
| AAPL | US0378331005 | STOCK | USD |

The Vanguard ISINs are confirmed against Vanguard's official product pages:
VUSA distributing and VUAG accumulating. The metadata endpoint provides the
account-accessible broker ticker, ISIN, name, type and currency code. Each
symbol must have exactly one match on ISIN + type + currency. Missing or
multiple matches stop the mapping. No fuzzy name matching is used.

The live DEMO account's actual broker ticker values are not verified until the
authenticated instrument metadata response is obtained. Example broker IDs in
tests are synthetic fixtures, not claims about actual Trading 212 IDs.

## Broker snapshot validation

- Account summary must contain a three-letter primary currency, cash
  `availableToTrade`, `reservedForOrders`, `inPies`, investments current
  value and total value, all finite and non-negative.
- Position records must contain nested instrument ticker/ISIN/currency,
  quantity, average price, current price and wallet-impact values.
- Position wallet currency must match the account primary currency.
- Unknown broker position tickers and local positions without an explicit
  identity mapping fail closed.
- Cash held inside Pies is not silently merged into the PaperBroker ledger;
  reconciliation is blocked until that separate balance is handled.
- Pending orders always force manual review; they are not netted against shares.

## Uncertain-commit recovery

`OrderIntentJournal` uses the existing revisioned atomic JSON store. A future
order workflow must persist PREPARED before any submission and mark
SUBMISSION_STARTED before sending a request. After a process restart, any
SUBMISSION_STARTED intent is converted to UNCERTAIN.

Recovery compares the intent with pending and historical broker orders using
ticker, side, order type, quantity and a bounded timestamp window. A single
match is recorded as MATCHED_NO_RETRY. Multiple matches, missing matches or
incomplete history require manual review. **No recovery outcome authorizes an
automatic retry.** This is deliberate because Trading 212 order-creation
operations are non-idempotent.

No broker write operation is implemented in V63.

## API limits and sources

The official instrument endpoint refreshes every 10 minutes and is limited to
one request every 50 seconds. Account summary is limited to one request every
5 seconds; positions to one request per second; historical orders to 20
requests per minute. The API uses cursor pagination for historical order data.

- https://docs.trading212.com/api/instruments/instruments
- https://docs.trading212.com/api/accounts/getaccountsummary
- https://docs.trading212.com/api/positions/getpositions
- https://docs.trading212.com/api/historical-events/orders_1
- https://www.vanguard.co.uk/professional/product/etf/equity/9503/IE00B3XXRP09
- https://www.vanguard.co.uk/professional/product/etf/equity/9694/sp-500-ucits

## Tests

Run the V63 integration suite:

```bash
python -m unittest tests.test_trading212_demo tests.test_reconciliation tests.test_instrument_mapping tests.test_broker_snapshot tests.test_order_recovery -v
```

All tests use fake API payloads and temporary local files. They do not connect
to Trading 212 and do not require real credentials.
