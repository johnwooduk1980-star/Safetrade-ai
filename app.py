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

st.set_page_config(page_title="SAFETRADE AI V5", page_icon="📈", layout="wide")
st.title("📈 SAFETRADE AI — Version 5")
st.caption("Daily swing-strategy research dashboard | V4 analytics | Paper trading only")
st.warning(
    "DEMO MODE ONLY — this application cannot access Trading 212 or place real orders. "
    "All balances, positions and trades are simulated."
)

state = load_state()
# Keep old V1 state files compatible while ensuring V2 keys exist.
state.setdefault("last_scan", [])
state.setdefault("last_scan_date", "Not scanned yet")
broker = PaperBroker(state)

st.sidebar.header("Paper account controls")
capital = st.sidebar.number_input(
    "Starting paper balance (£)", min_value=10.0,
    value=float(state.get("starting_cash", 50.0)), step=5.0,
)
watchlist_text = st.sidebar.text_area(
    "Yahoo Finance tickers (one per line)",
    "\n".join(state.get("watchlist", DEFAULT_WATCHLIST)),
    height=120,
)
watchlist = list(dict.fromkeys(
    ticker.strip().upper() for ticker in watchlist_text.splitlines() if ticker.strip()
))
if st.sidebar.button("Save settings"):
    state["starting_cash"] = float(capital)
    state["watchlist"] = watchlist or DEFAULT_WATCHLIST
    if not state.get("positions") and not state.get("trades"):
        state["cash"] = float(capital)
        broker.cash = float(capital)
    save_state(state)
    st.sidebar.success("Settings saved.")

if state.get("starting_cash") != float(capital) and not state.get("positions") and not state.get("trades"):
    state["starting_cash"] = float(capital)
    state["cash"] = float(capital)
    broker.cash = float(capital)
    save_state(state)

st.subheader("Account overview")
try:
    equity = broker.equity()
except Exception:
    equity = broker.cash
cols = st.columns(4)
cols[0].metric("Paper account value", f"£{equity:,.2f}")
cols[1].metric("Cash available", f"£{broker.cash:,.2f}")
cols[2].metric("Open positions", str(len(broker.positions)))
cols[3].metric("Closed trades", str(len(state.get("trades", []))))

if state.get("locked"):
    st.error("Risk lock is active. New paper entries are blocked until the lock resets or the state is reviewed.")

st.subheader("Market scan")
st.write("The scan uses the latest available daily candle. It runs only when you press the button.")
if st.button("▶ Scan watchlist now", type="primary", use_container_width=True):
    scan_rows = []
    for ticker in watchlist:
        try:
            prices = load_prices(ticker)
            signal = make_signal(prices)
            last_quote = float(prices["Close"].iloc[-1])
            last_gbp = price_in_gbp(ticker, last_quote)

            action = "No action"
            if ticker in broker.positions:
                new_stop = broker.update_trailing_stop(ticker, last_gbp, signal["atr_pct"])
                held = broker.positions[ticker]
                if last_gbp <= float(held["stop"]):
                    broker.sell(ticker, last_gbp, "Trailing/initial stop reached")
                    action = "Paper sell — stop reached"
                elif signal["signal"] == "SELL":
                    broker.sell(ticker, last_gbp, signal["reason"])
                    action = "Paper sell — strategy exit"
                else:
                    action = f"Holding; stop £{new_stop:,.2f}" if new_stop else "Holding"
            elif signal["signal"] == "BUY":
                opened = broker.buy(ticker, last_gbp, signal["stop_pct"])
                action = "Paper buy opened" if opened else "Buy blocked by risk/cash limits"

            scan_rows.append({
                "Ticker": ticker,
                "Latest price (£)": round(last_gbp, 2),
                "Signal": signal["signal"],
                "Trend": signal["trend"],
                "RSI": round(signal["rsi"], 1),
                "ATR": f"{signal['atr_pct'] * 100:.2f}%",
                "Initial stop distance": f"{signal['stop_pct'] * 100:.1f}%",
                "Action": action,
                "Reason": signal["reason"],
            })
        except Exception as exc:
            scan_rows.append({
                "Ticker": ticker, "Latest price (£)": "—", "Signal": "ERROR",
                "Trend": "—", "RSI": "—", "ATR": "—",
                "Initial stop distance": "—", "Action": "Not traded",
                "Reason": str(exc)[:180],
            })

    state["cash"] = broker.cash
    state["watchlist"] = watchlist
    state["last_scan"] = scan_rows
    state["last_scan_date"] = str(pd.Timestamp.now(tz="Europe/London").strftime("%d %b %Y, %H:%M"))
    save_state(state)
    st.rerun()

st.caption(f"Last scan: {state.get('last_scan_date', 'Not scanned yet')}")
if state.get("last_scan"):
    st.dataframe(pd.DataFrame(state["last_scan"]), use_container_width=True, hide_index=True)
