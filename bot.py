from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import date
from pathlib import Path

import pandas as pd
import yfinance as yf

STATE_FILE = Path(__file__).with_name("paper_state.json")
DEFAULT_WATCHLIST = ["VUSA.L", "VUAG.L", "MSFT", "AAPL"]
CONFIG = {
    "risk_per_trade": 0.005,
    "max_position_fraction": 0.20,
    "daily_loss_limit": 0.01,
    "max_drawdown": 0.05,
    "fast_ema": 20,
    "slow_ema": 50,
    "trend_ema": 200,
    "rsi_period": 14,
    "atr_period": 14,
    "rsi_min": 45,
    "rsi_max": 68,
    "adx_period": 14,
    "min_adx": 20.0,
    "rsi_exit": 45,
    "trend_slope_lookback": 20,
    "initial_atr_multiple": 2.0,
    "trailing_atr_multiple": 3.0,
    "cost_per_side": 0.001,
}


# Process-local revision token is refreshed on every load and successful commit.
# Keep its file identity too: tests, tools and isolated dashboard instances may
# point STATE_FILE at different files within the same Python process.
# A stale Streamlit session using the same file is still rejected by compare-and-swap.
_STATE_REVISION = None
_STATE_REVISION_FILE = None


def load_state():
    """Load the real paper-account payload, including legacy plain-JSON accounts."""
    global _STATE_REVISION, _STATE_REVISION_FILE
    from research.revisioned_json_store import RevisionedJsonStore

    state, _STATE_REVISION = RevisionedJsonStore(STATE_FILE).read()
    _STATE_REVISION_FILE = STATE_FILE
    defaults = {
        "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
        "watchlist": DEFAULT_WATCHLIST, "day_start_equity": 50.0,
        "day": str(date.today()), "peak_equity": 50.0, "locked": False,
        "applied_transactions": {},
    }
    for key, value in defaults.items():
        state.setdefault(key, value.copy() if isinstance(value, (dict, list)) else value)
    return state


def save_state(state):
    """Commit one complete account snapshot through the idempotent coordinator.

    The request ID is a deterministic hash of the intended account snapshot.
    If the process exits after replacement but before the UI receives success,
    loading/retrying the same snapshot finds the durable ledger entry and does
    not apply the account mutation twice. Legacy plain-JSON paper_state.json is
    read transparently and upgraded atomically on its first successful save.
    """
    global _STATE_REVISION, _STATE_REVISION_FILE
    from research.revisioned_json_store import RevisionedJsonStore
    from research.transaction_commit import commit_transaction

    if not isinstance(state, dict):
        raise ValueError("Paper account state must be a JSON object.")
    account = {key: value for key, value in state.items()
               if key != "applied_transactions"}
    store = RevisionedJsonStore(STATE_FILE)
    latest, latest_revision = store.read()
    # A process-local revision belongs to exactly one state file. When a
    # different path is selected, initialise from that file's own revision;
    # never carry a revision from another account/test fixture across paths.
    if _STATE_REVISION_FILE != STATE_FILE:
        _STATE_REVISION = latest_revision
        _STATE_REVISION_FILE = STATE_FILE
    latest_account = {key: value for key, value in latest.items()
                      if key != "applied_transactions"}
    if latest_revision == _STATE_REVISION and latest_account == account:
        # Avoid writing a new revision for an identical snapshot. This also
        # prevents deterministic IDs from suppressing a legitimate later
        # return to an earlier account state.
        state.clear()
        state.update(latest)
        _STATE_REVISION = latest_revision
        result = {"local_saved": True, "backup": None, "backup_error": None,
                  "transaction_status": "already_committed",
                  "transaction_id": None, "revision": _STATE_REVISION}
        try:
            from s3_backup import backup_state_file
            result["backup"] = backup_state_file(STATE_FILE)
        except Exception as exc:
            result["backup_error"] = f"{type(exc).__name__}: {exc}"
        return result

    request = {
        "operation": "replace_paper_account_snapshot",
        "base_revision": _STATE_REVISION,
        "snapshot": account,
    }
    encoded = json.dumps(request, sort_keys=True, separators=(",", ":"), allow_nan=False)
    transaction_id = "account-snapshot-" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def replace_account(working):
        ledger = working.get("applied_transactions", {})
        working.clear()
        working.update(account)
        working["applied_transactions"] = ledger

    committed = commit_transaction(
        store, state, _STATE_REVISION, transaction_id, request, replace_account
    )
    persisted = committed["state"]
    state.clear()
    state.update(persisted)
    _STATE_REVISION = committed["revision"]

    result = {"local_saved": True, "backup": None, "backup_error": None,
              "transaction_status": committed["status"],
              "transaction_id": transaction_id,
              "revision": _STATE_REVISION}
    try:
        from s3_backup import backup_state_file
        result["backup"] = backup_state_file(STATE_FILE)
    except Exception as exc:
        result["backup_error"] = f"{type(exc).__name__}: {exc}"
    return result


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
    raw_currency = str(currency).strip()
    currency = raw_currency.upper()
    price = float(quote_price)
    if not pd.notna(price) or not __import__("math").isfinite(price) or price <= 0:
        raise ValueError(f"Invalid price for {ticker}.")
    if raw_currency == "GBp" or currency in {"GBX", "GBXP"}:
        return price / 100.0
    if currency == "GBP":
        return price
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
    slope_lookback = CONFIG["trend_slope_lookback"]
    x["ema_trend_rising"] = x["ema_trend"] > x["ema_trend"].shift(slope_lookback)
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
    up_move = x["High"].diff()
    down_move = -x["Low"].diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    period = CONFIG["adx_period"]
    adx_atr = true_range.ewm(alpha=1 / period, adjust=False).mean()
    plus_di = 100 * plus_dm.ewm(alpha=1 / period, adjust=False).mean() / adx_atr.replace(0, float("nan"))
    minus_di = 100 * minus_dm.ewm(alpha=1 / period, adjust=False).mean() / adx_atr.replace(0, float("nan"))
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, float("nan"))
    x["adx"] = dx.ewm(alpha=1 / period, adjust=False).mean()
    return x.dropna()


