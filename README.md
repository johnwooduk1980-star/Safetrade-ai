# SAFETRADE AI — paper-trading starter

A Streamlit dashboard for a rules-based swing-trading prototype. It is deliberately paper-only: it does not connect to Trading 212 and cannot place real orders.

## Strategy (current code configuration)

- Daily candles with a 20-day fast EMA, 50-day slow EMA and 200-day trend EMA.
- Entry requires bullish EMA alignment, price above a rising 200-day EMA, RSI(14) between 45 and 68, and ADX(14) at least 20.
- Exit conditions include fast EMA below slow EMA, close below fast EMA, or RSI below 45.
- Initial stop distance is based on 2 x ATR, bounded between 3% and 15%; trailing stop uses 3 x ATR.
- Risk budget: **0.5% of paper equity per position**.
- Maximum position allocation: 20% of paper equity.
- Trading lock: **1% daily loss** or 5% peak-to-trough drawdown.
- Estimated transaction cost: 0.1% per side in the paper execution model.

These are test parameters, not a proven profitable strategy. A risk budget is a sizing target, not a guarantee that losses will be limited to that percentage.

## Run locally (Windows / macOS / Linux)

1. Install Python 3.10 or newer.
2. Extract the ZIP and open a terminal in this folder.
3. Create an environment:
   - Windows: `py -m venv .venv` then `.venv\\Scripts\\activate`
   - macOS/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
4. Install: `pip install -r requirements.txt`
5. Launch: `streamlit run app.py`
6. Open the local URL Streamlit prints (usually `http://localhost:8501`).

On Android, the simplest route is to run this on a hosted Python service or a computer; this ZIP alone does not install a background bot on your phone.

## Safe test procedure

1. Keep it paper-only.
2. Check ticker symbols and market-data quality.
3. Run historical backtests across several instruments and market conditions.
4. Forward-test for at least 8–12 weeks; record signals, simulated fills, fees, spreads, slippage, missed fills and drawdown.
5. Compare against a simple buy-and-hold benchmark.
6. Do not use real money unless you understand the results and explicitly decide to proceed.

## Trading 212 connection — future phase

Trading 212 documents a Public API in beta, with separate Demo and Live environments. API keys are environment-specific. Demo base URL: `https://demo.trading212.com/api/v0`; Live base URL: `https://live.trading212.com/api/v0`. The API is for Invest and Stocks ISA accounts. See:
- https://docs.trading212.com/api
- https://helpcentre.trading212.com/hc/en-us/articles/14584770928157-Trading-212-API-key

Before connecting, verify current API permissions, endpoints, order rules, rate limits and terms. Generate a DEMO key first and grant the minimum permissions required. Store credentials in environment variables or a secrets manager; never paste them into chat or commit them to Git.

**Live trading is intentionally not implemented.** A separate live connector should require a fresh explicit enablement, use separate live credentials, enforce a hard notional cap, validate order quantities and prices, check open orders/positions before submitting, and have a kill switch. Never reuse demo credentials for live.

## Prototype limitations

- Yahoo Finance data is for research and may be delayed, adjusted or incomplete. The prototype converts common USD/EUR/CAD/AUD quotes to GBP using Yahoo FX symbols; verify FX data and quote-currency metadata before relying on simulated accounting.
- Paper fills are simulated and do not reproduce real spreads, liquidity, market impact, taxes or guaranteed stop execution.
- Corporate-action handling, exchange-calendar completeness, robust live order reconciliation and 24/7 hosting are not guaranteed.
- A Streamlit button-triggered scan is not a continuously running service.

## AWS paper-state backup integration (draft, fail-closed)

The S3 backup code remains opt-in and is **not production-enabled**. It now requires a detached P-256 ECDSA/SHA-256 signature for every backup manifest. Restore verifies the exact manifest bytes against a trusted public key before parsing the manifest, fetching the data object, or creating the isolated restore directory. A checksum match alone is not accepted as proof of authenticity.

The backup writer accepts an injected signer callback and independently trusted public-key map. The Streamlit application does not currently have an independently administered signing broker configured and does not pass a signer into `backup_state_file`. Therefore, if `SAFETRADE_S3_BUCKET` is set today, the cloud backup fails closed with a clear error while the local paper-state save remains successful. **Do not configure a bucket expecting a successful remote backup until the signing broker and trust-key provisioning have been independently implemented and reviewed.**

Restore requires an independently provisioned `trusted_public_keys` mapping. It rejects missing signatures, unknown/revoked key IDs, malformed envelopes, modified manifest bytes, invalid object keys, and checksum/size mismatches. The detached signature object is stored at the manifest key plus `.sig.json`. The private signing key must never be stored in the repository, Streamlit secrets, backup bucket, or paper-state file.

Preferred future architecture: an authenticated short-lived credential broker backed by an independently protected signing service/KMS. Retain current Streamlit secret compatibility during any migration; do not silently remove it. No AWS credentials, broker, KMS key, IAM identity, bucket policy, versioning, Object Lock, lifecycle rule, public-access block, TLS-only policy, audit logging or real restore has been configured or verified.

All tests use temporary signing keys, fake S3 and isolated temporary directories. No live paper-state file is used by the tests. This code does not enable live trading, production deployment or a real paper-account export.
