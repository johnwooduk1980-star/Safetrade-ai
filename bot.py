from __future__ import annotations

import json
import os
import tempfile
import threading
import weakref
from datetime import date
from pathlib import Path

import pandas as pd
import yfinance as yf

from research.revisioned_json_store import _exclusive_file_lock, _fsync_parent_directory
from research.fx_timestamp_alignment import align_fx_observations

STATE_FILE = Path(__file__).with_name("paper_state.json")
DEFAULT_WATCHLIST = ["VUSA.L", "VUAG.L", "MSFT", "AAPL"]
# All PaperBroker objects in one process share this lock. The persisted
# revision lock remains responsible for coordinating separate processes.
_PAPER_BROKER_LEDGER_LOCK = threading.RLock()
_PAPER_BROKER_INSTANCES = {}


def _sync_shared_paper_cash(state, cash):
    """Keep broker cash views coherent for one shared in-process account dict."""
    for broker in tuple(_PAPER_BROKER_INSTANCES.get(id(state), ())):
        if broker.state is state:
            broker.cash = cash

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


def load_state():
    if STATE_FILE.exists():
        state = json.loads(STATE_FILE.read_text())
        # The research dashboard now stores an explicit revision envelope.
        # Keep this legacy reader compatible with that format so research
        # scripts cannot mistake the envelope metadata for account fields.
        if "_store_revision" in state or "_store_state" in state:
            revision = state.get("_store_revision")
            payload = state.get("_store_state")
            if (
                isinstance(revision, bool)
                or not isinstance(revision, int)
                or revision < 1
                or not isinstance(payload, dict)
            ):
                raise ValueError("Persisted paper-state revision envelope is malformed.")
            state = payload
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
    """Persist a valid legacy paper-state object without clobbering envelopes."""
    if not isinstance(state, dict):
        raise ValueError("Paper state must be a dictionary.")
    destination = Path(STATE_FILE)
    destination.parent.mkdir(parents=True, exist_ok=True)
    lock_path = destination.with_name(destination.name + ".lock")
    # Use the same OS lock as RevisionedJsonStore so the envelope check and
    # legacy write cannot race a dashboard compare-and-swap operation.
    with _exclusive_file_lock(lock_path):
        if destination.exists():
            existing = json.loads(destination.read_text(encoding="utf-8"))
            if isinstance(existing, dict) and (
                "_store_revision" in existing or "_store_state" in existing
            ):
                raise RuntimeError(
                    "Refusing legacy save_state write to a revisioned paper account; "
                    "use the revisioned session adapter."
                )
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=str(destination.parent),
                prefix=f".{destination.name}.", suffix=".tmp", delete=False
            ) as handle:
                temporary_path = Path(handle.name)
                json.dump(state, handle, indent=2, allow_nan=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, destination)
            temporary_path = None
            # Match the revisioned dashboard store: after atomic replacement,
            # sync the parent directory on POSIX. If this fails, replacement
            # may already be visible; callers must reload before retrying.
            _fsync_parent_directory(destination, 0)
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass


def _normalise_columns(df):
    if isinstance(df.columns, pd.MultiIndex):
        if "Close" in df.columns.get_level_values(0):
            df.columns = df.columns.get_level_values(0)
        elif "Close" in df.columns.get_level_values(-1):
            df.columns = df.columns.get_level_values(-1)
    return df