def make_signal(df):
    """Balanced-growth signal using established trend alignment, not a one-day crossover."""
    x = indicators(df)
    if len(x) < 2:
        raise ValueError("Not enough data to calculate indicators.")
    last = x.iloc[-1]
    bullish = (last["ema_slow"] > last["ema_trend"]
               and last["ema_fast"] > last["ema_slow"]
               and last["Close"] > last["ema_trend"]
               and bool(last["ema_trend_rising"]))
    exit_condition = (last["ema_fast"] < last["ema_slow"]
                      or last["Close"] < last["ema_fast"]
                      or last["rsi"] < CONFIG["rsi_exit"])
    trend_strength_ok = float(last["adx"]) >= CONFIG["min_adx"]
    if (bullish and trend_strength_ok
            and CONFIG["rsi_min"] <= last["rsi"] <= CONFIG["rsi_max"]):
        signal, reason = "BUY", "Rising 200-day trend, bullish EMA alignment, RSI confirmation and ADX filter"
    elif exit_condition:
        signal, reason = "SELL", "Trend or momentum exit condition"
    else:
        signal, reason = "HOLD", "No confirmed balanced-growth entry or exit"
    stop_pct = min(0.15, max(0.03, CONFIG["initial_atr_multiple"] * float(last["atr_pct"])))
    return {
        "signal": signal, "rsi": float(last["rsi"]), "stop_pct": stop_pct,
        "atr_pct": float(last["atr_pct"]),
        "adx": float(last["adx"]),
        "trend": "BULLISH" if bullish else "NOT BULLISH", "reason": reason,
    }


