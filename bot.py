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
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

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
    "trend_ema": 200,
    "rsi_period": 14,
    "atr_period": 14,
    "rsi_min": 50,
    "rsi_max": 68,
    "initial_atr_multiple": 2.5,
    "trailing_atr_multiple": 3.0,
    "cost_per_side": 0.001,
}


def load_state():
    if STATE_FILE.exists():
        state = json.loads(STATE_FILE.read_text())
    else:
        state = {}
    defaults = {
        "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
        "watchlist": DEFAULT_WATCHLIST, "day_start_equity": 50.0,
        "day": str(date.today()), "peak_equity": 50.0, "locked": False,
    }
    for key, value in defaults.items():
        state.setdefault(key, value.copy() if isinstance(value, (dict, list)) else value)
    return state


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2))


def _normalise_columns(df):
    if isinstance(df.columns, pd.MultiIndex):
        if "Close" in df.columns.get_level_values(0):
            df.columns = df.columns.get_level_values(0)
        elif "Close" in df.columns.get_level_values(-1):
            df.columns = df.columns.get_level_values(-1)
    return df


def load_prices(ticker, period="2y"):
    df = yf.download(ticker, period=period, interval="1d", auto_adjust=True,
                      progress=False, threads=False)
    if df.empty:
        raise ValueError(f"No price history returned for {ticker}.")
    df = _normalise_columns(df)
    required = ["Open", "High", "Low", "Close"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing price columns for {ticker}: {', '.join(missing)}")
    df = df.dropna(subset=required).copy()
    if len(df) < CONFIG["trend_ema"] + 10:
        raise ValueError("At least 210 daily candles are required for the 200-day trend filter.")
    return df


def price_in_gbp(ticker, quote_price):
    try:
        currency = yf.Ticker(ticker).fast_info.get("currency")
    except Exception:
        currency = None
    if not currency:
        if ticker.upper().endswith(".L"):
            currency = "GBP"
        elif ticker.upper() in {"MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "TSLA"}:
            currency = "USD"
        else:
            raise ValueError(f"Could not determine quote currency for {ticker}.")
    currency = str(currency).upper()
    price = float(quote_price)
    if price <= 0:
        raise ValueError(f"Invalid price for {ticker}.")
    if currency == "GBP":
        return price
    if currency == "GBX":
        return price / 100.0
    fx_tickers = {"USD": "USDGBP=X", "EUR": "EURGBP=X",
                  "CAD": "CADGBP=X", "AUD": "AUDGBP=X"}
    if currency not in fx_tickers:
        raise ValueError(f"Unsupported quote currency: {currency}")
    fx = yf.download(fx_tickers[currency], period="5d", interval="1d",
                     auto_adjust=True, progress=False, threads=False)
    if fx.empty:
        raise ValueError(f"Could not retrieve {currency}/GBP exchange rate.")
    fx = _normalise_columns(fx)
    rate = float(fx["Close"].dropna().iloc[-1])
    if rate <= 0:
        raise ValueError("Invalid foreign-exchange rate.")
    return price * rate


def indicators(df):
    x = df.copy()
    close = x["Close"]
    x["ema_fast"] = close.ewm(span=CONFIG["fast_ema"], adjust=False).mean()
    x["ema_slow"] = close.ewm(span=CONFIG["slow_ema"], adjust=False).mean()
    x["ema_trend"] = close.ewm(span=CONFIG["trend_ema"], adjust=False).mean()
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / CONFIG["rsi_period"], adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / CONFIG["rsi_period"], adjust=False).mean()
    rs = gain / loss.replace(0, float("nan"))
    x["rsi"] = 100 - (100 / (1 + rs))
    previous_close = close.shift(1)
    true_range = pd.concat([
        (x["High"] - x["Low"]).abs(),
        (x["High"] - previous_close).abs(),
        (x["Low"] - previous_close).abs(),
    ], axis=1).max(axis=1)
    x["atr"] = true_range.rolling(CONFIG["atr_period"]).mean()
    x["atr_pct"] = x["atr"] / close
    return x.dropna()


def make_signal(df):
    x = indicators(df)
    if len(x) < 2:
        raise ValueError("Not enough data to calculate indicators.")
    last, previous = x.iloc[-1], x.iloc[-2]
    bullish = last["ema_slow"] > last["ema_trend"]
    cross_up = previous["ema_fast"] <= previous["ema_slow"] and last["ema_fast"] > last["ema_slow"]
    cross_down = previous["ema_fast"] >= previous["ema_slow"] and last["ema_fast"] < last["ema_slow"]
    if bullish and cross_up and CONFIG["rsi_min"] <= last["rsi"] <= CONFIG["rsi_max"]:
        signal, reason = "BUY", "Bullish 50/200 EMA trend; 20 EMA crossed above 50 EMA with RSI confirmation"
    elif not bullish:
        signal, reason = "SELL", "Long-term trend filter is not bullish"
    elif cross_down or last["Close"] < last["ema_slow"] or last["rsi"] < 40:
        signal, reason = "SELL", "Trend or momentum exit condition"
    else:
        signal, reason = "HOLD", "Bullish trend, but no new entry or exit trigger"
    stop_pct = min(0.15, max(0.03, CONFIG["initial_atr_multiple"] * float(last["atr_pct"])))
    return {
        "signal": signal, "rsi": float(last["rsi"]), "stop_pct": stop_pct,
        "atr_pct": float(last["atr_pct"]),
        "trend": "BULLISH" if bullish else "NOT BULLISH", "reason": reason,
    }


class PaperBroker:
    def __init__(self, state):
        self.state = state
        self.cash = float(state["cash"])
        self.positions = state["positions"]

    def equity(self):
        total = self.cash
        for ticker, position in self.positions.items():
            try:
                quote = float(load_prices(ticker)["Close"].iloc[-1])
                current_gbp = price_in_gbp(ticker, quote)
                total += float(position["quantity"]) * current_gbp
            except Exception:
                total += float(position.get("cost", 0.0))
        return total

    def _risk_locked(self):
        today = str(date.today())
        equity = self.equity()
        if self.state.get("day") != today:
            self.state["day"] = today
            self.state["day_start_equity"] = equity
            self.state["locked"] = False
        peak = max(float(self.state.get("peak_equity", equity)), equity)
        self.state["peak_equity"] = peak
        day_start = max(float(self.state.get("day_start_equity", equity)), 1.0)
        daily_loss = (day_start - equity) / day_start
        drawdown = (peak - equity) / max(peak, 1.0)
        if daily_loss >= CONFIG["daily_loss_limit"] or drawdown >= CONFIG["max_drawdown"]:
            self.state["locked"] = True
        return bool(self.state.get("locked"))

    def buy(self, ticker, price_gbp, stop_pct):
        if self._risk_locked() or ticker in self.positions or price_gbp <= 0:
            return False
        equity = self.equity()
        risk_budget = equity * CONFIG["risk_per_trade"]
        stop_distance = price_gbp * stop_pct
        if stop_distance <= 0:
            return False
        qty_risk = risk_budget / stop_distance
        qty_cap = (equity * CONFIG["max_position_fraction"]) / price_gbp
        qty_cash = self.cash / (price_gbp * (1 + CONFIG["cost_per_side"]))
        quantity = min(qty_risk, qty_cap, qty_cash)
        if quantity <= 0:
            return False
        gross = quantity * price_gbp
        total_cost = gross * (1 + CONFIG["cost_per_side"])
        self.cash -= total_cost
        self.positions[ticker] = {
            "quantity": quantity, "entry": price_gbp, "cost": total_cost,
            "stop": price_gbp * (1 - stop_pct), "high_water": price_gbp,
            "opened": str(date.today()),
        }
        self.state["cash"] = self.cash
        return True

    def update_trailing_stop(self, ticker, current_price_gbp, atr_pct):
        position = self.positions.get(ticker)
        if not position or current_price_gbp <= 0 or atr_pct <= 0:
            return None
        position["high_water"] = max(float(position.get("high_water", position["entry"])),
                                     current_price_gbp)
        candidate = position["high_water"] * (1 - CONFIG["trailing_atr_multiple"] * atr_pct)
        position["stop"] = max(float(position["stop"]), candidate)
        return float(position["stop"])

    def sell(self, ticker, price_gbp, reason):
        position = self.positions.pop(ticker, None)
        if not position:
            return False
        gross = float(position["quantity"]) * price_gbp
        proceeds = gross * (1 - CONFIG["cost_per_side"])
        pnl = proceeds - float(position["cost"])
        self.cash += proceeds
        self.state.setdefault("trades", []).append({
            "date": str(date.today()), "ticker": ticker,
            "entry": round(float(position["entry"]), 4),
            "exit": round(price_gbp, 4),
            "quantity": round(float(position["quantity"]), 6),
            "pnl": round(pnl, 2), "reason": reason,
        })
        self.state["cash"] = self.cash
        return True


def _simulate_backtest(x):
    cash, quantity, stop, high_water = 10000.0, 0.0, None, None
    values = []
    fee = CONFIG["cost_per_side"]
    for i in range(1, len(x)):
        previous, row = x.iloc[i - 1], x.iloc[i]
        op, hi, lo, cl = map(float, (row["Open"], row["High"], row["Low"], row["Close"]))
        if quantity > 0:
            if lo <= stop:
                exit_price = min(op, stop) * (1 - fee)
                cash += quantity * exit_price
                quantity, stop, high_water = 0.0, None, None
            else:
                high_water = max(float(high_water), hi)
                stop = max(float(stop), high_water - CONFIG["trailing_atr_multiple"] * float(previous["atr"]))
                if cl < float(previous["ema_slow"]):
                    cash += quantity * cl * (1 - fee)
                    quantity, stop, high_water = 0.0, None, None

        cross_up = False
        if i >= 2:
            before_previous = x.iloc[i - 2]
            cross_up = (previous["ema_fast"] > previous["ema_slow"]
                        and before_previous["ema_fast"] <= before_previous["ema_slow"])
        bullish = previous["ema_slow"] > previous["ema_trend"]
        entry_ok = (quantity == 0 and bullish and cross_up
                    and CONFIG["rsi_min"] <= float(previous["rsi"]) <= CONFIG["rsi_max"])
        if entry_ok:
            entry_price = op * (1 + fee)
            budget = cash * CONFIG["max_position_fraction"]
            quantity = budget / entry_price
            cash -= quantity * entry_price
            stop = entry_price - CONFIG["initial_atr_multiple"] * float(previous["atr"])
            high_water = entry_price
        values.append(cash + quantity * cl)
    curve = pd.Series(values, index=x.index[1:])
    if curve.empty:
        raise ValueError("Not enough data to calculate backtest.")
    peak = curve.cummax()
    max_dd = float(((curve / peak) - 1).min() * 100)
    return curve, max_dd


def run_backtest(df):
    x = indicators(df)
    if len(x) < 260:
        raise ValueError("At least 260 valid trading days are required for V2 backtesting.")
    split = int(len(x) * 0.70)
    full_curve, full_dd = _simulate_backtest(x)
    train_curve, _ = _simulate_backtest(x.iloc[:split].copy())
    test_curve, test_dd = _simulate_backtest(x.iloc[split - 1:].copy())
    return {
        "return_pct": (float(full_curve.iloc[-1]) / 10000 - 1) * 100,
        "buy_hold_pct": (float(x["Close"].iloc[-1]) / float(x["Close"].iloc[0]) - 1) * 100,
        "max_drawdown_pct": full_dd,
        "train_return_pct": (float(train_curve.iloc[-1]) / 10000 - 1) * 100,
        "test_return_pct": (float(test_curve.iloc[-1]) / 10000 - 1) * 100,
        "test_max_drawdown_pct": test_dd,
        "equity_curve": full_curve,
        "train_end_date": str(x.index[split - 1].date()),
        "test_start_date": str(x.index[split].date()),
    }

