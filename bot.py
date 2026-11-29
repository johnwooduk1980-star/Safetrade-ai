from __future__ import annotations
import json, math
from pathlib import Path
from datetime import date
import pandas as pd
import yfinance as yf

STATE_FILE = Path(__file__).with_name("paper_state.json")
DEFAULT_WATCHLIST = ["VUSA.L", "VUAG.L", "MSFT", "AAPL"]
CONFIG = {
    "risk_per_trade": 0.01,
    "max_position_fraction": 0.20,
    "daily_loss_limit": 0.02,
    "max_drawdown": 0.05,
    "fast_ema": 20,
    "slow_ema": 50,
    "rsi_period": 14,
    "atr_period": 14,
}

def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
            "watchlist": DEFAULT_WATCHLIST, "day_start_equity": 50.0,
            "day": str(date.today()), "peak_equity": 50.0, "locked": False}

def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2))

def load_prices(ticker, period="2y"):
    df = yf.download(ticker, period=period, interval="1d", auto_adjust=True, progress=False)
    if df.empty:
        raise ValueError("No price history returned. Check ticker or data connection.")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.dropna(subset=["Close"]).copy()
    if len(df) < 60:
        raise ValueError("At least 60 daily candles are required.")
    return df

def price_in_gbp(ticker, quote_price):
    """Convert Yahoo Finance quote price into GBP."""
    try:
        currency = yf.Ticker(ticker).fast_info.get("currency")
    except Exception:
        currency = None

    if not currency:
        if ticker.upper().endswith(".L"):
            currency = "GBP"
        elif ticker.upper() in {
            "MSFT", "AAPL", "NVDA", "AMZN",
            "GOOGL", "GOOG", "META", "TSLA"
        }:
            currency = "USD"
        else:
            raise ValueError(f"Could not determine currency for {ticker}.")

    currency = str(currency).upper()
    price = float(quote_price)

    if price <= 0:
        raise ValueError(f"Invalid price for {ticker}.")

    if currency == "GBP":
        return price
    if currency == "GBX":
        return price / 100.0

    fx_ticker = {
        "USD": "USDGBP=X",
        "EUR": "EURGBP=X",
        "CAD": "CADGBP=X",
        "AUD": "AUDGBP=X"
    }

    if currency not in fx_ticker:
        raise ValueError(f"Unsupported currency: {currency}")

    fx = yf.download(
        fx_ticker[currency],
        period="5d",
        interval="1d",
        auto_adjust=True,
        progress=False
    )

    if fx.empty:
        raise ValueError("Could not retrieve exchange rate.")

    if isinstance(fx.columns, pd.MultiIndex):
        if "Close" in fx.columns.get_level_values(0):
            fx.columns = fx.columns.get_level_values(0)
        elif "Close" in fx.columns.get_level_values(-1):
            fx.columns = fx.columns.get_level_values(-1)

    exchange_rate = float(fx["Close"].dropna().iloc[-1])
    return price * exchange_rate

def indicators(df):
    x = df.copy()
    x["ema_fast"] = x["Close"].ewm(span=CONFIG["fast_ema"], adjust=False).mean()
    x["ema_slow"] = x["Close"].ewm(span=CONFIG["slow_ema"], adjust=False).mean()
    delta = x["Close"].diff()
    gain = delta.clip(lower=0).ewm(alpha=1/CONFIG["rsi_period"], adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/CONFIG["rsi_period"], adjust=False).mean()
    rs = gain / loss.replace(0, float("nan"))
    x["rsi"] = 100 - (100 / (1 + rs))
    prev = x["Close"].shift(1)
    tr = pd.concat([(x["High"]-x["Low"]).abs(), (x["High"]-prev).abs(), (x["Low"]-prev).abs()], axis=1).max(axis=1)
    x["atr"] = tr.rolling(CONFIG["atr_period"]).mean()
    return x.dropna()

def make_signal(df):
    x = indicators(df)
    last, prev = x.iloc[-1], x.iloc[-2]
    cross_up = prev["ema_fast"] <= prev["ema_slow"] and last["ema_fast"] > last["ema_slow"]
    cross_down = prev["ema_fast"] >= prev["ema_slow"] and last["ema_fast"] < last["ema_slow"]
    if cross_up and 45 <= last["rsi"] <= 68:
        signal, reason = "BUY", "20-day EMA crossed above 50-day EMA; RSI confirms momentum"
    elif cross_down or last["Close"] < last["ema_slow"] or last["rsi"] < 40:
        signal, reason = "SELL", "Trend or momentum exit condition"
    else:
        signal, reason = "HOLD", "No complete entry or exit setup"
    stop_pct = min(0.12, max(0.03, 2 * float(last["atr"] / last["Close"])))
    return {"signal": signal, "rsi": float(last["rsi"]), "stop_pct": stop_pct, "reason": reason}