else:
    st.info("No scan has been run yet. Press **Scan watchlist now** to begin.")

st.subheader("Open paper positions")
if broker.positions:
    position_rows = []
    for ticker, position in broker.positions.items():
        try:
            latest = float(load_prices(ticker)["Close"].iloc[-1])
            current_gbp = price_in_gbp(ticker, latest)
            market_value = float(position["quantity"]) * current_gbp
            position_rows.append({
                "Ticker": ticker,
                "Quantity": round(float(position["quantity"]), 6),
                "Entry (£)": round(float(position["entry"]), 2),
                "Latest (£)": round(current_gbp, 2),
                "Market value (£)": round(market_value, 2),
                "Unrealised P/L (£)": round(market_value - float(position["cost"]), 2),
                "Stop (£)": round(float(position["stop"]), 2),
                "High water (£)": round(float(position.get("high_water", position["entry"])), 2),
            })
        except Exception as exc:
            position_rows.append({"Ticker": ticker, "Status": f"Price unavailable: {str(exc)[:100]}"})
    st.dataframe(pd.DataFrame(position_rows), use_container_width=True, hide_index=True)
else:
    st.write("No open paper positions.")

st.subheader("Closed paper trades")
trades = state.get("trades", [])
if trades:
    st.dataframe(pd.DataFrame(trades[::-1]), use_container_width=True, hide_index=True)
else:
    st.write("No closed paper trades yet.")

st.subheader("Historical strategy test")
backtest_ticker = st.selectbox("Instrument to backtest", watchlist or DEFAULT_WATCHLIST)
st.caption("V4 requires at least 260 valid daily candles after indicators; five years of history is requested.")
n("V4 requires at least 260 valid daily candles after indicators; five years of history is requested.")

    try:
        with st.spinner("Downloading history and running the historical simulation…"):
            history = load_prices(backtest_ticker, period="5y")
            result = run_backtest(history)
        st.markdown("**Full-period results**")
        a, b, c = st.columns(3)
        a.metric("Strategy return", f"{result['return_pct']:.1f}%")
        b.metric("Buy & hold return", f"{result['buy_hold_pct']:.1f}%")
        c.metric("Maximum drawdown", f"{result['max_drawdown_pct']:.1f}%")

        st.markdown("**Training period — first 70%**")
        a, b, c, d = st.columns(4)
        a.metric("Strategy return", f"{result['train_return_pct']:.1f}%")
        b.metric("Buy & hold", f"{result['train_buy_hold_pct']:.1f}%")
        c.metric("Max drawdown", f"{result['train_max_drawdown_pct']:.1f}%")
        d.metric("Trades", result["train_stats"]["trade_count"])
        a, b = st.columns(2)
        a.metric("Win rate", f"{result['train_stats']['win_rate_pct']:.1f}%")
        pf = result['train_stats']['profit_factor']
        b.metric("Profit factor", "∞" if pf == float("inf") else f"{pf:.2f}")

        st.markdown("**Out-of-sample test — final 30% (unseen by training)**")
        a, b, c, d = st.columns(4)
        a.metric("Strategy return", f"{result['test_return_pct']:.1f}%")
        b.metric("Buy & hold", f"{result['test_buy_hold_pct']:.1f}%")
        c.metric("Max drawdown", f"{result['test_max_drawdown_pct']:.1f}%")
        d.metric("Trades", result["test_stats"]["trade_count"])
        a, b = st.columns(2)
        a.metric("Win rate", f"{result['test_stats']['win_rate_pct']:.1f}%")
        pf = result['test_stats']['profit_factor']
        b.metric("Profit factor", "∞" if pf == float("inf") else f"{pf:.2f}")

        st.markdown("**Full-period equity curve**")
        st.line_chart(result["equity_curve"], use_container_width=True)
        st.caption(
            f"Training data ends {result['train_end_date']}; out-of-sample test starts "
            f"{result['test_start_date']}. Each period is simulated independently from £10,000. "
            "Trades remaining open at the end are marked to market and charged an estimated exit cost."
        )
    except Exception as exc:
        st.error(f"Backtest could not run: {exc}")

with st.expander("V4 strategy and risk settings"):
    st.json(CONFIG)
    st.markdown(
        "- Established 20/50 EMA alignment above the 200 EMA trend filter\n"
        "- RSI entry range: 45–68\n"
        "- ATR-based initial stop and trailing stop\n"
        "- Planned risk budget: 1% of paper equity per entry\n"
        "- Maximum position allocation: 20% of paper equity\n"
        "- Daily loss lock: 2%; peak-to-trough drawdown lock: 5%\n"
        "- Simulated transaction cost: 0.1% on each side"
    )

st.divider()
st.caption(
    "SAFETRADE AI V4 is an experimental paper-trading tool. Market data may be delayed or unavailable. "
    "Backtests are simplified, do not guarantee future results, and are not financial advice."
)

