from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path

import pandas as pd
import yfinance as yf

from market_data_validation import DataRejected, build_signal, calculate_indicators, reconcile_ohlc, validate_market_calendar, validate_ohlc
from independent_market_data import fetch_dated_usd_gbp_rate, fetch_ohlc_history
from transaction_store import (atomic_write_json, commit_state, financial_state_digest, load_transactional_state, state_digest)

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
    "rsi_exit": 40,
    "trend_slope_lookback": 20,
    "initial_atr_multiple": 2.5,
    "trailing_atr_multiple": 3.0,
    "cost_per_side": 0.001,
}


def _default_state():
    return {
        "starting_cash": 50.0, "cash": 50.0, "positions": {}, "trades": [],
        "watchlist": DEFAULT_WATCHLIST, "day_start_equity": 50.0,
        "day": str(date.today()), "peak_equity": 50.0, "locked": False,
    }


def load_state():
    state = load_transactional_state(STATE_FILE, default={})
    original_hash = state_digest(state)
    defaults = _default_state()
    changed = False
    for key, value in defaults.items():
        if key not in state:
            state[key] = value.copy() if isinstance(value, (dict, list)) else value
            changed = True
    if not STATE_FILE.exists():
        # Initial account creation is an atomic replacement, not an in-place write.
        atomic_write_json(STATE_FILE, state)
    elif changed:
        # Persist legacy defaults under the same revision guard used by broker writes.
        commit_state(
            STATE_FILE,
            state,
            operation="account_schema_normalization",
            expected_before_hash=original_hash,
        )
    return state


