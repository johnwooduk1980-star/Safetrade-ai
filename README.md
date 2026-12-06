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

## AWS paper-state backup integration (opt-in, not yet deployed)

The S3 backup module is disabled unless `SAFETRADE_S3_BUCKET` is set. It backs up the exact persisted `paper_state.json` after a successful local save, uploads a SHA-256 manifest, and verifies S3 object size/metadata. The restore helper writes only to a new, caller-supplied isolated directory and refuses an existing destination. It never writes to the live `STATE_FILE`.

For Streamlit Community Cloud, configure settings in the app's secret manager, not in Git:
- `SAFETRADE_S3_BUCKET = "safetrade-ai-independant-backups"`
- `SAFETRADE_S3_PREFIX = "safetrade/backups"`
- `AWS_DEFAULT_REGION = "eu-north-1"`
- AWS credentials through the standard boto3 provider chain.

**Credential warning:** Streamlit Community Cloud does not automatically inherit an AWS IAM role from your AWS account. Do not use root credentials or broad administrator credentials. The backup identity needs `s3:PutObject` and `s3:GetObject` on the exact backup object prefix because the current uploader verifies each object with `head_object`. The isolated recovery identity needs `s3:GetObject` on that prefix. Neither identity should have `s3:DeleteObject` or bucket-administration permissions. A short-lived credential broker is preferable for production. Do not enable this integration until the AWS identity and policy are independently reviewed.

This code change alone does not create AWS roles, schedules, retention rules, or perform a live restore. Bucket versioning, public-access blocking, encryption, HTTPS-only policy, retention and a real isolated restore test remain separate AWS setup tasks.