class PaperBroker:
class PaperBroker:
    def __init__(self, state):
        self.state = state
        self.cash = float(state["cash"])
        self.positions = state["positions"]

    def equity(self):
        total = self.cash
        for ticker, p in self.positions.items():
            try:
                quote_price = float(load_prices(ticker)["Close"].iloc[-1])
                price = price_in_gbp(ticker, quote_price)
                total += p["quantity"] * price
            except Exception:
                total += p["cost"]
        return total

    def _risk_locked(self):
        today = str(date.today())
        eq = self.equity()
        if self.state.get("day") != today:
            self.state["day"] = today
            self.state["day_start_equity"] = eq
            self.state["locked"] = False
        peak = max(float(self.state.get("peak_equity", eq)), eq)
        self.state["peak_equity"] = peak
        daily_loss = (float(self.state.get("day_start_equity", eq)) - eq) / max(float(self.state.get("day_start_equity", eq)), 1)
        drawdown = (peak - eq) / max(peak, 1)
        if daily_loss >= CONFIG["daily_loss_limit"] or drawdown >= CONFIG["max_drawdown"]:
            self.state["locked"] = True
        return bool(self.state.get("locked"))

    def buy(self, ticker, price, stop_pct):
        if self._risk_locked() or ticker in self.positions or price <= 0:
            return False
        equity = self.equity()
        risk_budget = equity * CONFIG["risk_per_trade"]
        stop_distance = price * stop_pct
        quantity_by_risk = risk_budget / stop_distance
        quantity_by_cap = (equity * CONFIG["max_position_fraction"]) / price
        quantity = min(quantity_by_risk, quantity_by_cap, self.cash / price)
        if quantity <= 0:
            return False
        cost = quantity * price
        self.cash -= cost
        self.positions[ticker] = {
            "quantity": quantity,
            "entry": price,
            "cost": cost,
            "stop": price * (1 - stop_pct),
            "opened": str(date.today())
        }
        self.state["cash"] = self.cash
        return True

    def sell(self, ticker, price, reason):
        p = self.positions.pop(ticker, None)
        if not p:
            return False
        proceeds = p["quantity"] * price
        pnl = proceeds - p["cost"]
        self.cash += proceeds
        self.state.setdefault("trades", []).append({
            "date": str(date.today()),
            "ticker": ticker,
            "entry": round(p["entry"], 4),
            "exit": round(price, 4),
            "quantity": round(p["quantity"], 6),
            "pnl": round(pnl, 2),
            "reason": reason
        })
        self.state["cash"] = self.cash
        return True

def run_backtest(df):
    x = indicators(df).copy()
    cash, qty, entry_cost = 10000.0, 0.0, 0.0
    equity_values = []
    for i in range(1, len(x)):
        prev, row = x.iloc[i-1], x.iloc[i]
        cross_up = prev["ema_fast"] <= prev["ema_slow"] and row["ema_fast"] > row["ema_slow"]
        cross_down = prev["ema_fast"] >= prev["ema_slow"] and row["ema_fast"] < row["ema_slow"]
        price = float(row["Close"])
        if qty == 0 and cross_up and 45 <= row["rsi"] <= 68:
            qty = (cash * 0.20) / price
            entry_cost = qty * price
            cash -= entry_cost
        elif qty > 0 and (cross_down or price < row["ema_slow"] or row["rsi"] < 40):
            cash += qty * price
            qty, entry_cost = 0.0, 0.0
        equity_values.append(cash + qty * price)
    curve = pd.Series(equity_values, index=x.index[1:])
    if curve.empty:
        raise ValueError("Not enough data to calculate backtest.")
    peak = curve.cummax()
    max_dd = ((curve / peak) - 1).min() * 100
    start = float(curve.iloc[0])
    end = float(curve.iloc[-1])
    buy_hold = (float(x["Close"].iloc[-1]) / float(x["Close"].iloc[0]) - 1) * 100
    return {"return_pct": (end / 10000 - 1) * 100, "buy_hold_pct": buy_hold,
            "max_drawdown_pct": float(max_dd), "equity_curve": curve}
