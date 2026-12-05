from __future__ import annotations

# Research-only transaction boundary: watchlist scans roll back to their
# pre-scan snapshot if the single revisioned account commit fails.



from datetime import date

import pandas as pd
import streamlit as st

from research.revisioned_json_store import (
    CommitOutcomeUnknown,
    ConcurrentStateUpdate,
    RevisionedJsonStore,
)
from research.scan_idempotency import has_processed_candle, mark_candle_processed
from research.dashboard_execution import process_dashboard_session
from research.dashboard_scan_commit import (
    capture_dashboard_scan_state,
    commit_dashboard_scan,
    dashboard_scan_guard,
    rollback_dashboard_scan,
)
from research.streamlit_state_adapter import (
    SessionRevisionAcknowledgementUnknown,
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
    latest_session_ohlc_in_gbp,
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
    "PAPER MODE ONLY — This application cannot access Trading 212 "
    "or place real orders. All balances, positions and trades are simulated."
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
    except CommitOutcomeUnknown as exc:
        st.error(
            "PAPER SAVE OUTCOME UNCERTAIN: the state file was replaced, but "
            "the final durability confirmation failed. The scan may already "
            "be committed. Do NOT repeat the scan yet. Refresh the dashboard "
            "to reload the latest account revision and check the trade history "
            f"before taking any further action. Details: {exc}"
        )
        st.stop()
    except SessionRevisionAcknowledgementUnknown as exc:
        st.error(
            "PAPER SAVE OUTCOME UNCERTAIN: the account revision was committed "
            "to disk, but this browser session could not record the new revision. "
            "Do NOT repeat the scan. Refresh the dashboard to reload the latest "
            "account and inspect the trade history before taking further action. "
            f"Details: {exc}"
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
# MARKET SCANNER
# --------------------------------------------------

st.subheader("Market scanner")

st.write(
    "Signals use the prior completed daily candle; paper entries and exits use "
    "the current completed session open, with OHLC stop checks. "
    "The scanner only runs when you press the scan button."
)

if st.button(
    "▶ Scan watchlist now",
    type="primary",
    use_container_width=True,
    disabled=not equity_available,
):

    scan_snapshot = capture_dashboard_scan_state(state, broker)
    scan_rows = []

    with dashboard_scan_guard(state, broker, scan_snapshot):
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

                # Signals are calculated strictly through the candle before the
                # session being processed. Current-session close is never used
                # to generate a same-session fill.
                prior_prices = prices.iloc[:-1]
                if len(prior_prices) < CONFIG["trend_ema"] + 10:
                    raise ValueError("Not enough prior completed candles for a next-open signal.")
                signal = make_signal(prior_prices)
                session_gbp = latest_session_ohlc_in_gbp(ticker, prices)
                result = process_dashboard_session(
                    broker, state, ticker, candle_date, session_gbp, signal
                )

                scan_rows.append({
                    "Ticker": ticker,
                    "Latest price (£)": round(result["price_gbp"], 2),
                    "Signal": result["signal"],
                    "Trend": signal["trend"],
                    "RSI": round(signal["rsi"], 1),
                    "ADX": round(signal["adx"], 1),
                    "ATR": f"{signal['atr_pct'] * 100:.2f}%",
                    "Initial stop distance": f"{signal['stop_pct'] * 100:.1f}%",
                    "Action": result["action"],
                    "Reason": result["reason"],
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

                # A watchlist scan is one account transaction. Do not persist
                # successful earlier tickers if any later ticker fails.
                rollback_dashboard_scan(state, broker, scan_snapshot)
                st.error(
                    f"Scan aborted at {ticker}; all changes from this scan were "
                    f"rolled back. No partial scan was saved: {str(exc)[:180]}"
                )
                st.stop()

    scan_timestamp = str(
        pd.Timestamp.now(tz="Europe/London").strftime(
            "%d %b %Y, %H:%M"
        )
    )
    commit_dashboard_scan(
        state, broker, scan_rows, watchlist, scan_timestamp, persist_state,
        before_snapshot=scan_snapshot,
    )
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

        - Risk per trade: 1.0%
        - Maximum position allocation: 20%
        - Daily loss limit: 2.0%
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
    "It does not connect to Trading 212 or execute real orders. "
    "Market data may be delayed or unavailable. "
    "Backtests do not guarantee future profitability."
)

