from __future__ import annotations



from datetime import date

import pandas as pd
import streamlit as st

from integrations.demo_diagnostics import collect_demo_diagnostics
from integrations.trading212_demo import Trading212DemoClient

from research.revisioned_json_store import (
    ConcurrentStateUpdate,
    RevisionedJsonStore,
)
from research.scan_idempotency import has_processed_candle, mark_candle_processed
from research.streamlit_state_adapter import (
    load_session_state,
    save_session_state,
)

from bot import (
    CONFIG,
    DEFAULT_WATCHLIST,
    PaperBroker,
    STATE_FILE,
    load_prices,
    make_signal,
    price_in_gbp,
    run_backtest,
)

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="SAFETRADE AI V7",
    page_icon="📈",
    layout="wide",
)

st.title("📈 SAFETRADE AI — Version 7")

st.caption(
    "Balanced growth | rising 200-day trend | stricter exits | Paper trading only"
)

st.warning(
    "PAPER MODE ONLY — No live orders can be placed. The paper account "
    "remains simulated. A separate Trading 212 DEMO diagnostics panel is "
    "read-only and never changes paper balances, positions or trades."
)

# --------------------------------------------------
# LOAD EXISTING PAPER ACCOUNT
# --------------------------------------------------

state_store = RevisionedJsonStore(STATE_FILE)
state_defaults = {
    "starting_cash": 50.0,
    "cash": 50.0,
    "positions": {},
    "trades": [],
    "watchlist": DEFAULT_WATCHLIST,
    "day_start_equity": 50.0,
    "day": str(date.today()),
    "peak_equity": 50.0,
    "locked": False,
    "last_scan": [],
    "last_scan_date": "Not scanned yet",
    "processed_candles": {},
}
state = load_session_state(state_store, st.session_state, state_defaults)


def persist_state(snapshot):
    """Save only against the revision loaded by this browser session."""
    try:
        save_session_state(state_store, st.session_state, snapshot)
    except ConcurrentStateUpdate:
        st.error(
            "Paper account changed in another session while this action was "
            "running. This update was NOT saved. Refresh the dashboard, review "
            "the latest account, and decide whether to run the action again."
        )
        st.stop()
    except Exception as exc:
        st.error(f"Paper account save failed; no retry was attempted: {exc}")
        st.stop()


broker = PaperBroker(state)

# --------------------------------------------------
# SIDEBAR SETTINGS
# --------------------------------------------------

st.sidebar.header("Paper account controls")

capital = st.sidebar.number_input(
    "Starting paper balance (£)",
    min_value=10.0,
    value=float(state.get("starting_cash", 50.0)),
    step=5.0,
)

watchlist_text = st.sidebar.text_area(
    "Yahoo Finance tickers (one per line)",
    "\n".join(state.get("watchlist", DEFAULT_WATCHLIST)),
    height=120,
)

watchlist = list(dict.fromkeys(
    ticker.strip().upper()
    for ticker in watchlist_text.splitlines()
    if ticker.strip()
))

if st.sidebar.button("Save settings"):

    state["starting_cash"] = float(capital)
    state["watchlist"] = watchlist or DEFAULT_WATCHLIST

    if not state.get("positions") and not state.get("trades"):
        state["cash"] = float(capital)
        broker.cash = float(capital)

    persist_state(state)
    st.sidebar.success("Settings saved.")

# Do not reset an account that already has positions or trades.
if (
    state.get("starting_cash") != float(capital)
    and not state.get("positions")
    and not state.get("trades")
):
    state["starting_cash"] = float(capital)
    state["cash"] = float(capital)
    broker.cash = float(capital)
    persist_state(state)

# --------------------------------------------------
# ACCOUNT OVERVIEW
# --------------------------------------------------

st.subheader("Paper account overview")

equity_available = True
try:
    equity = broker.equity()
except Exception as exc:
    equity_available = False
    equity = None
    st.error(f"Paper account valuation unavailable: {exc}")

cols = st.columns(4)

cols[0].metric(
    "Paper account value",
    f"£{equity:,.2f}" if equity_available else "Unavailable",
)

cols[1].metric(
    "Cash available",
    f"£{broker.cash:,.2f}",
)

cols[2].metric(
    "Open positions",
    str(len(broker.positions)),
)

cols[3].metric(
    "Closed trades",
    str(len(state.get("trades", []))),
)

if state.get("locked"):
    st.error(
        "Risk lock is active. New paper entries are blocked "
        "until the lock resets or the state is reviewed."
    )

# --------------------------------------------------
# TRADING 212 DEMO — READ-ONLY DIAGNOSTICS
# --------------------------------------------------