def save_state(state):
    # Dashboard metadata may be saved only if the account ledger has not changed
    # in another session. Financial fields are preserved from the latest disk copy.
    commit_state(
        STATE_FILE,
        state,
        operation="dashboard_state_update",
        expected_financial_hash=financial_state_digest(state),
    )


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
        raise DataRejected(f"DATA REJECTED: no price history returned for {ticker}.")
    df = _normalise_columns(df)
    required = ["Open", "High", "Low", "Close"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise DataRejected(f"DATA REJECTED: missing price columns for {ticker}: {', '.join(missing)}")
    # Do not drop, repair, or silently skip incomplete candles.
    df = validate_ohlc(df, ticker, minimum_candles=250)
    validate_market_calendar(df, ticker)
    return df



def load_secondary_prices(ticker, period="2y"):
    """Load independently sourced adjusted OHLC for cross-vendor reconciliation."""
    years = int(str(period).removesuffix("y")) if str(period).endswith("y") else 2
    start = (pd.Timestamp.now(tz="UTC").tz_localize(None) - pd.DateOffset(years=years)).date()
    secondary = fetch_ohlc_history(ticker, start=start)
    return validate_ohlc(secondary, ticker, minimum_candles=250)




def load_reconciled_prices(ticker, period="2y"):
    """Return primary history only after independent full-OHLC reconciliation."""
    primary = load_prices(ticker, period=period)
    secondary = load_secondary_prices(ticker, period=period)
    reconcile_ohlc(primary, secondary, ticker=ticker)
    return primary, secondary



def price_in_gbp(ticker, quote_price, quote_date=None):
    """Convert using a dated same-session FX close; never use an undated spot rate."""
    try:
        currency = yf.Ticker(ticker).fast_info.get("currency")
    except Exception:
        currency = None
    if not currency:
        if ticker.upper().endswith(".L"):
            currency = "GBp"
        elif ticker.upper() in {"MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "TSLA"}:
            currency = "USD"
        else:
            raise DataRejected(f"DATA REJECTED: quote currency unavailable for {ticker}.")
    raw_currency = str(currency).strip()
    currency = raw_currency.upper()
    price = float(quote_price)
    if not pd.notna(price) or not __import__("math").isfinite(price) or price <= 0:
        raise DataRejected(f"DATA REJECTED: invalid price for {ticker}.")
    if raw_currency == "GBp" or currency in {"GBX", "GBXP"}:
        return price / 100.0
    if currency == "GBP":
        return price
    if currency != "USD":
        raise DataRejected(f"DATA REJECTED: unsupported quote currency {currency} for {ticker}.")
    if quote_date is None:
        raise DataRejected(f"DATA REJECTED: dated FX session required for {ticker}.")
    session = pd.Timestamp(quote_date).tz_localize(None).normalize()
    rate = fetch_dated_usd_gbp_rate(session)
    return price * rate


def indicators(df):
    """Shared EMA/RSI/ATR calculations; ADX retained for legacy diagnostics only."""
    x = calculate_indicators(df)
    x = x.rename(columns={
        "ema_20": "ema_fast",
        "ema_50": "ema_slow",
        "ema_200": "ema_trend",
        "rsi_14": "rsi",
        "atr_14": "atr",
    })
    slope_lookback = CONFIG["trend_slope_lookback"]
    x["ema_trend_rising"] = x["ema_trend"] > x["ema_trend"].shift(slope_lookback)

    # ADX remains a legacy reporting/backtest diagnostic; it is not an entry gate.
    true_range = pd.concat([
        (x["High"] - x["Low"]).abs(),
        (x["High"] - x["Close"].shift(1)).abs(),
        (x["Low"] - x["Close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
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


def make_signal(df, ticker=None, secondary_close=None, secondary_ohlc=None):
    """Balanced-growth signal; no signal without fully validated independent data."""
    if not ticker:
        return {
            "signal": "DATA REJECTED",
            "reason": "DATA REJECTED: ticker identity required for market-calendar validation",
            "status": "DATA REJECTED",
        }
    result = build_signal(df, ticker=ticker, secondary_close=secondary_close, secondary_ohlc=secondary_ohlc)
    if result.get("status") != "VALID":
        return result
    close = float(result["close"])
    atr = float(result["atr_14"])
    return {
        **result,
        "rsi": float(result["rsi_14"]),
        "atr_pct": atr / close,
        "stop_pct": (2.5 * atr) / close,
        "trend": (
            "BULLISH"
            if result["ema_20"] > result["ema_50"] > result["ema_200"]
            and close > result["ema_200"]
            else "NOT BULLISH"
        ),
        "adx": float("nan"),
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
        self._revision_financial_hash = financial_state_digest(state)

    def _persist_candidate(self, candidate, operation):
        commit_state(
            STATE_FILE,
            candidate,
            operation=operation,
            expected_financial_hash=self._revision_financial_hash,
            replace_financial=True,
        )
        self.state.clear()
        self.state.update(candidate)
        self.cash = float(self.state["cash"])
        self.positions = self.state["positions"]
        self._revision_financial_hash = financial_state_digest(self.state)

    def equity(self):
        """Return marked-to-market GBP equity; never disguise stale prices as live values."""
        total = self.cash
        for ticker, position in self.positions.items():
            try:
                history, _ = load_reconciled_prices(ticker)
                quote = float(history["Close"].iloc[-1])
                current_gbp = price_in_gbp(ticker, quote, history.index[-1])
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
        before = copy.deepcopy(self.state)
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
        if self.state != before:
            self._persist_candidate(copy.deepcopy(self.state), "risk_state_update")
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
        candidate = copy.deepcopy(self.state)
        gross = quantity * price_gbp
        total_cost = gross * (1 + CONFIG["cost_per_side"])
        candidate["cash"] = float(candidate["cash"]) - total_cost
        candidate.setdefault("positions", {})[ticker] = {
            "quantity": quantity, "entry": price_gbp, "cost": total_cost,
            "stop": price_gbp * (1 - stop_pct), "high_water": price_gbp,
            "opened": str(date.today()),
        }
        self._persist_candidate(candidate, f"BUY:{ticker}")
        return True

    def update_trailing_stop(self, ticker, current_price_gbp, atr_pct):
        position = self.positions.get(ticker)
        if (not position or not __import__("math").isfinite(float(current_price_gbp))
                or not __import__("math").isfinite(float(atr_pct))
                or current_price_gbp <= 0 or atr_pct <= 0):
            return None
        updated = copy.deepcopy(self.state)
        candidate_position = updated["positions"][ticker]
        candidate_position["high_water"] = max(
            float(candidate_position.get("high_water", candidate_position["entry"])),
            current_price_gbp,
        )
        candidate_stop = candidate_position["high_water"] * (
            1 - CONFIG["trailing_atr_multiple"] * atr_pct
        )
        candidate_position["stop"] = max(float(candidate_position["stop"]), candidate_stop)
        if candidate_position != position:
            self._persist_candidate(updated, f"TRAILING_STOP:{ticker}")
        return float(self.positions[ticker]["stop"])

    def sell(self, ticker, price_gbp, reason):
        if not __import__("math").isfinite(float(price_gbp)) or price_gbp <= 0:
            raise ValueError("Sell price must be a finite positive GBP value.")
        position = self.positions.get(ticker)
        if not position:
            return False
        candidate = copy.deepcopy(self.state)
        position = candidate["positions"].pop(ticker)
        gross = float(position["quantity"]) * price_gbp
        proceeds = gross * (1 - CONFIG["cost_per_side"])
        pnl = proceeds - float(position["cost"])
        candidate["cash"] = float(candidate["cash"]) + proceeds
        candidate.setdefault("trades", []).append({
            "date": str(date.today()), "ticker": ticker,
            "entry": round(float(position["entry"]), 4),
            "exit": round(price_gbp, 4),
            "quantity": round(float(position["quantity"]), 6),
            "pnl": round(pnl, 2), "reason": reason,
        })
        self._persist_candidate(candidate, f"SELL:{ticker}")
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
                                  or float(previous["Close"]) < float(previous["ema_slow"])
                                  or float(previous["rsi"]) < CONFIG["rsi_exit"])
                if exit_condition:
                    proceeds = quantity * op * (1 - fee)
                    closed_trades.append(proceeds - float(entry_cost))
                    cash += proceeds
                    quantity, stop, high_water, entry_cost = 0.0, None, None, None
                    exited_this_bar = True

        aligned = (float(previous["ema_slow"]) > float(previous["ema_trend"])
                   and float(previous["ema_fast"]) > float(previous["ema_slow"])
                   and float(previous["Close"]) > float(previous["ema_trend"]))
        entry_ok = (quantity == 0 and not exited_this_bar and aligned
                    and CONFIG["rsi_min"] <= float(previous["rsi"]) <= CONFIG["rsi_max"])
        if entry_ok:
            fill = op
            stop_distance = CONFIG["initial_atr_multiple"] * float(previous["atr"])
            if stop_distance > 0 and fill > 0:
                equity_before = cash
                quantity = _risk_sized_quantity(
                    equity_before, cash, fill, stop_distance, fee
                )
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

