import streamlit as st
import pandas as pd
from pathlib import Path
from bot import (
    DEFAULT_WATCHLIST, load_prices, make_signal, PaperBroker,
    run_backtest, load_state, save_state, CONFIG
)

st.set_page_config(page_title="SAFETRADE AI", page_icon="📈", layout="wide")
st.title("📈 SAFETRADE AI")
st.caption("Trading 212 Invest • Swing trading • Paper trading only")
st.warning("DEMO MODE ONLY — this build cannot place live orders or access your Trading 212 account.")

state = load_state()
broker = PaperBroker(state)
st.sidebar.header("Bot controls")
capital = st.sidebar.number_input("Starting paper balance (£)", min_value=10.0, value=float(state.get("starting_cash", 50.0)), step=5.0)
watchlist_text = st.sidebar.text_area("Yahoo Finance tickers (one per line)", "\n".join(state.get("watchlist", DEFAULT_WATCHLIST)))
watchlist = [x.strip().upper() for x in watchlist_text.splitlines() if x.strip()]
if st.sidebar.button("Save settings"):
    state["starting_cash"] = capital
    state["watchlist"] = watchlist
    save_state(state)
    st.sidebar.success("Settings saved.")

if state.get("starting_cash") != capital and not state.get("positions"):
    state["cash"] = capital
    state["starting_cash"] = capital
    save_state(state)

col1, col2, col3, col4 = st.columns(4)
equity = broker.equity()
col1.metric("Paper account value", f"£{equity:,.2f}")
col2.metric("Cash available", f"£{broker.cash:,.2f}")
col3.metric("Open positions", len(broker.positions))
col4.metric("Closed trades", len(state.get("trades", [])))

st.subheader("Market scan")
if st.button("Scan watchlist now", type="primary"):
    rows = []
    for ticker in watchlist:
        try:
            data = load_prices(ticker)
            sig = make_signal(data)
            from bot import price_in_gbp
            last_gbp = price_in_gbp(ticker, float(data["Close"].iloc[-1]))
            rows.append({"Ticker": ticker, "Last price (£)": round(last_gbp, 2),
                         "Signal": sig["signal"], "RSI": round(sig["rsi"], 1),
                         "Stop distance": f"{sig['stop_pct']*100:.1f}%",
                         "Reason": sig["reason"]})
            if sig["signal"] == "BUY" and ticker not in broker.positions:
                broker.buy(ticker, last_gbp, sig["stop_pct"])
            elif ticker in broker.positions:
                held = broker.positions[ticker]
                if last_gbp <= held["stop"]:
                    broker.sell(ticker, last_gbp, "Initial stop reached")
                elif sig["signal"] == "SELL":
                    broker.sell(ticker, last_gbp, "Strategy exit")
        except Exception as e:
            rows.append({"Ticker": ticker, "Last price": "-", "Signal": "ERROR", "RSI": "-", "Stop distance": "-", "Reason": str(e)[:100]})
    save_state(broker.state)
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    st.success("Paper scan completed. No real orders were sent.")
else:
    st.info("Press **Scan watchlist now** to download daily market data and evaluate the strategy.")

st.subheader("Open paper positions")
if broker.positions:
    pos_rows = []
    for ticker, p in broker.positions.items():
        try:
            from bot import price_in_gbp
            px = price_in_gbp(ticker, float(load_prices(ticker)["Close"].iloc[-1]))
            value = p["quantity"] * px
            pos_rows.append({"Ticker": ticker, "Quantity": round(p["quantity"], 6),
                             "Entry (£/unit)": round(p["entry"], 2), "Last (£/unit)": round(px, 2),
                             "Market value (£)": round(value, 2),
                             "Unrealised P/L (£)": round(value - p["cost"], 2),
                             "Stop (£/unit)": round(p["stop"], 2)})
        except Exception:
            pass
    st.dataframe(pd.DataFrame(pos_rows), use_container_width=True, hide_index=True)
else:
    st.write("No open positions.")

st.subheader("Closed paper trades")
trades = state.get("trades", [])
if trades:
    st.dataframe(pd.DataFrame(trades[::-1]), use_container_width=True, hide_index=True)
else:
    st.write("No closed trades yet.")

st.subheader("Strategy backtest")
ticker = st.selectbox("Backtest instrument", watchlist or DEFAULT_WATCHLIST)
if st.button("Run historical backtest"):
    try:
        hist = load_prices(ticker, period="5y")
        result = run_backtest(hist)
        a, b, c = st.columns(3)
        a.metric("Strategy return", f"{result['return_pct']:.1f}%")
        b.metric("Buy & hold", f"{result['buy_hold_pct']:.1f}%")
        c.metric("Max drawdown", f"{result['max_drawdown_pct']:.1f}%")
        st.line_chart(result["equity_curve"])
        st.caption("Historical simulation only. It excludes some real-world costs and does not predict future returns.")
    except Exception as e:
        st.error(f"Backtest failed: {e}")

st.divider()
st.caption("Risk controls: 1% planned account risk per trade • 20% maximum position allocation • 2% daily loss lock • 5% peak-to-trough drawdown lock. This prototype uses simplified paper fills and is not investment advice.")