def _risk_sized_quantity(equity, cash, entry_price, stop_distance, fee):
    """Shared fee-aware sizing for paper execution and historical simulation."""
    values = (equity, cash, entry_price, stop_distance, fee)
    if not all(__import__("math").isfinite(float(v)) for v in values):
        return 0.0
    if equity <= 0 or cash <= 0 or entry_price <= 0 or stop_distance <= 0 or fee < 0 or fee >= 1:
        return 0.0
    stop_price = entry_price - stop_distance
    if stop_price <= 0:
        return 0.0
    risk_budget = equity * CONFIG["risk_per_trade"]
    per_share_risk = stop_distance + entry_price * fee + stop_price * fee
    if per_share_risk <= 0:
        return 0.0
    qty_risk = risk_budget / per_share_risk
    qty_cap = (equity * CONFIG["max_position_fraction"]) / entry_price
    qty_cash = cash / (entry_price * (1 + fee))
    return max(0.0, min(qty_risk, qty_cap, qty_cash))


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
                quantity = float(position["quantity"])
                if not __import__("math").isfinite(current_gbp) or current_gbp <= 0:
                    raise ValueError("Invalid converted market price.")
                total += quantity * current_gbp
            except Exception as exc:
                raise RuntimeError(
                    f"Equity unavailable: cannot value {ticker} using current market/FX data. "
                    "Risk checks and new entries must be blocked until data is restored."
                ) from exc
        return total

    def _risk_locked(self):
        import math

        today = str(date.today())
        try:
            equity = float(self.equity())
        except (TypeError, ValueError, OverflowError):
            self.state["locked"] = True
            return True
        if not math.isfinite(equity) or equity < 0:
            self.state["locked"] = True
            return True

        if self.state.get("day") != today:
            self.state["day"] = today
            self.state["day_start_equity"] = equity
            self.state["locked"] = False
        try:
            previous_peak = float(self.state.get("peak_equity", equity))
            day_start_raw = float(self.state.get("day_start_equity", equity))
        except (TypeError, ValueError, OverflowError):
            self.state["locked"] = True
            return True
        if (not math.isfinite(previous_peak) or not math.isfinite(day_start_raw)
                or previous_peak <= 0 or day_start_raw <= 0):
            self.state["locked"] = True
            return True

        peak = max(previous_peak, equity)
        self.state["peak_equity"] = peak
        # Use a near-zero denominator guard, not a £1 floor: the latter
        # materially overstates losses on small paper accounts.
        denominator_floor = 1e-12
        daily_loss = (day_start_raw - equity) / max(day_start_raw, denominator_floor)
        drawdown = (peak - equity) / max(peak, denominator_floor)
        if daily_loss >= CONFIG["daily_loss_limit"] or drawdown >= CONFIG["max_drawdown"]:
            self.state["locked"] = True
        return bool(self.state.get("locked"))

    def buy(self, ticker, price_gbp, stop_pct):
        if (self._risk_locked() or ticker in self.positions
                or not __import__("math").isfinite(float(price_gbp))
                or not __import__("math").isfinite(float(stop_pct))
                or price_gbp <= 0 or stop_pct <= 0 or stop_pct >= 1):
            return False
        equity = self.equity()
        stop_distance = price_gbp * stop_pct
        fee = float(CONFIG["cost_per_side"])
        quantity = _risk_sized_quantity(equity, self.cash, price_gbp, stop_distance, fee)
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
        # Validate every input and derived ledger value before removing the
        # position. A bad quote or corrupted position must never destroy a
        # holding or write NaN/negative cash into the paper account.
        import math

        position = self.positions.get(ticker)
        if not isinstance(position, dict):
            return False
        if isinstance(price_gbp, bool):
            return False
        try:
            exit_price = float(price_gbp)
            fee = float(CONFIG["cost_per_side"])
            quantity = float(position["quantity"])
            entry_price = float(position["entry"])
            entry_cost = float(position["cost"])
            cash = float(self.cash)
        except (KeyError, TypeError, ValueError, OverflowError):
            return False
        values = (exit_price, fee, quantity, entry_price, entry_cost, cash)
        if not all(math.isfinite(value) for value in values):
            return False
        if (exit_price <= 0 or fee < 0 or fee >= 1 or quantity <= 0
                or entry_price <= 0 or entry_cost < 0 or cash < 0):
            return False

        gross = quantity * exit_price
        proceeds = gross * (1 - fee)
        pnl = proceeds - entry_cost
        new_cash = cash + proceeds
        if not all(math.isfinite(value) for value in (gross, proceeds, pnl, new_cash)):
            return False
        if proceeds < 0 or new_cash < 0:
            return False
        trades = self.state.setdefault("trades", [])
        if not isinstance(trades, list):
            return False
        try:
            reason_text = str(reason)
            trade_record = {
                "date": str(date.today()), "ticker": ticker,
                "entry": round(entry_price, 4),
                "exit": round(exit_price, 4),
                "quantity": round(quantity, 6),
                "pnl": round(pnl, 2), "reason": reason_text,
            }
        except (TypeError, ValueError, OverflowError):
            return False

        # Mutate only after all calculations and ledger structures validate.
        self.positions.pop(ticker)
        self.cash = new_cash
        trades.append(trade_record)
        self.state["cash"] = self.cash
        return True


