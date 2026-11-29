# SAFETRADE AI — paper-trading starter

A local Streamlit dashboard for a rules-based swing-trading prototype. It is deliberately paper-only: it does not connect to Trading 212 and cannot place real orders.

## Strategy (starter rules)
- Daily candles; 20-day EMA and 50-day EMA trend crossover.
- RSI(14) momentum filter: entry only when RSI is 45–68.
- Exit on bearish crossover, close below 50-day EMA, or RSI below 40.
- ATR(14)-based initial stop estimate, bounded between 3% and 12%.
- Risk budget: 1% of paper equity per position.
- Maximum position allocation: 20% of paper equity.
- Trading lock: 2% daily loss or 5% peak-to-trough drawdown.

These are example rules for testing, not a proven profitable strategy or personal financial advice.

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
- Paper fills assume the observed daily close and omit real spreads, commissions, FX conversion, taxes, liquidity and market impact.
- No guaranteed stop execution, corporate-action handling, order reconciliation or 24/7 hosting.
- A Streamlit button-triggered scan is not a continuously running service.
- A 1% risk budget is a sizing target, not a guarantee that losses will be limited to 1%.
