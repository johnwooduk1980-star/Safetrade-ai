from __future__ import annotations



import pandas as pd
import streamlit as st

from bot import (
    CONFIG,
    DEFAULT_WATCHLIST,
    PaperBroker,
    load_prices,
    load_state,
    make_signal,
    price_in_gbp,
    run_backtest,
    save_state,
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
# --------------------------------------------------

# TRADING 212 DEMO — READ ONLY

# --------------------------------------------------
st.subheader("Trading 212 demo connection")
st.caption(
    "Read-only demo account summary. Fixed demo endpoint; this panel cannot "
    "place orders or access the live environment."
)

if st.button("Test Trading 212 demo connection"):
    try:
        if str(st.secrets.get("T212_ENV", "")).lower() != "demo":
            raise ValueError("T212_ENV must be set to demo.")
        demo_key = st.secrets["T212_API_KEY"]
        demo_secret = st.secrets["T212_API_SECRET"]
        from trading212_demo import get_demo_account_summary
        with st.spinner("Checking Trading 212 demo account..."):
            summary = get_demo_account_summary(demo_key, demo_secret)
        st.success("Trading 212 demo connection successful (read-only).")
        st.json(summary)
    except KeyError:
        st.error("Trading 212 demo credentials are missing from Streamlit Secrets.")
    except Exception as exc:
        st.error(f"Demo connection not completed: {exc}")

# --------------------------------------------------
# TRADING 212 DEMO ORDER ENTRY — LOCKED BY DEFAULT
# --------------------------------------------------
st.subheader("Trading 212 demo orders")
if st.button("Look up VUSA in official Trading 212 demo instruments", key="t212_lookup_vusa"):
    try:
        from trading212_demo import get_demo_instruments
        if str(st.secrets.get("T212_ENV", "")).lower() != "demo":
            raise ValueError("T212_ENV must be demo.")
        instruments = get_demo_instruments(
            st.secrets["T212_API_KEY"], st.secrets["T212_API_SECRET"]
        )
        matches = [
            item for item in instruments
            if "vanguard s&p 500" in str(item.get("name", "")).lower()
            or str(item.get("shortName", "")).upper() in {"VUSA", "VUSA.L"}
            or str(item.get("ticker", "")).upper() in {"VUSA", "VUSA.L"}
        ]
        if matches:
            st.success("Official Trading 212 demo instrument matches:")
            st.dataframe([
                {key: item.get(key) for key in (
                    "ticker", "name", "shortName", "isin", "currencyCode", "type"
                )}
                for item in matches
            ], use_container_width=True)
        else:
            st.warning("No matching VUSA instrument found in this demo account's accessible instrument list.")
    except Exception as exc:
        st.error(f"Instrument lookup failed: {exc}")

try:
    demo_writes_enabled = (
        str(st.secrets.get("T212_ENV", "")).lower() == "demo"
        and str(st.secrets.get("T212_DEMO_ORDER_WRITES_ENABLED", "false")).lower() == "true"
    )
except Exception:
    demo_writes_enabled = False

if not demo_writes_enabled:
    st.info(
        "Order placement is LOCKED. Read-only account access remains available. "
        "No order can be sent until the demo-write switch is deliberately enabled."
    )
else:
    st.warning(
        "DEMO ORDER ENTRY ENABLED. Every order requires its own exact approval phrase. "
        "Entry and protective stop are separate orders; a stop is not attached automatically."
    )
    order_ticker = st.text_input(
        "Exact Trading 212 instrument ticker (from Instruments list)",
        value="",
        key="t212_order_ticker",
    ).strip().upper()
    order_qty = st.number_input(
        "Quantity (shares)", min_value=0.0, value=0.0, step=0.1,
        format="%.6f", key="t212_order_qty",
    )
    order_limit = st.number_input(
        "Limit buy price (£)", min_value=0.0, value=0.0, step=0.01,
        format="%.4f", key="t212_order_limit",
    )
    order_stop = st.number_input(
        "Protective stop price (£; below limit)", min_value=0.0, value=0.0,
        step=0.01, format="%.4f", key="t212_order_stop",
    )
    if order_ticker and order_qty > 0 and order_limit > 0 and order_stop > 0:
        expected_approval = (
            f"APPROVE DEMO BUY {order_ticker} {order_qty:.6f} "
            f"LIMIT {order_limit:.4f} STOP {order_stop:.4f}"
        )
        estimated_risk = order_qty * (
            (order_limit - order_stop) + order_limit * 0.001 + order_stop * 0.001
        )
        estimated_value = order_qty * order_limit
        st.caption(f"Exact approval phrase: {expected_approval}")
        st.write(
            f"Estimated position: £{estimated_value:,.2f} | "
            f"Estimated risk incl. 0.1% fees each side: £{estimated_risk:,.2f}"
        )
        approval_text = st.text_input(
            "Type the exact phrase above to approve this one demo limit order",
            key="t212_order_approval",
        )
        if st.button("Submit this approved DEMO limit buy", key="t212_submit_limit"):
            if approval_text != expected_approval:
                st.error("Order blocked: approval phrase does not match this exact order.")
            elif order_stop >= order_limit:
                st.error("Order blocked: stop price must be below the buy limit.")
            else:
                try:
                    from trading212_demo import get_demo_account_summary, place_demo_limit_buy
                    api_key = st.secrets["T212_API_KEY"]
                    api_secret = st.secrets["T212_API_SECRET"]
                    summary = get_demo_account_summary(api_key, api_secret)
                    account_value = float(summary["totalValue"])
                    available_cash = float(summary["cash"]["availableToTrade"])
                    if summary.get("currency") != "GBP":
                        raise ValueError("Demo account currency is not GBP.")
                    if estimated_value > account_value * 0.20:
                        raise ValueError("Order blocked: position exceeds 20% account cap.")
                    if estimated_risk > account_value * 0.005:
                        raise ValueError("Order blocked: estimated risk exceeds 0.5% account cap.")
                    if estimated_value * 1.001 > available_cash:
                        raise ValueError("Order blocked: insufficient available demo cash including fee.")
                    with st.spinner("Submitting the individually approved demo limit order..."):
                        result = place_demo_limit_buy(
                            api_key, api_secret, order_ticker, order_qty,
                            order_limit, approved=True,
                        )
                    st.success(f"Demo limit order accepted. Order ID: {result['id']}")
                    st.json(result)
                    st.warning(
                        "Entry order only. After checking that it is FILLED, prepare and "
                        "approve a separate protective stop order. Do not assume the stop is attached."
                    )
                except Exception as exc:
                    st.error(f"Demo order was not confirmed: {exc}")
    else:
        st.caption("Enter the instrument ticker, quantity, limit price and stop price to see an order preview.")

    st.divider()
    st.markdown("**Protective stop — separate approval after entry fill**")
    st.caption(
        "A stop order is not automatically attached to the entry. First verify the entry "
        "is FILLED, then check the live demo position before approving a stop sell."
    )
    stop_ticker = st.text_input(
        "Filled position ticker", value="", key="t212_stop_ticker"
    ).strip().upper()
    stop_qty = st.number_input(
        "Stop quantity", min_value=0.0, value=0.0, step=0.1,
        format="%.6f", key="t212_stop_qty",
    )
    stop_trigger = st.number_input(
        "Stop trigger price (£)", min_value=0.0, value=0.0, step=0.01,
        format="%.4f", key="t212_stop_price",
    )
    if stop_ticker and stop_qty > 0 and stop_trigger > 0:
        expected_stop_approval = (
            f"APPROVE DEMO STOP SELL {stop_ticker} {stop_qty:.6f} "
            f"AT {stop_trigger:.4f}"
        )
        st.caption(f"Exact approval phrase: {expected_stop_approval}")
        stop_approval_text = st.text_input(
            "Type the exact phrase to approve this one demo stop order",
            key="t212_stop_approval",
        )
        if st.button("Submit this approved DEMO stop sell", key="t212_submit_stop"):
            if stop_approval_text != expected_stop_approval:
                st.error("Stop order blocked: approval phrase does not match.")
            else:
                try:
                    from trading212_demo import get_demo_positions, place_demo_stop_sell
                    api_key = st.secrets["T212_API_KEY"]
                    api_secret = st.secrets["T212_API_SECRET"]
                    positions = get_demo_positions(api_key, api_secret)
                    matching = [
                        p for p in positions
                        if str(p.get("ticker", "")).upper() == stop_ticker
                    ]
                    if len(matching) != 1:
                        raise ValueError("Could not uniquely verify this open demo position.")
                    held_qty = float(matching[0].get("quantity", 0))
                    if stop_qty > held_qty or held_qty <= 0:
                        raise ValueError("Stop quantity exceeds the verified open position.")
                    with st.spinner("Submitting the individually approved demo stop order..."):
                        result = place_demo_stop_sell(
                            api_key, api_secret, stop_ticker, stop_qty,
                            stop_trigger, approved=True,
                        )
                    st.success(f"Demo stop order accepted. Order ID: {result['id']}")
                    st.json(result)
                except Exception as exc:
                    st.error(f"Demo stop order was not confirmed: {exc}")

# LOAD EXISTING PAPER ACCOUNT
# --------------------------------------------------

state = load_state()

state.setdefault("last_scan", [])
state.setdefault("last_scan_date", "Not scanned yet")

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

    save_state(state)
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
    save_state(state)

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
            signal = make_signal(prices)

            last_quote = float(prices["Close"].iloc[-1])
            last_gbp = price_in_gbp(ticker, last_quote)

            action = "No action"

            if ticker in broker.positions:

                new_stop = broker.update_trailing_stop(
                    ticker,
                    last_gbp,
                    signal["atr_pct"],
                )

                held = broker.positions[ticker]

                if last_gbp <= float(held["stop"]):

                    broker.sell(
                        ticker,
                        last_gbp,
                        "Trailing/initial stop reached",
                    )

                    action = "Paper sell — stop reached"

                elif signal["signal"] == "SELL":

                    broker.sell(
                        ticker,
                        last_gbp,
                        signal["reason"],
                    )

                    action = "Paper sell — strategy exit"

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

    save_state(state)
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
    "It does not connect to Trading 212 or execute real orders. "
    "Market data may be delayed or unavailable. "
    "Backtests do not guarantee future profitability."
)