def _simulate_backtest(x):
    """Long-only daily-bar simulation; prior completed candle signals, next-open fills."""
    cash, quantity, stop, high_water = 10000.0, 0.0, None, None
    values, closed_trades = [], []
    fee = CONFIG["cost_per_side"]
    entry_cost = None
    for i in range(1, len(x)):
        previous, row = x.iloc[i - 1], x.iloc[i]
        op, hi, lo, cl = map(float, (row["Open"], row["High"], row["Low"], row["Close"]))
        exited_this_bar = False
        if quantity > 0:
            if lo <= stop:
                fill = min(op, float(stop))
                proceeds = quantity * fill * (1 - fee)
                closed_trades.append(proceeds - float(entry_cost))
                cash += proceeds
                quantity, stop, high_water, entry_cost = 0.0, None, None, None
                exited_this_bar = True
            else:
                high_water = max(float(high_water), hi)
                candidate = high_water - CONFIG["trailing_atr_multiple"] * float(previous["atr"])
                stop = max(float(stop), candidate)
                exit_condition = (float(previous["ema_fast"]) < float(previous["ema_slow"])
                                  or float(previous["Close"]) < float(previous["ema_fast"])
                                  or float(previous["rsi"]) < CONFIG["rsi_exit"])
                if exit_condition:
                    proceeds = quantity * op * (1 - fee)
                    closed_trades.append(proceeds - float(entry_cost))
                    cash += proceeds
                    quantity, stop, high_water, entry_cost = 0.0, None, None, None
                    exited_this_bar = True
        aligned = (float(previous["ema_slow"]) > float(previous["ema_trend"])
                   and float(previous["ema_fast"]) > float(previous["ema_slow"])
                   and float(previous["Close"]) > float(previous["ema_trend"])
                   and bool(previous["ema_trend_rising"]))
        entry_ok = (quantity == 0 and not exited_this_bar and aligned
                    and float(previous["adx"]) >= CONFIG["min_adx"]
                    and CONFIG["rsi_min"] <= float(previous["rsi"]) <= CONFIG["rsi_max"])
        if entry_ok:
            fill = op
            stop_distance = CONFIG["initial_atr_multiple"] * float(previous["atr"])
            if stop_distance > 0 and fill > 0:
                quantity = _risk_sized_quantity(cash, cash, fill, stop_distance, fee)
                if quantity > 0:
                    entry_cost = quantity * fill * (1 + fee)
                    cash -= entry_cost
                    stop = fill - stop_distance
                    high_water = fill
        values.append(cash + quantity * cl)
    if quantity > 0:
        final_close = float(x.iloc[-1]["Close"])
        proceeds = quantity * final_close * (1 - fee)
        closed_trades.append(proceeds - float(entry_cost))
        values[-1] = cash + proceeds
    curve = pd.Series(values, index=x.index[1:], dtype=float)
    if curve.empty:
        raise ValueError("Not enough data to calculate backtest.")
    peak = curve.cummax()
    max_dd = float(((curve / peak) - 1).min() * 100)
    return curve, max_dd, closed_trades


def _trade_stats(trades):
    wins = [p for p in trades if p > 0]
    losses = [p for p in trades if p < 0]
    gross_profit = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (float("inf") if gross_profit > 0 else 0.0)
    return {
        "trade_count": len(trades),
        "win_rate_pct": (len(wins) / len(trades) * 100) if trades else 0.0,
        "profit_factor": profit_factor,
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
    }


def run_backtest(df):
    x = indicators(df)
    if len(x) < 260:
        raise ValueError("At least 260 valid trading days are required for V7 backtesting.")
    split = int(len(x) * 0.70)
    full_curve, full_dd, full_trades = _simulate_backtest(x)
    train_curve, train_dd, train_trades = _simulate_backtest(x.iloc[:split].copy())
    test_curve, test_dd, test_trades = _simulate_backtest(x.iloc[split - 1:].copy())
    full_stats = _trade_stats(full_trades)
    train_stats = _trade_stats(train_trades)
    test_stats = _trade_stats(test_trades)
    return {
        "return_pct": (float(full_curve.iloc[-1]) / 10000 - 1) * 100,
        "buy_hold_pct": (float(x["Close"].iloc[-1]) / float(x["Close"].iloc[0]) - 1) * 100,
        "max_drawdown_pct": full_dd,
        "train_return_pct": (float(train_curve.iloc[-1]) / 10000 - 1) * 100,
        "train_max_drawdown_pct": train_dd,
        "train_buy_hold_pct": (float(x["Close"].iloc[split - 1]) / float(x["Close"].iloc[0]) - 1) * 100,
        "test_return_pct": (float(test_curve.iloc[-1]) / 10000 - 1) * 100,
        "test_max_drawdown_pct": test_dd,
        "test_buy_hold_pct": (float(x["Close"].iloc[-1]) / float(x["Close"].iloc[split - 1]) - 1) * 100,
        "equity_curve": full_curve,
        "train_end_date": str(x.index[split - 1].date()),
        "test_start_date": str(x.index[split].date()),
        "full_stats": full_stats,
        "train_stats": train_stats,
        "test_stats": test_stats,
    }