st.subheader("Trading 212 DEMO diagnostics")
st.caption(
    "Separate DEMO connection. Manual refresh only. This panel reads broker "
    "metadata and account snapshots for validation; it cannot place orders "
    "or change the simulated paper account."
)

try:
    demo_api_key = st.secrets.get("TRADING212_DEMO_API_KEY", "")
    demo_api_secret = st.secrets.get("TRADING212_DEMO_API_SECRET", "")
except Exception:
    demo_api_key = ""
    demo_api_secret = ""

if st.button("Run Trading 212 DEMO diagnostics", key="run_t212_demo_diagnostics"):
    if not demo_api_key or not demo_api_secret:
        st.warning(
            "DEMO credentials are not configured. Add TRADING212_DEMO_API_KEY "
            "and TRADING212_DEMO_API_SECRET in Streamlit App settings → Secrets, "
            "then rerun this manual check."
        )
    else:
        with st.spinner("Reading Trading 212 DEMO data (read-only)..."):
            try:
                demo_client = Trading212DemoClient(
                    api_key=demo_api_key,
                    api_secret=demo_api_secret,
                )
                # Pass the current paper snapshot by reference for comparison only.
                # The diagnostics service never mutates or persists this state.
                demo_report = collect_demo_diagnostics(
                    demo_client, local_state=state
                )
                st.session_state["t212_demo_diagnostics_report"] = demo_report
            except Exception:
                # Do not display exception text: it may contain private response data.
                st.session_state["t212_demo_diagnostics_report"] = {
                    "environment": "DEMO",
                    "read_only": True,
                    "paper_broker_mutated": False,
                    "status": "UNAVAILABLE_MANUAL_REVIEW",
                    "error_type": "UnexpectedClientError",
                    "checks": {},
                }

if "t212_demo_diagnostics_report" in st.session_state:
    demo_report = st.session_state["t212_demo_diagnostics_report"]
    st.write(f"DEMO diagnostics status: **{demo_report.get('status', 'Unknown')}**")
    st.json(demo_report)
    st.caption(
        "Paper-vs-DEMO reconciliation is a read-only comparison between separate "
        "ledgers. Differences do not alter either account and require manual review. "
        "A successful schema check is not permission to trade."
    )

# --------------------------------------------------
# MARKET SCANNER
# --------------------------------------------------

st.subheader("Market scanner")

st.write(
    "The scanner uses the latest available daily candle. "
    "It only runs when you press the scan button."
)

if st.button(
    "▶ Scan watchlist now",
    type="primary",
    use_container_width=True,
    disabled=not equity_available,
):

    scan_rows = []

    for ticker in watchlist:

        try:
            prices = load_prices(ticker)
            candle_date = pd.Timestamp(prices.index[-1]).date().isoformat()
            if has_processed_candle(state, ticker, candle_date):
                scan_rows.append({
                    "Ticker": ticker,
                    "Latest price (£)": "—",
                    "Signal": "Already processed",
                    "Trend": "—",
                    "RSI": "—",
                    "ADX": "—",
                    "ATR": "—",
                    "Initial stop distance": "—",
                    "Action": f"Skipped — {candle_date} candle already processed",
                })
                continue

            signal = make_signal(prices)

            last_quote = float(prices["Close"].iloc[-1])
            last_gbp = price_in_gbp(ticker, last_quote, asset_timestamp=prices.index[-1])

            action = "No action"

            if ticker in broker.positions:

                new_stop = broker.update_trailing_stop(
                    ticker,
                    last_gbp,
                    signal["atr_pct"],
                )

                held = broker.positions[ticker]

                if last_gbp <= float(held["stop"]):

                    sold = broker.sell(
                        ticker,
                        last_gbp,
                        "Trailing/initial stop reached",
                    )

                    action = (
                        "Paper sell — stop reached"
                        if sold
                        else "Paper sell rejected — position unchanged"
                    )

                elif signal["signal"] == "SELL":

                    sold = broker.sell(
                        ticker,
                        last_gbp,
                        signal["reason"],
                    )

                    action = (
                        "Paper sell — strategy exit"
                        if sold
                        else "Paper sell rejected — position unchanged"
                    )

                else:

                    action = (
                        f"Holding; stop £{new_stop:,.2f}"
                        if new_stop
                        else "Holding"
                    )

            elif signal["signal"] == "BUY":

                opened = broker.buy(
                    ticker,
                    last_gbp,
                    signal["stop_pct"],
                )

                action = (
                    "Paper buy opened"
                    if opened
                    else "Buy blocked by risk/cash limits"
                )

            # Persist the per-ticker candle key in the same account snapshot
            # as its simulated trade mutations. A crash before commit leaves
            # neither the trade nor the key durable; a crash after commit
            # prevents replay of the same completed candle.
            mark_candle_processed(state, ticker, candle_date)

            scan_rows.append({
                "Ticker": ticker,
                "Latest price (£)": round(last_gbp, 2),
                "Signal": signal["signal"],
                "Trend": signal["trend"],
                "RSI": round(signal["rsi"], 1),
                "ADX": round(signal["adx"], 1),
                "ATR": f"{signal['atr_pct'] * 100:.2f}%",
                "Initial stop distance": (
                    f"{signal['stop_pct'] * 100:.1f}%"
                ),
                "Action": action,
                "Reason": signal["reason"],
            })

        except Exception as exc:

            scan_rows.append({
                "Ticker": ticker,
                "Latest price (£)": "—",
                "Signal": "ERROR",
                "Trend": "—",
                "RSI": "—",
                "ADX": "—",
                "ATR": "—",
                "Initial stop distance": "—",
                "Action": "Not traded",
                "Reason": str(exc)[:180],
            })

    state["cash"] = broker.cash
    state["watchlist"] = watchlist
    state["last_scan"] = scan_rows

    state["last_scan_date"] = str(
        pd.Timestamp.now(tz="Europe/London").strftime(
            "%d %b %Y, %H:%M"
        )
    )

    persist_state(state)
    st.rerun()