def _completed_daily_candles(df, ticker, now=None):
    """Keep completed exchange sessions and reject history over one session stale."""
    import exchange_calendars as xcals

    symbol = str(ticker).upper()
    if symbol.endswith(".L"):
        calendar_name = "XLON"
    elif symbol in {"MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "TSLA",
                    "SPY", "QQQ", "GLD", "TLT"}:
        calendar_name = "XNYS"
    else:
        raise ValueError(
            f"No verified exchange-calendar mapping for {ticker}; refusing to assume XNYS."
        )
    calendar = xcals.get_calendar(calendar_name)
    now_utc = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    if now_utc.tzinfo is None:
        now_utc = now_utc.tz_localize("UTC")
    else:
        now_utc = now_utc.tz_convert("UTC")

    start = (now_utc - pd.Timedelta(days=14)).date().isoformat()
    end = now_utc.date().isoformat()
    sessions = calendar.sessions_in_range(start, end)
    completed = [
        session for session in sessions
        if calendar.session_close(session) <= now_utc
    ]
    if not completed:
        raise ValueError(f"No completed {calendar_name} exchange session is available.")

    latest_completed = completed[-1]

    # Keep the full historical series, but only retain rows that correspond to
    # actual exchange sessions whose close has passed. A short lookback is used
    # only to identify the latest completed session, never to truncate history.
    candle_dates = [pd.Timestamp(value).date() for value in df.index]
    keep = []
    for day in candle_dates:
        session = pd.Timestamp(day)
        if not calendar.is_session(session):
            keep.append(False)
        else:
            keep.append(calendar.session_close(session) <= now_utc)
    filtered = df.loc[keep].copy()
    if filtered.empty:
        raise ValueError(f"No completed daily candles available for {ticker}.")

    last_date = pd.Timestamp(filtered.index[-1]).date()
    if not calendar.is_session(pd.Timestamp(last_date)):
        raise ValueError(f"Latest daily candle for {ticker} is not an exchange session.")
    last_session = calendar.date_to_session(pd.Timestamp(last_date), direction="none")
    age_sessions = max(0, len(calendar.sessions_in_range(last_session, latest_completed)) - 1)
    if age_sessions > 1:
        raise ValueError(
            f"Daily price history for {ticker} is stale by {age_sessions} completed sessions."
        )
    return filtered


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
    if df.empty:
        raise ValueError("Price history contains no complete OHLC candles.")
    for column in required:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    values = df[required].to_numpy(dtype=float)
    if not __import__("numpy").isfinite(values).all() or (values <= 0).any():
        raise ValueError("Price history contains non-finite or non-positive OHLC values.")
    invalid_ohlc = (
        (df["High"] < df[["Open", "Close", "Low"]].max(axis=1))
        | (df["Low"] > df[["Open", "Close", "High"]].min(axis=1))
    )
    if invalid_ohlc.any():
        raise ValueError("Price history contains inconsistent OHLC candles.")
    if df.index.has_duplicates:
        raise ValueError("Price history contains duplicate candle timestamps.")
    if not df.index.is_monotonic_increasing:
        raise ValueError("Price history candle timestamps are not chronological.")
    df = _completed_daily_candles(df, ticker)
    if len(df) < CONFIG["trend_ema"] + 10:
        raise ValueError("At least 210 daily candles are required for the 200-day trend filter.")
    return df