st.caption(
    f"Last scan: {state.get('last_scan_date', 'Not scanned yet')}"
)

if state.get("last_scan"):

    st.dataframe(
        pd.DataFrame(state["last_scan"]),
        use_container_width=True,
        hide_index=True,
    )

else:

    st.info(
        "No scan has been run yet. Press Scan watchlist now to begin."
    )

# --------------------------------------------------
# OPEN PAPER POSITIONS
# --------------------------------------------------

st.subheader("Open paper positions")

if broker.positions:

    position_rows = []

    for ticker, position in broker.positions.items():

        try:
            latest = float(
                load_prices(ticker)["Close"].iloc[-1]
            )

            current_gbp = price_in_gbp(ticker, latest)

            market_value = (
                float(position["quantity"]) * current_gbp
            )

            position_rows.append({
                "Ticker": ticker,
                "Quantity": round(
                    float(position["quantity"]), 6
                ),
                "Entry (£)": round(
                    float(position["entry"]), 2
                ),
                "Latest (£)": round(current_gbp, 2),
                "Market value (£)": round(market_value, 2),
                "Unrealised P/L (£)": round(
                    market_value - float(position["cost"]), 2
                ),
                "Stop (£)": round(
                    float(position["stop"]), 2
                ),
                "High water (£)": round(
                    float(position.get(
                        "high_water",
                        position["entry"],
                    )), 2
                ),
            })

        except Exception as exc:

            position_rows.append({
                "Ticker": ticker,
                "Status": (
                    f"Price unavailable: {str(exc)[:100]}"
                ),
            })

    st.dataframe(
        pd.DataFrame(position_rows),
        use_container_width=True,
        hide_index=True,
    )

else:

    st.write("No open paper positions.")

# --------------------------------------------------
# CLOSED PAPER TRADES
# --------------------------------------------------

st.subheader("Closed paper trades")

trades = state.get("trades", [])

if trades:

    st.dataframe(
        pd.DataFrame(trades[::-1]),
        use_container_width=True,
        hide_index=True,
    )

else:

    st.write("No closed paper trades yet.")

# --------------------------------------------------
# V7 PROFITABILITY TESTING
# --------------------------------------------------

st.subheader("V7 historical profitability testing")

st.write(
    "Test the strategy using five years of historical daily prices. "
    "The test includes estimated transaction costs."
)

backtest_ticker = st.selectbox(
    "Instrument to backtest",
    watchlist or DEFAULT_WATCHLIST,
)

st.caption(
    "The test requires at least 260 valid daily candles. "
    "The first 70% is used for training and the final 30% "
    "for out-of-sample testing."
)

if st.button("Run V7 5-year profitability test"):

    try:

        with st.spinner(
            "Downloading history and testing the strategy..."
        ):

            history = load_prices(
                backtest_ticker,
                period="5y",
            )

            result = run_backtest(history)

        # FULL PERIOD
        st.markdown("### Full-period results")

        a, b, c = st.columns(3)

        a.metric(
            "Strategy return",
            f"{result['return_pct']:.1f}%",
        )

        b.metric(
            "Buy and hold return",
            f"{result['buy_hold_pct']:.1f}%",
        )

        c.metric(
            "Maximum drawdown",
            f"{result['max_drawdown_pct']:.1f}%",
        )

        # TRAINING PERIOD
        st.markdown("### Training period — first 70%")

        a, b, c, d = st.columns(4)

        a.metric(
            "Strategy return",
            f"{result['train_return_pct']:.1f}%",
        )

        b.metric(
            "Buy and hold",
            f"{result['train_buy_hold_pct']:.1f}%",
        )

        c.metric(
            "Maximum drawdown",
            f"{result['train_max_drawdown_pct']:.1f}%",
        )

        d.metric(
            "Closed trades",
            result["train_stats"]["trade_count"],
        )

        a, b = st.columns(2)

        a.metric(
            "Win rate",
            f"{result['train_stats']['win_rate_pct']:.1f}%",
        )

        pf = result["train_stats"]["profit_factor"]

        b.metric(
            "Profit factor",
            "∞" if pf == float("inf") else f"{pf:.2f}",
        )

        # OUT OF SAMPLE
        st.markdown(
            "### Out-of-sample testing — final 30%"
        )

        a, b, c, d = st.columns(4)

        a.metric(
            "Strategy return",
            f"{result['test_return_pct']:.1f}%",
        )

        b.metric(
            "Buy and hold",
            f"{result['test_buy_hold_pct']:.1f}%",
        )

        c.metric(
            "Maximum drawdown",
            f"{result['test_max_drawdown_pct']:.1f}%",
        )

        d.metric(
            "Closed trades",
            result["test_stats"]["trade_count"],
        )

        oos = result["test_stats"]
        pf = oos["profit_factor"]

        a, b = st.columns(2)

        a.metric(
            "Out-of-sample win rate",
            f"{oos['win_rate_pct']:.1f}%",
        )

        b.metric(
            "Out-of-sample profit factor",
            "∞" if pf == float("inf") else f"{pf:.2f}",
        )

        # PROFITABILITY GATE
        st.markdown("### V7 profitability research gate")

        train = result["train_stats"]
        passed = (
            result["train_return_pct"] > 0
            and train["profit_factor"] > 1.0
            and result["test_return_pct"] > 0
            and pf > 1.20
            and oos["trade_count"] >= 20
            and abs(result["test_max_drawdown_pct"]) <= 5.0
        )

        if passed:

            st.success(
                "Historical research gate passed. "
                "This does not approve live trading."
            )

        else:

            st.warning(
                "Research gate NOT passed. "
                "Keep SAFETRADE AI paper-only."
            )

        st.caption(
            "Requirements: positive training return and training profit factor above 1.00; "
            "positive out-of-sample return and out-of-sample profit factor above 1.20, "
            "at least 20 out-of-sample closed trades and maximum drawdown no worse than 5%. "
            "Historical performance cannot guarantee future profits."
        )

        # EQUITY CURVE
        st.markdown("### Historical equity curve")

        st.line_chart(
            result["equity_curve"],
            use_container_width=True,
        )

        st.caption(
            f"Training ends {result['train_end_date']}; "
            f"out-of-sample testing starts {result['test_start_date']}. "
            "Each period is simulated independently from £10,000."
        )

    except Exception as exc:

        st.error(
            f"Backtest could not run: {exc}"
        )

# --------------------------------------------------
# V7 RISK SETTINGS
# --------------------------------------------------

with st.expander("V7 strategy and risk settings"):

    st.json(CONFIG)

    st.markdown(
        """
        **Strategy rules**

        - Bullish 20/50/200 EMA alignment
        - 200-day EMA must be rising over the prior 20 sessions
        - ADX trend-strength filter: minimum 20
        - RSI entry range: 45–68
        - Exit RSI below 45
        - Exit when EMA 20 falls below EMA 50
        - Exit when price closes below EMA 20
        - Initial stop: 2.0 × ATR
        - Trailing stop: 3 × ATR

        **Risk controls**

        - Risk per trade: 0.5%
        - Maximum position allocation: 20%
        - Daily loss limit: 1%
        - Maximum account drawdown: 5%
        - Estimated transaction cost: 0.1% per side
        - ADX filter is a testable research rule, not proof of an edge
        """
    )

# --------------------------------------------------
# DISCLAIMER
# --------------------------------------------------

st.divider()

st.caption(
    "SAFETRADE AI V7 is an experimental paper-trading tool. "
    "The separate Trading 212 DEMO panel is read-only; no live orders are executed. "
    "Market data may be delayed or unavailable. "
    "Backtests do not guarantee future profitability."
)