def price_in_gbp(ticker, quote_price):
    try:
        currency = yf.Ticker(ticker).fast_info.get("currency")
    except Exception:
        currency = None
    if not currency:
        # Do not infer LSE quote currency from the .L suffix: many LSE
        # instruments are quoted in GBp, and treating pence as pounds creates
        # a 100x valuation error. Fail closed when metadata is unavailable.
        if ticker.upper() in {"MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "TSLA"}:
            currency = "USD"
        else:
            raise ValueError(f"Could not determine quote currency for {ticker}.")
    raw_currency = str(currency).strip()
    currency = raw_currency.upper()
    price = float(quote_price)
    if not pd.notna(price) or not __import__("math").isfinite(price) or price <= 0:
        raise ValueError(f"Invalid price for {ticker}.")
    # Yahoo Finance uses the mixed-case code GBp for pence and GBP for pounds.
    # Preserve that distinction before normalising other currency codes.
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
    valid_fx = fx["Close"].dropna()
    if valid_fx.empty:
        raise ValueError("Foreign-exchange history contains no valid closing rate.")
    last_timestamp = pd.Timestamp(valid_fx.index[-1])
    now = pd.Timestamp.now(tz=last_timestamp.tz) if last_timestamp.tz is not None else pd.Timestamp.now().tz_localize(None)
    age_seconds = (now - last_timestamp).total_seconds()
    if age_seconds < 0 or age_seconds > 7 * 24 * 60 * 60:
        raise ValueError("Foreign-exchange rate is stale or future-dated.")
    rate = float(valid_fx.iloc[-1])
    if not pd.notna(rate) or not __import__("math").isfinite(rate) or rate <= 0:
        raise ValueError("Invalid foreign-exchange rate.")
    return price * rate



def latest_session_ohlc_in_gbp(ticker, prices):
    """Convert the latest completed daily OHLC candle to GBP using point-in-time FX."""
    if not isinstance(prices, pd.DataFrame) or prices.empty:
        raise ValueError("Completed price history is required for GBP conversion.")
    required = ("Open", "High", "Low", "Close")
    if any(column not in prices.columns for column in required):
        raise ValueError("Latest session is missing one or more OHLC values.")
    try:
        currency = yf.Ticker(ticker).fast_info.get("currency")
    except Exception:
        currency = None
    if not currency:
        if ticker.upper() in {"MSFT", "AAPL", "NVDA", "AMZN", "GOOGL", "GOOG", "META", "TSLA"}:
            currency = "USD"
        else:
            raise ValueError(f"Could not determine quote currency for {ticker}.")
    raw_currency = str(currency).strip()
    code = raw_currency.upper()
    row = prices.iloc[-1]
    raw_quotes = [row[key] for key in required]
    if any(isinstance(value, (bool, __import__("numpy").bool_)) for value in raw_quotes):
        raise ValueError("Latest session OHLC prices must be finite positive numbers.")
    try:
        quotes = {key.lower(): float(row[key]) for key in required}
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Latest session OHLC prices must be finite positive numbers.") from exc
    if not all(pd.notna(value) and __import__("math").isfinite(value) and value > 0
               for value in quotes.values()):
        raise ValueError("Latest session contains invalid OHLC prices.")
    if raw_currency == "GBp" or code in {"GBX", "GBXP"}:
        factor = 0.01
    elif code == "GBP":
        factor = 1.0
    else:
        fx_tickers = {"USD": "USDGBP=X", "EUR": "EURGBP=X",
                      "CAD": "CADGBP=X", "AUD": "AUDGBP=X"}
        if code not in fx_tickers:
            raise ValueError(f"Unsupported quote currency: {code}")
        fx = yf.download(fx_tickers[code], period="10d", interval="1d",
                         auto_adjust=True, progress=False, threads=False)
        if fx.empty:
            raise ValueError(f"Could not retrieve {code}/GBP exchange rate.")
        fx = _normalise_columns(fx)
        if "Close" not in fx.columns:
            raise ValueError("FX history has no closing-rate column.")
        observations = fx["Close"].dropna().rename("rate").reset_index()
        observations.columns = ["timestamp", "rate"]
        asset_time = pd.Timestamp(prices.index[-1])
        if asset_time.tzinfo is None:
            asset_time = asset_time.tz_localize("UTC")
        else:
            asset_time = asset_time.tz_convert("UTC")
        fx_times = pd.DatetimeIndex(pd.to_datetime(observations["timestamp"]))
        if fx_times.tz is None:
            observations["timestamp"] = fx_times.tz_localize("UTC")
        else:
            observations["timestamp"] = fx_times.tz_convert("UTC")
        # Daily FX Close is only known after that FX session ends. Exclude
        # the same-date observation so an opening fill cannot use future FX.
        fx_known_at_open = asset_time - pd.Timedelta(nanoseconds=1)
        aligned = align_fx_observations(
            pd.DatetimeIndex([fx_known_at_open]), observations, max_age="4D"
        )
        factor = float(aligned.loc[0, "rate"])
        if not __import__("math").isfinite(factor) or factor <= 0:
            raise ValueError("Aligned FX conversion rate is invalid.")
    converted = {key: value * factor for key, value in quotes.items()}
    if not all(__import__("math").isfinite(value) and value > 0
               for value in converted.values()):
        raise ValueError("GBP-converted OHLC values are invalid.")
    if (converted["high"] < max(converted["open"], converted["low"], converted["close"])
            or converted["low"] > min(converted["open"], converted["high"], converted["close"])):
        raise ValueError("GBP-converted OHLC candle is inconsistent.")
    return converted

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

    # ADX trend-strength filter for balanced-growth entries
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
    try:
        raw_values = (equity, cash, entry_price, stop_distance, fee,
                      CONFIG["risk_per_trade"], CONFIG["max_position_fraction"])
        if any(isinstance(v, bool) for v in raw_values):
            return 0.0
        values = tuple(float(v) for v in raw_values)
        if not all(__import__("math").isfinite(v) for v in values):
            return 0.0
        equity, cash, entry_price, stop_distance, fee, risk_fraction, position_fraction = values
    except (TypeError, ValueError, OverflowError, KeyError):
        return 0.0
    if (equity <= 0 or cash <= 0 or entry_price <= 0 or stop_distance <= 0
            or fee < 0 or fee >= 1 or risk_fraction <= 0 or risk_fraction > 1
            or position_fraction <= 0 or position_fraction > 1):
        return 0.0
    stop_price = entry_price - stop_distance
    if stop_price <= 0:
        return 0.0
    risk_budget = equity * risk_fraction
    per_share_risk = stop_distance + entry_price * fee + stop_price * fee
    if (not all(__import__("math").isfinite(v)
                for v in (risk_budget, per_share_risk)) or per_share_risk <= 0):
        return 0.0
    qty_risk = risk_budget / per_share_risk
    qty_cap = (equity * position_fraction) / entry_price
    qty_cash = cash / (entry_price * (1 + fee))
    if not all(__import__("math").isfinite(v) for v in (qty_risk, qty_cap, qty_cash)):
        return 0.0
    quantity = min(qty_risk, qty_cap, qty_cash)
    return max(0.0, quantity)


class PaperBroker:
    """In-memory paper ledger; all instances serialize mutations process-wide.

    The shared lock protects multiple dashboard components that may construct
    separate brokers over the same state dictionary. RevisionedJsonStore still
    provides the independent cross-process stale-write boundary.
    """

    def __init__(self, state):
        if not isinstance(state, dict):
            raise ValueError("Paper state must be a dictionary.")
        raw_cash = state.get("cash")
        if isinstance(raw_cash, bool):
            raise ValueError("Paper cash must be a finite non-negative number.")
        try:
            cash = float(raw_cash)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Paper cash must be a finite non-negative number.")
        if not __import__("math").isfinite(cash) or cash < 0:
            raise ValueError("Paper cash must be a finite non-negative number.")
        positions = state.get("positions")
        if not isinstance(positions, dict):
            raise ValueError("Paper positions must be a dictionary.")
        self.state = state
        self.cash = cash
        self.positions = positions
        self._ledger_lock = _PAPER_BROKER_LEDGER_LOCK
        _PAPER_BROKER_INSTANCES.setdefault(id(state), weakref.WeakSet()).add(self)

    def _cash_ledger_valid(self):
        """Reject corrupted or divergent cash views before any broker mutation.

        A tiny tolerance permits floating-point rounding only; it must never
        mask a meaningful difference between the in-memory and persisted cash.
        """
        import math
        if (not isinstance(self.positions, dict)
                or self.state.get("positions") is not self.positions):
            return False
        raw_cash = self.cash
        raw_state_cash = self.state.get("cash")
        if isinstance(raw_cash, bool) or isinstance(raw_state_cash, bool):
            return False
        try:
            cash = float(raw_cash)
            state_cash = float(raw_state_cash)
        except (TypeError, ValueError, OverflowError):
            return False
        return (
            math.isfinite(cash) and math.isfinite(state_cash)
            and cash >= 0 and state_cash >= 0
            and math.isclose(cash, state_cash, rel_tol=1e-12, abs_tol=0.0)
        )

    def equity(self):
        """Return a consistent marked-to-market snapshot under the shared ledger lock."""
        with self._ledger_lock:
            return self._equity_unlocked()

    def _equity_unlocked(self):
        """Value the paper ledger; caller must hold the shared ledger lock."""
        import math
        if not self._cash_ledger_valid():
            raise RuntimeError(
                "Equity unavailable: paper cash or positions ledger is inconsistent."
            )
        if isinstance(self.cash, bool):
            raise RuntimeError("Equity unavailable: paper cash balance is invalid.")
        try:
            cash = float(self.cash)
        except (TypeError, ValueError, OverflowError) as exc:
            raise RuntimeError("Equity unavailable: paper cash balance is invalid.") from exc
        if not math.isfinite(cash) or cash < 0:
            raise RuntimeError("Equity unavailable: paper cash balance is invalid.")
        total = cash
        if (not isinstance(self.positions, dict)
                or self.state.get("positions") is not self.positions):
            raise RuntimeError("Equity unavailable: paper positions ledger is malformed or detached.")
        for ticker, position in self.positions.items():
            try:
                if not isinstance(position, dict):
                    raise ValueError("Position record must be a dictionary.")
                raw_quantity = position.get("quantity")
                if isinstance(raw_quantity, bool):
                    raise ValueError("Position quantity cannot be boolean.")
                quantity = float(raw_quantity)
                if not __import__("math").isfinite(quantity) or quantity <= 0:
                    raise ValueError("Position quantity must be finite and positive.")
                quote = float(load_prices(ticker)["Close"].iloc[-1])
                current_gbp = price_in_gbp(ticker, quote)
                if not __import__("math").isfinite(current_gbp) or current_gbp <= 0:
                    raise ValueError("Invalid converted market price.")
                position_value = quantity * current_gbp
                if not math.isfinite(position_value) or position_value <= 0:
                    raise ValueError("Marked position value must be finite and positive.")
                total += position_value
                if not math.isfinite(total):
                    raise ValueError("Account equity overflowed its finite numeric range.")
            except Exception as exc:
                raise RuntimeError(
                    f"Equity unavailable: cannot value {ticker} using current market/FX data. "
                    "Risk checks and new entries must be blocked until data is restored."
                ) from exc
        return total

    def _risk_locked(self, equity=None):
        # Validate every persisted/configured risk input before changing state.
        # Buy passes one market/FX valuation snapshot through both the risk
        # decision and sizing so a second quote read cannot fail or drift.
        import math
        today = str(date.today())
        if equity is None:
            equity = self.equity()
        if isinstance(equity, bool) or not math.isfinite(float(equity)) or float(equity) <= 0:
            raise ValueError("Risk check requires finite, positive account equity.")

        try:
            peak_raw = self.state.get("peak_equity", equity)
            day_raw = self.state.get("day_start_equity", equity)
            daily_limit_raw = CONFIG["daily_loss_limit"]
            drawdown_limit_raw = CONFIG["max_drawdown"]
            if any(isinstance(value, bool) for value in
                   (peak_raw, day_raw, daily_limit_raw, drawdown_limit_raw)):
                raise ValueError("Boolean risk values are invalid.")
            peak_value = float(peak_raw)
            day_value = float(day_raw)
            daily_limit = float(daily_limit_raw)
            drawdown_limit = float(drawdown_limit_raw)
        except (TypeError, ValueError, OverflowError, KeyError) as exc:
            raise ValueError("Invalid persisted or configured risk-check values.") from exc

        if (not all(math.isfinite(value) for value in
                    (peak_value, day_value, daily_limit, drawdown_limit))
                or peak_value <= 0 or day_value <= 0
                or not 0 <= daily_limit <= 1
                or not 0 <= drawdown_limit <= 1):
            raise ValueError("Risk-check values must be finite and within valid bounds.")
        if not isinstance(self.state.get("locked", False), bool):
            raise ValueError("Persisted risk-lock flag must be boolean.")

        current_equity = float(equity)
        new_day = self.state.get("day") != today
        day_start = current_equity if new_day else day_value
        peak = max(peak_value, current_equity)
        # Both denominators are already validated as strictly positive.
        # Flooring them at £1 understates percentage losses on sub-pound
        # paper accounts and can incorrectly leave the risk lock open.
        daily_loss = (day_start - current_equity) / day_start
        drawdown = (peak - current_equity) / peak
        locked = False if new_day else self.state.get("locked", False)
        if daily_loss >= daily_limit or drawdown >= drawdown_limit:
            locked = True

        self.state["day"] = today
        self.state["day_start_equity"] = day_start
        self.state["peak_equity"] = peak
        self.state["locked"] = locked
        return locked

    def buy(self, ticker, price_gbp, stop_pct):
        """Serialize paper entries against the shared in-memory cash ledger."""
        with self._ledger_lock:
            return self._buy_unlocked(ticker, price_gbp, stop_pct)

    def _buy_unlocked(self, ticker, price_gbp, stop_pct):
        # Validate every caller-controlled value and fee before risk checks or
        # account mutation. bool is rejected explicitly (bool is an int in Python).
        if isinstance(price_gbp, bool) or isinstance(stop_pct, bool):
            return False
        try:
            price = float(price_gbp)
            stop_fraction = float(stop_pct)
            fee = float(CONFIG["cost_per_side"])
        except (TypeError, ValueError, OverflowError, KeyError):
            return False
        if (not isinstance(ticker, str) or not ticker.strip()
                or not __import__("math").isfinite(price)
                or not __import__("math").isfinite(stop_fraction)
                or not __import__("math").isfinite(fee)
                or price <= 0 or stop_fraction <= 0 or stop_fraction >= 1
                or fee < 0 or fee >= 1
                or not isinstance(self.positions, dict)
                or ticker in self.positions):
            return False

        # Validate sizing configuration before _risk_locked(), which updates
        # daily/peak risk metadata. A rejected entry must not mutate account
        # risk state merely because the sizing configuration is malformed.
        try:
            risk_raw = CONFIG["risk_per_trade"]
            allocation_raw = CONFIG["max_position_fraction"]
            if isinstance(risk_raw, bool) or isinstance(allocation_raw, bool):
                return False
            risk_fraction = float(risk_raw)
            allocation_fraction = float(allocation_raw)
        except (TypeError, ValueError, OverflowError, KeyError):
            return False
        if (not __import__("math").isfinite(risk_fraction)
                or not __import__("math").isfinite(allocation_fraction)
                or not 0 < risk_fraction <= 1
                or not 0 < allocation_fraction <= 1):
            return False

        if not self._cash_ledger_valid():
            return False
        # One consistent valuation snapshot drives risk checks and sizing.
        # Re-fetching market/FX data after _risk_locked() mutates risk metadata
        # could otherwise fail or return a different equity value mid-entry.
        equity = self.equity()
        if not __import__("math").isfinite(float(equity)) or equity <= 0:
            return False
        if self._risk_locked(equity):
            return False
        stop_distance = price * stop_fraction
        quantity = _risk_sized_quantity(equity, self.cash, price, stop_distance, fee)
        if not __import__("math").isfinite(float(quantity)) or quantity <= 0:
            return False
        gross = quantity * price
        total_cost = gross * (1 + fee)
        new_cash = self.cash - total_cost
        stop_price = price * (1 - stop_fraction)
        if (not all(__import__("math").isfinite(float(v))
                    for v in (gross, total_cost, new_cash, stop_price))
                or gross <= 0 or total_cost <= 0 or new_cash < 0
                or stop_price <= 0):
            return False

        # Commit the complete position and cash ledger only after all checks.
        position = {
            "quantity": quantity, "entry": price, "cost": total_cost,
            "stop": stop_price, "high_water": price,
            "opened": str(date.today()),
        }
        previous_cash = self.cash
        try:
            self.positions[ticker] = position
            self.cash = max(0.0, new_cash)
            self.state["cash"] = self.cash
            _sync_shared_paper_cash(self.state, self.cash)
        except BaseException:
            # A failed state-adapter write must not leave a half-committed buy.
            self.positions.pop(ticker, None)
            self.cash = previous_cash
            self.state["cash"] = previous_cash
            _sync_shared_paper_cash(self.state, previous_cash)
            raise
        return True

    def update_trailing_stop(self, ticker, current_price_gbp, atr_pct):
        """Serialize stop updates with buys and sells on the shared account."""
        with self._ledger_lock:
            return self._update_trailing_stop_unlocked(
                ticker, current_price_gbp, atr_pct
            )

    def _update_trailing_stop_unlocked(self, ticker, current_price_gbp, atr_pct):
        if not isinstance(ticker, str) or not ticker.strip():
            return None
        # Validate inputs and the complete position before changing either
        # high-water or stop. Corrupt state must not be partially repaired.
        if isinstance(current_price_gbp, bool) or isinstance(atr_pct, bool):
            return None
        try:
            current_price = float(current_price_gbp)
            atr_fraction = float(atr_pct)
            multiple = float(CONFIG["trailing_atr_multiple"])
        except (TypeError, ValueError, OverflowError, KeyError):
            return None
        if (not all(__import__("math").isfinite(v)
                    for v in (current_price, atr_fraction, multiple))
                or current_price <= 0 or atr_fraction <= 0
                or multiple <= 0 or multiple * atr_fraction >= 1
                or not isinstance(self.positions, dict)
                or self.state.get("positions") is not self.positions):
            return None
        if not self._cash_ledger_valid():
            return None
        position = self.positions.get(ticker)
        if not isinstance(position, dict):
            return None
        try:
            entry = float(position["entry"])
            old_high = float(position.get("high_water", entry))
            old_stop = float(position["stop"])
            quantity = float(position["quantity"])
            cost = float(position["cost"])
        except (KeyError, TypeError, ValueError, OverflowError):
            return None
        numeric_fields = ("entry", "high_water", "stop", "quantity", "cost")
        if (any(isinstance(position.get(k), bool) for k in numeric_fields if k in position)
                or not all(__import__("math").isfinite(v)
                           for v in (entry, old_high, old_stop, quantity, cost))
                or entry <= 0 or old_high < entry or old_stop <= 0
                or quantity <= 0 or cost < 0):
            return None
        new_high = max(old_high, current_price)
        candidate = new_high * (1 - multiple * atr_fraction)
        new_stop = max(old_stop, candidate)
        if not all(__import__("math").isfinite(v) for v in (new_high, candidate, new_stop)):
            return None
        position["high_water"] = new_high
        position["stop"] = new_stop
        return new_stop

    def sell(self, ticker, price_gbp, reason):
        """Serialize exits with entries to protect the shared paper ledger."""
        with self._ledger_lock:
            return self._sell_unlocked(ticker, price_gbp, reason)

    def _sell_unlocked(self, ticker, price_gbp, reason):
        if not isinstance(ticker, str) or not ticker.strip():
            return False
        # Validate every trade field before touching the ledger. Trade history
        # must remain serialisable and useful for audit/recovery.
        if not isinstance(reason, str) or not reason.strip():
            return False
        if isinstance(price_gbp, bool):
            return False
        try:
            exit_price = float(price_gbp)
        except (TypeError, ValueError, OverflowError):
            return False
        if not __import__("math").isfinite(exit_price) or exit_price <= 0:
            return False
        if not self._cash_ledger_valid() or not isinstance(self.positions, dict):
            return False
        position = self.positions.get(ticker)
        if not isinstance(position, dict):
            return False
        # Prepare the complete ledger entry before mutating any account state.
        try:
            if any(isinstance(position.get(key), bool) for key in ("quantity", "entry", "cost")):
                return False
            quantity = float(position["quantity"])
            entry = float(position["entry"])
            cost = float(position["cost"])
            fee = float(CONFIG["cost_per_side"])
            if (not all(__import__("math").isfinite(v) for v in (quantity, entry, cost, fee))
                    or quantity <= 0 or entry <= 0 or cost < 0 or fee < 0 or fee >= 1):
                return False
            gross = quantity * exit_price
            proceeds = gross * (1 - fee)
            pnl = proceeds - cost
            trade = {
                "date": str(date.today()), "ticker": ticker,
                "entry": round(entry, 4),
                "exit": round(exit_price, 4),
                "quantity": quantity,  # Preserve fractional execution precision in the audit ledger.
                "pnl": round(pnl, 2), "reason": reason,
            }
            new_cash = self.cash + proceeds
            trades = self.state.get("trades")
            if trades is None:
                trades = []
            if not isinstance(trades, list):
                return False
            # Existing history is part of the transaction's durable ledger.
            # Reject malformed rows and JSON values before closing a position;
            # otherwise persistence can fail after the in-memory sell commits.
            required_trade_fields = {"date", "ticker", "entry", "exit", "quantity", "pnl", "reason"}
            for row in trades:
                if not isinstance(row, dict) or not required_trade_fields.issubset(row):
                    return False
                if (not isinstance(row["date"], str) or not row["date"]
                        or not isinstance(row["ticker"], str) or not row["ticker"]
                        or not isinstance(row["reason"], str) or not row["reason"]
                        or any(isinstance(row[key], bool) for key in ("entry", "exit", "quantity", "pnl"))):
                    return False
                try:
                    numeric_row = [float(row[key]) for key in ("entry", "exit", "quantity", "pnl")]
                except (TypeError, ValueError, OverflowError):
                    return False
                if not all(__import__("math").isfinite(value) for value in numeric_row):
                    return False
            try:
                json.dumps(trades, allow_nan=False)
            except (TypeError, ValueError, OverflowError):
                return False
            if not all(__import__("math").isfinite(v) for v in (gross, proceeds, pnl, new_cash)):
                return False
        except (KeyError, TypeError, ValueError, OverflowError):
            return False
        # Commit only after every ledger destination has been validated.
        previous_cash = self.cash
        previous_trades = self.state.get("trades")
        previous_trade_rows = list(trades)
        try:
            self.positions.pop(ticker)
            self.cash = new_cash
            trades.append(trade)
            self.state["trades"] = trades
            self.state["cash"] = self.cash
            _sync_shared_paper_cash(self.state, self.cash)
        except BaseException:
            # Restore every in-memory ledger view if a destination rejects
            # the commit (for example, an interrupted state-adapter write).
            self.positions[ticker] = position
            self.cash = previous_cash
            trades[:] = previous_trade_rows
            if previous_trades is None:
                self.state.pop("trades", None)
            else:
                self.state["trades"] = previous_trades
            self.state["cash"] = previous_cash
            _sync_shared_paper_cash(self.state, previous_cash)
            raise
        return True


def _simulate_backtest(x):
    """Long-only daily-bar simulation; prior completed candle signals, next-open fills."""
    # Historical execution must fail closed on malformed market data. Validate
    # the complete input frame before any simulated position or cash mutation.
    required_ohlc = ["Open", "High", "Low", "Close"]
    if not isinstance(x, pd.DataFrame) or x.empty:
        raise ValueError("Backtest input must be a non-empty DataFrame.")
    missing = [column for column in required_ohlc if column not in x.columns]
    if missing:
        raise ValueError(f"Backtest input is missing OHLC columns: {', '.join(missing)}.")
    if x.index.has_duplicates:
        raise ValueError("Backtest candle timestamps must be unique.")
    if not x.index.is_monotonic_increasing:
        raise ValueError("Backtest candle timestamps must be chronological.")
    try:
        ohlc = x[required_ohlc].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Backtest OHLC values must be numeric.") from exc
    if not __import__("numpy").isfinite(ohlc).all() or (ohlc <= 0).any():
        raise ValueError("Backtest OHLC values must be finite and positive.")
    opens, highs, lows, closes = ohlc.T
    if ((highs < __import__("numpy").maximum.reduce([opens, lows, closes]))
            | (lows > __import__("numpy").minimum.reduce([opens, highs, closes]))).any():
        raise ValueError("Backtest OHLC candles have inconsistent high/low geometry.")
    cash, quantity, stop, high_water = 10000.0, 0.0, None, None
    values, closed_trades = [], []
    fee = CONFIG["cost_per_side"]
    entry_cost = None

    for i in range(1, len(x)):
        previous, row = x.iloc[i - 1], x.iloc[i]
        op, hi, lo, cl = map(float, (row["Open"], row["High"], row["Low"], row["Close"]))
        exited_this_bar = False

        if quantity > 0:
            # A strategy exit derived from the previous completed candle is
            # known before today's session, so it executes at today's open.
            exit_condition = (float(previous["ema_fast"]) < float(previous["ema_slow"])
                              or float(previous["Close"]) < float(previous["ema_fast"])
                              or float(previous["rsi"]) < CONFIG["rsi_exit"])
            if exit_condition:
                proceeds = quantity * op * (1 - fee)
                closed_trades.append(proceeds - float(entry_cost))
                cash += proceeds
                quantity, stop, high_water, entry_cost = 0.0, None, None, None
                exited_this_bar = True
            elif lo <= stop:
                # A gap below the stop receives the open; otherwise the stop.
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
                equity_before = cash
                quantity = _risk_sized_quantity(
                    equity_before, cash, fill, stop_distance, fee
                )
                if quantity > 0:
                    entry_cost = quantity * fill * (1 + fee)
                    cash -= entry_cost
                    stop = fill - stop_distance
                    high_water = fill
                    # The entry-day low is observable after the open fill.
                    # Enforce the newly established stop on that same bar.
                    if lo <= stop:
                        stop_fill = min(op, float(stop))
                        proceeds = quantity * stop_fill * (1 - fee)
                        closed_trades.append(proceeds - float(entry_cost))
                        cash += proceeds
                        quantity, stop, high_water, entry_cost = 0.0, None, None, None
                        exited_this_bar = True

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

# Research-only regression trigger: validate latest paper-ledger test suite.
# Research-only CI sync: include the latest equity cash validation regression.
# Research-only regression: run tiny-balance and strict cash-ledger tests.
# Research-only regression: verify serialized concurrent paper entries.
# Research-only CI trigger: deterministic concurrent cash competition test.
