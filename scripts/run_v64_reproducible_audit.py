from __future__ import annotations

import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import exchange_calendars as xcals
import yfinance as yf
import bot
from bot import CONFIG, DEFAULT_WATCHLIST, _normalise_columns, indicators, _risk_sized_quantity, _simulate_backtest, run_backtest
from research.market_data_reliability import exchange_calendar_for
from research.v64_audit_reference import (
    ohlc_range_violation, ohlc_valid_with_float_tolerance, reference_indicators,
)

OUT = Path("test-results/v64")
OUT.mkdir(parents=True, exist_ok=True)
INITIAL_NATIVE = 10000.0

# Frozen from the original V64 report. A source-data revision must not silently
# move these boundaries; the audit fails if a boundary cannot be reproduced.
OOS_STARTS = {
    "VUSA.L": "2023-12-12",
    "VUAG.L": "2024-09-04",
    "MSFT": "2023-12-08",
    "AAPL": "2023-12-08",
}
OHLC = ["Open", "High", "Low", "Close"]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def normalized_daily_frame(frame: pd.DataFrame) -> pd.DataFrame:
    result = _normalise_columns(frame.copy())
    index = pd.DatetimeIndex(pd.to_datetime(result.index))
    # Preserve the provider's displayed session date; these are daily bars,
    # not intraday timestamps.
    if index.tz is not None:
        index = index.tz_localize(None)
    result.index = index.normalize()
    result.index.name = "source_date"
    return result


def valid_ohlc(row) -> bool:
    return ohlc_valid_with_float_tolerance(row)


def _currency_metadata(ticker: str) -> dict:
    try:
        fast = yf.Ticker(ticker).fast_info
        currency = fast.get("currency")
        return {
            "quote_currency": str(currency) if currency else None,
            "currency_metadata_status": "provider_returned_currency" if currency else "currency_unresolved",
        }
    except Exception as exc:
        return {
            "quote_currency": None,
            "currency_metadata_status": "currency_lookup_failed",
            "currency_metadata_error": type(exc).__name__,
        }


def download_pair(ticker: str) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    started = datetime.now(timezone.utc).isoformat()
    unadjusted = yf.download(
        ticker, period="10y", interval="1d", auto_adjust=False,
        actions=True, progress=False, threads=False, timeout=30,
    )
    unadjusted_done = datetime.now(timezone.utc).isoformat()
    adjusted_started = datetime.now(timezone.utc).isoformat()
    adjusted = yf.download(
        ticker, period="10y", interval="1d", auto_adjust=True,
        actions=True, progress=False, threads=False, timeout=30,
    )
    adjusted_done = datetime.now(timezone.utc).isoformat()
    if unadjusted is None or unadjusted.empty or adjusted is None or adjusted.empty:
        raise RuntimeError(f"Missing adjusted or unadjusted source data for {ticker}")
    unadjusted = normalized_daily_frame(unadjusted)
    adjusted = normalized_daily_frame(adjusted)
    return unadjusted, adjusted, {
        "unadjusted_download_started_utc": started,
        "unadjusted_download_completed_utc": unadjusted_done,
        "adjusted_download_started_utc": adjusted_started,
        "adjusted_download_completed_utc": adjusted_done,
        "provider": "Yahoo Finance via yfinance",
        "period": "10y",
        "interval": "1d",
        "adjusted_request_auto_adjust": True,
        "unadjusted_request_auto_adjust": False,
        "actions_requested": True,
    }


def session_date_set(calendar, start, end) -> set[str]:
    sessions = calendar.sessions_in_range(pd.Timestamp(start), pd.Timestamp(end))
    return {pd.Timestamp(value).date().isoformat() for value in sessions}


def adjustment_diagnostic(adjusted_row, raw_row) -> dict:
    if raw_row is None:
        return {"adjustment_classification": "unadjusted_comparison_missing", "adjustment_factors_uniform": None}
    raw_valid = valid_ohlc(raw_row)
    adjusted_valid = valid_ohlc(adjusted_row)
    ratios = []
    for name in OHLC:
        try:
            raw_value, adjusted_value = float(raw_row[name]), float(adjusted_row[name])
            if not math.isfinite(raw_value) or raw_value == 0:
                ratios = []
                break
            ratios.append(adjusted_value / raw_value)
        except (KeyError, TypeError, ValueError, OverflowError):
            ratios = []
            break
    uniform = bool(ratios) and (max(ratios) - min(ratios) <= max(1e-10, abs(float(np.mean(ratios))) * 1e-8))
    if adjusted_valid and raw_valid:
        if ohlc_range_violation(adjusted_row) > 0:
            classification = "both_valid_with_machine_precision_adjusted_range_rounding"
        else:
            classification = "both_adjusted_and_unadjusted_ohlc_valid"
    elif not adjusted_valid and raw_valid:
        classification = (
            "adjusted_range_anomaly_with_uniform_factor_review_corporate_action"
            if uniform else
            "adjusted_range_anomaly_with_field_specific_factor_mismatch_vendor_adjustment_review"
        )
    elif not raw_valid and adjusted_valid:
        classification = "unadjusted_invalid_adjusted_valid_requires_vendor_action_review"
    else:
        classification = "invalid_ohlc_in_both_adjusted_and_unadjusted_sources"
    return {
        "adjustment_classification": classification,
        "adjustment_factors_uniform": uniform if ratios else None,
        "adjustment_factor_min": min(ratios) if ratios else None,
        "adjustment_factor_max": max(ratios) if ratios else None,
        "unadjusted_ohlc_valid": raw_valid,
    }


def build_observation_audit(ticker, adjusted, unadjusted, calendar, now_utc):
    adjusted_dates = [stamp.date().isoformat() for stamp in adjusted.index]
    raw_lookup = {stamp: row for stamp, row in unadjusted.iterrows()}
    first, last = adjusted.index.min().date(), adjusted.index.max().date()
    expected = session_date_set(calendar, first, last)
    observed_sessions = set()
    duplicate_dates = set(adjusted.index[adjusted.index.duplicated(keep=False)].date.astype(str))
    records = []
    for stamp, row in adjusted.iterrows():
        day = stamp.date().isoformat()
        is_session = calendar.is_session(pd.Timestamp(day))
        if is_session:
            session = calendar.date_to_session(pd.Timestamp(day), direction="none")
            completed = calendar.session_close(session) <= now_utc
        else:
            completed = False
        if is_session:
            observed_sessions.add(day)
        raw_row = raw_lookup.get(stamp)
        diagnostic = adjustment_diagnostic(row, raw_row)
        reasons = []
        if not valid_ohlc(row):
            reasons.append("invalid_adjusted_ohlc")
        if not is_session:
            reasons.append("date_not_in_exchange_calendar")
        if day in duplicate_dates:
            reasons.append("duplicate_session_date")
        if is_session and not completed:
            reasons.append("incomplete_exchange_session")
        volume = row.get("Volume", np.nan)
        try:
            volume_value = float(volume)
        except (TypeError, ValueError, OverflowError):
            volume_value = float("nan")
        if not math.isfinite(volume_value):
            volume_flag = "missing_or_non_numeric"
        elif volume_value == 0:
            volume_flag = "zero"
        elif volume_value <= 1:
            volume_flag = "low_le_one"
        else:
            volume_flag = "positive"
        action_dividend = row.get("Dividends", 0.0)
        action_split = row.get("Stock Splits", 0.0)
        try:
            dividend_value = float(action_dividend) if pd.notna(action_dividend) else 0.0
            split_value = float(action_split) if pd.notna(action_split) else 0.0
            has_action = bool(dividend_value != 0.0 or split_value != 0.0)
        except (TypeError, ValueError, OverflowError):
            has_action = False
        range_violation = ohlc_range_violation(row)
        finite_prices = [
            abs(float(row[name])) for name in OHLC
            if pd.notna(row.get(name)) and math.isfinite(float(row[name]))
        ]
        price_scale = max(finite_prices or [1.0])
        float_tolerance = max(1e-12, price_scale * 1e-12)
        if not math.isfinite(range_violation):
            cause_assessment = (
                "OHLC contains missing or non-finite source values; excluded without repair."
            )
        elif range_violation > float_tolerance:
            if diagnostic.get("unadjusted_ohlc_valid") is False:
                if has_action:
                    cause_assessment = (
                        "Material OHLC range inversion exists in both adjusted and unadjusted "
                        "provider downloads. A same-session corporate-action field is present, "
                        "but the unadjusted row is also invalid, so the action is not established "
                        "as the cause; classify as source/vendor OHLC data invalid."
                    )
                else:
                    cause_assessment = (
                        "Material OHLC range inversion exists in both adjusted and unadjusted "
                        "provider downloads, with no same-session dividend/split event recorded. "
                        "The adjustment transformation is not causal; classify as source/vendor "
                        "OHLC data invalid pending independent venue data."
                    )
            else:
                cause_assessment = (
                    "Adjusted-only OHLC range inversion; inspect per-field adjustment factors "
                    "and corporate-action history before assigning cause."
                )
        elif range_violation > 0:
            cause_assessment = (
                "Range inversion is below the documented 1e-12 relative floating-point tolerance. "
                "Original values are retained unchanged and the row is not excluded solely for "
                "this machine-precision boundary difference."
            )
        else:
            cause_assessment = "No OHLC range inversion detected."
        volume_assessment = (
            "Provider returned zero volume; cannot distinguish no trades from missing vendor "
            "volume without an independent exchange volume feed."
            if volume_flag == "zero" else
            "Provider returned volume of one or less; independent venue-volume confirmation required."
            if volume_flag == "low_le_one" else
            "Provider volume is missing or non-numeric; independent venue-volume confirmation required."
            if volume_flag == "missing_or_non_numeric" else
            "No zero/low-volume flag."
        )
        records.append({
            "ticker": ticker,
            "source_date": day,
            **{f"adjusted_{name.lower()}": row.get(name) for name in OHLC},
            **{f"unadjusted_{name.lower()}": (raw_row.get(name) if raw_row is not None else None) for name in OHLC},
            "volume": volume_value if math.isfinite(volume_value) else None,
            "volume_flag": volume_flag,
            "dividends": action_dividend,
            "stock_splits": action_split,
            "corporate_action_same_session": has_action,
            "adjusted_ohlc_valid": valid_ohlc(row),
            "adjusted_ohlc_exact_range_violation": bool(range_violation > 0),
            "adjusted_ohlc_range_violation_amount": range_violation,
            "adjusted_ohlc_fp_rounding_only": bool(
                math.isfinite(range_violation) and 0 < range_violation <= float_tolerance
            ),
            "anomaly_cause_assessment": cause_assessment,
            "volume_cause_assessment": volume_assessment,
            "is_expected_exchange_session": is_session,
            "is_completed_session": completed,
            "exclusion_reasons": ";".join(reasons),
            "excluded_from_backtest": bool(reasons),
            **diagnostic,
        })
    missing = sorted(expected - observed_sessions)
    unadjusted_observed_sessions = {
        stamp.date().isoformat() for stamp in unadjusted.index
        if calendar.is_session(pd.Timestamp(stamp.date().isoformat()))
    }
    unadjusted_missing = sorted(expected - unadjusted_observed_sessions)
    audit = pd.DataFrame(records)
    excluded = audit.loc[audit["excluded_from_backtest"]].copy()
    range_values = pd.to_numeric(audit["adjusted_ohlc_range_violation_amount"], errors="coerce")
    finite_range_inversions = np.isfinite(range_values.to_numpy(dtype=float)) & (range_values.to_numpy(dtype=float) > 0)
    nonfinite_ohlc = ~np.isfinite(range_values.to_numpy(dtype=float))
    return audit, excluded, {
        "calendar": calendar.name,
        "first_source_date": first.isoformat(),
        "last_source_date": last.isoformat(),
        "expected_session_count": len(expected),
        "observed_expected_session_count": len(observed_sessions),
        "unadjusted_observed_expected_session_count": len(unadjusted_observed_sessions),
        "missing_expected_sessions": missing,
        "missing_expected_sessions_adjusted": missing,
        "missing_expected_sessions_unadjusted": unadjusted_missing,
        "missing_expected_sessions_in_both_sources": sorted(set(missing) & set(unadjusted_missing)),
        "missing_expected_session_count": len(missing),
        "source_rows": len(adjusted),
        "duplicate_session_dates": sorted(duplicate_dates),
        "zero_volume_rows": int((audit["volume_flag"] == "zero").sum()),
        "volume_le_one_rows": int(audit["volume_flag"].isin(["zero", "low_le_one"]).sum()),
        "invalid_adjusted_ohlc_rows": int((~audit["adjusted_ohlc_valid"]).sum()),
        # Keep finite range inversions separate from missing/non-finite OHLC.
        # The legacy flag also marks non-finite rows (their violation is inf),
        # so it must not be presented as a pure range-inversion count.
        "finite_ohlc_range_inversion_rows": int(finite_range_inversions.sum()),
        "nonfinite_ohlc_rows": int(nonfinite_ohlc.sum()),
        "legacy_exact_range_violation_flags_including_nonfinite": int(audit["adjusted_ohlc_exact_range_violation"].sum()),
        "machine_precision_rounding_only_rows": int(audit["adjusted_ohlc_fp_rounding_only"].sum()),
        "adjustment_classification_counts": audit["adjustment_classification"].value_counts(dropna=False).to_dict(),
        "volume_flag_counts": audit["volume_flag"].value_counts(dropna=False).to_dict(),
        "excluded_rows": len(excluded),
        "excluded_row_reasons": {
            reason: int(audit["exclusion_reasons"].str.contains(reason, regex=False).sum())
            for reason in (
                "invalid_adjusted_ohlc", "date_not_in_exchange_calendar",
                "duplicate_session_date", "incomplete_exchange_session",
            )
        },
    }


def simulate_with_dated_ledger(frame, ticker, segment):
    cash, quantity, stop, high_water = INITIAL_NATIVE, 0.0, None, None
    entry_cost = entry_fee = entry_price = entry_date = None
    fee = float(CONFIG["cost_per_side"])
    trades, curve = [], []

    def close_trade(exit_date, exit_price, reason):
        nonlocal cash, quantity, stop, high_water, entry_cost, entry_fee, entry_price, entry_date
        gross = quantity * exit_price
        exit_fee = gross * fee
        proceeds = gross - exit_fee
        net_pnl = proceeds - float(entry_cost)
        trades.append({
            "ticker": ticker, "segment": segment,
            "entry_date": str(pd.Timestamp(entry_date).date()),
            "entry_price": float(entry_price), "quantity": float(quantity),
            "entry_fee": float(entry_fee), "exit_date": str(pd.Timestamp(exit_date).date()),
            "exit_price": float(exit_price), "exit_fee": float(exit_fee),
            "total_fees": float(entry_fee) + float(exit_fee),
            "gross_pnl": float(quantity * (exit_price - entry_price)),
            "net_pnl": float(net_pnl), "exit_reason": reason,
        })
        cash += proceeds
        quantity, stop, high_water = 0.0, None, None
        entry_cost = entry_fee = entry_price = entry_date = None

    for i in range(1, len(frame)):
        previous, row = frame.iloc[i - 1], frame.iloc[i]
        opening, high, low, close = map(float, (row["Open"], row["High"], row["Low"], row["Close"]))
        exited = False
        if quantity > 0:
            exit_signal = (
                float(previous["ema_fast"]) < float(previous["ema_slow"])
                or float(previous["Close"]) < float(previous["ema_fast"])
                or float(previous["rsi"]) < CONFIG["rsi_exit"]
            )
            if exit_signal:
                close_trade(frame.index[i], opening, "prior_close_signal_at_next_open")
                exited = True
            elif low <= stop:
                close_trade(frame.index[i], min(opening, float(stop)),
                            "stop_gap_at_open" if opening < stop else "stop_touched_intraday")
                exited = True
            else:
                high_water = max(float(high_water), high)
                stop = max(float(stop), high_water - CONFIG["trailing_atr_multiple"] * float(previous["atr"]))

        aligned = (
            float(previous["ema_slow"]) > float(previous["ema_trend"])
            and float(previous["ema_fast"]) > float(previous["ema_slow"])
            and float(previous["Close"]) > float(previous["ema_trend"])
            and bool(previous["ema_trend_rising"])
        )
        entry_ok = (
            quantity == 0 and not exited and aligned
            and float(previous["adx"]) >= CONFIG["min_adx"]
            and CONFIG["rsi_min"] <= float(previous["rsi"]) <= CONFIG["rsi_max"]
        )
        if entry_ok:
            distance = CONFIG["initial_atr_multiple"] * float(previous["atr"])
            if distance > 0 and opening > 0:
                quantity = _risk_sized_quantity(cash, cash, opening, distance, fee)
                if quantity > 0:
                    entry_price, entry_date = opening, frame.index[i]
                    entry_fee = quantity * opening * fee
                    entry_cost = quantity * opening + entry_fee
                    cash -= entry_cost
                    stop = opening - distance
                    high_water = opening
                    if low <= stop:
                        close_trade(frame.index[i], min(opening, float(stop)), "entry_day_stop")
        curve.append({
            "ticker": ticker, "segment": segment, "date": str(frame.index[i].date()),
            "equity_native": cash + quantity * close,
            "cash_native": cash, "quantity": quantity, "close_native": close,
        })

    if quantity > 0:
        final_close = float(frame.iloc[-1]["Close"])
        close_trade(frame.index[-1], final_close, "final_close_liquidation")
        if curve:
            curve[-1]["equity_native"] = cash
            curve[-1]["cash_native"] = cash
            curve[-1]["quantity"] = 0.0
    return trades, curve


def max_drawdown(curve_values):
    values = np.asarray(curve_values, dtype=float)
    if not len(values):
        return 0.0
    peaks = np.maximum.accumulate(values)
    return float(((values / peaks) - 1.0).min() * 100.0)


def reconcile_segment(frame, ticker, segment, production_stats=None):
    ledger, curve_rows = simulate_with_dated_ledger(frame, ticker, segment)
    production_curve, production_dd, production_trades = _simulate_backtest(frame)
    custom_curve = pd.Series(
        [row["equity_native"] for row in curve_rows],
        index=frame.index[1:],
        dtype=float,
    )
    custom_pnls = [float(row["net_pnl"]) for row in ledger]
    curve_match = (
        len(custom_curve) == len(production_curve)
        and np.allclose(custom_curve.to_numpy(), production_curve.to_numpy(), rtol=1e-10, atol=1e-8)
    )
    pnl_match = (
        len(custom_pnls) == len(production_trades)
        and np.allclose(custom_pnls, production_trades, rtol=1e-10, atol=1e-8)
    )
    custom_dd = max_drawdown(custom_curve.to_numpy())
    end_custom = float(custom_curve.iloc[-1]) if len(custom_curve) else INITIAL_NATIVE
    end_production = float(production_curve.iloc[-1]) if len(production_curve) else INITIAL_NATIVE
    production_curve_dates = {str(pd.Timestamp(value).date()) for value in production_curve.index}
    ledger_event_dates_present = all(
        trade["entry_date"] in production_curve_dates and trade["exit_date"] in production_curve_dates
        for trade in ledger
    )
    fee_arithmetic_consistent = all(
        math.isclose(
            float(trade["gross_pnl"]) - float(trade["total_fees"]),
            float(trade["net_pnl"]),
            rel_tol=1e-10, abs_tol=1e-8,
        )
        for trade in ledger
    )
    fields = {
        "ticker": ticker, "segment": segment,
        "custom_trade_count": len(ledger),
        "production_trade_count": len(production_trades),
        "trade_count_match": len(ledger) == len(production_trades),
        "per_trade_net_pnl_match_in_order": pnl_match,
        "equity_curve_match": bool(curve_match),
        "custom_ending_equity_native": end_custom,
        "production_ending_equity_native": end_production,
        "ending_equity_match": math.isclose(end_custom, end_production, rel_tol=1e-10, abs_tol=1e-8),
        "custom_max_drawdown_pct": custom_dd,
        "production_max_drawdown_pct": float(production_dd),
        "max_drawdown_match": math.isclose(custom_dd, float(production_dd), rel_tol=1e-9, abs_tol=1e-8),
        "custom_entry_fees": float(sum(t["entry_fee"] for t in ledger)),
        "custom_exit_fees": float(sum(t["exit_fee"] for t in ledger)),
        "custom_total_fees": float(sum(t["total_fees"] for t in ledger)),
        "production_fee_breakdown_exposed": False,
        "production_net_trade_pnl_includes_fees": True,
        "production_trade_execution_dates_exposed": False,
        "ledger_event_dates_are_production_curve_sessions": ledger_event_dates_present,
        "fee_arithmetic_consistent_with_net_pnl": fee_arithmetic_consistent,
        "production_net_trade_pnl_matches_fee_inclusive_ledger": pnl_match,
        "custom_trade_execution_dates": [
            {"entry_date": t["entry_date"], "exit_date": t["exit_date"]} for t in ledger
        ],
        "production_api_limitation": (
            "bot._simulate_backtest returns equity dates and net trade P&L values, "
            "but does not expose per-trade entry/exit dates or a separate fee breakdown."
        ),
    }
    if production_stats is not None:
        stats = production_stats["stats"]
        run_backtest_end = INITIAL_NATIVE * (1.0 + float(production_stats["return_pct"]) / 100.0)
        run_backtest_dd = float(production_stats["max_drawdown_pct"])
        fields["run_backtest_trade_count"] = int(stats["trade_count"])
        fields["run_backtest_trade_count_match"] = int(stats["trade_count"]) == len(ledger)
        fields["run_backtest_ending_equity_native"] = run_backtest_end
        fields["run_backtest_ending_equity_match"] = math.isclose(
            run_backtest_end, end_custom, rel_tol=1e-10, abs_tol=1e-8
        )
        fields["run_backtest_max_drawdown_pct"] = run_backtest_dd
        fields["run_backtest_max_drawdown_match"] = math.isclose(
            run_backtest_dd, custom_dd, rel_tol=1e-9, abs_tol=1e-8
        )
    fields["production_exposed_fields_match"] = all([
        fields["trade_count_match"], fields["per_trade_net_pnl_match_in_order"],
        fields["equity_curve_match"], fields["ending_equity_match"], fields["max_drawdown_match"],
        fields["ledger_event_dates_are_production_curve_sessions"],
        fields["fee_arithmetic_consistent_with_net_pnl"],
        fields.get("run_backtest_trade_count_match", True),
        fields.get("run_backtest_ending_equity_match", True),
        fields.get("run_backtest_max_drawdown_match", True),
    ])
    return fields, ledger, curve_rows


def main():
    now_utc = pd.Timestamp.now(tz="UTC")
    all_summaries, all_trades, all_curves, indicator_rows = [], [], [], []
    source_manifest, missing_rows, excluded_rows, observation_rows, reconciliation_rows = {}, [], [], [], []
    indicator_comparisons = []
    currency_report = {}

    for ticker in DEFAULT_WATCHLIST:
        unadjusted, adjusted, download_meta = download_pair(ticker)
        calendar_name = exchange_calendar_for(ticker)
        calendar = xcals.get_calendar(calendar_name)
        quote = _currency_metadata(ticker)

        raw_path = OUT / f"{ticker.replace('.', '_')}-unadjusted-source.csv"
        adj_path = OUT / f"{ticker.replace('.', '_')}-adjusted-source.csv"
        unadjusted.to_csv(raw_path, index_label="source_date")
        adjusted.to_csv(adj_path, index_label="source_date")

        observations, excluded, calendar_audit = build_observation_audit(
            ticker, adjusted, unadjusted, calendar, now_utc
        )
        # Record both the requested venue code and the library's resolved
        # calendar name. exchange_calendars currently aliases XNAS to XNYS;
        # the audit must not silently label the requested venue as XNYS.
        calendar_audit["calendar_requested"] = calendar_name
        calendar_audit["calendar_library_resolved"] = calendar.name
        observations.to_csv(OUT / f"{ticker.replace('.', '_')}-source-observations.csv", index=False)
        excluded.to_csv(OUT / f"{ticker.replace('.', '_')}-excluded-rows.csv", index=False)
        observation_rows.append(observations)
        excluded_rows.append(excluded)
        missing_union = sorted(
            set(calendar_audit["missing_expected_sessions_adjusted"])
            | set(calendar_audit["missing_expected_sessions_unadjusted"])
        )
        for missing in missing_union:
            missing_rows.append({
                "ticker": ticker, "exchange_calendar": calendar_name, "missing_session": missing,
                "missing_in_adjusted": missing in calendar_audit["missing_expected_sessions_adjusted"],
                "missing_in_unadjusted": missing in calendar_audit["missing_expected_sessions_unadjusted"],
            })

        source_manifest[ticker] = {
            **download_meta,
            **quote,
            "unadjusted_rows": len(unadjusted),
            "adjusted_rows": len(adjusted),
            "unadjusted_file": raw_path.name,
            # These hashes cover the normalized CSV exports created from the
            # provider-returned DataFrames, not the provider's original HTTP bytes.
            # yfinance does not expose the original response payload to this script.
            "unadjusted_normalized_csv_sha256": sha256_file(raw_path),
            "adjusted_file": adj_path.name,
            "adjusted_normalized_csv_sha256": sha256_file(adj_path),
            "raw_unadjusted_provider_payload_sha256": None,
            "raw_adjusted_provider_payload_sha256": None,
            "raw_provider_payload_hash_status": (
                "unavailable: yfinance returns parsed DataFrames; original HTTP response "
                "bytes are not exposed by this acquisition path"
            ),
            "hash_scope": "SHA-256 of UTF-8 normalized CSV serialization written by this audit",
            "calendar_reconciliation": calendar_audit,
        }

        # Backtest inputs are explicitly native quote units. No USD/GBP or
        # GBp/GBP conversion is silently applied to historical OHLC.
        eligible_dates = set(
            observations.loc[~observations["excluded_from_backtest"], "source_date"].astype(str)
        )
        eligible = adjusted.loc[[stamp.date().isoformat() in eligible_dates for stamp in adjusted.index]].copy()
        if eligible.empty:
            raise RuntimeError(f"No eligible completed candles for {ticker}.")
        for name in OHLC:
            eligible[name] = pd.to_numeric(eligible[name], errors="coerce")
        if not np.isfinite(eligible[OHLC].to_numpy(dtype=float)).all():
            raise RuntimeError(f"Non-finite eligible OHLC remains for {ticker}.")

        production_indicators = indicators(eligible)
        independent = reference_indicators(eligible, CONFIG).reindex(production_indicators.index)
        comparison = []
        for column in ("ema_fast", "ema_slow", "ema_trend", "rsi", "atr", "adx"):
            left = production_indicators[column]
            right = independent[column]
            diff = (left - right).abs()
            valid = diff.dropna()
            comparison.append({
                "indicator": column,
                "compared_rows": int(valid.size),
                "max_abs_difference": float(valid.max()) if len(valid) else None,
                "mean_abs_difference": float(valid.mean()) if len(valid) else None,
                "missing_production": int(left.isna().sum()),
                "missing_independent": int(right.isna().sum()),
            })
        indicator_comparisons.append({"ticker": ticker, "comparisons": comparison})
        independent_all = reference_indicators(eligible, CONFIG).reindex(production_indicators.index)
        for stamp in production_indicators.index:
            indicator_rows.append({
                "ticker": ticker, "date": str(stamp.date()),
                **{column: (float(production_indicators.loc[stamp, column]) if pd.notna(production_indicators.loc[stamp, column]) else None)
                   for column in ("ema_fast", "ema_slow", "ema_trend", "rsi", "atr", "adx")},
                **{f"reference_{column}": (float(independent_all.loc[stamp, column]) if pd.notna(independent_all.loc[stamp, column]) else None)
                   for column in ("ema_fast", "ema_slow", "ema_trend", "rsi", "atr", "adx", "atr_wilder")},
            })

        x = indicators(eligible)
        if len(x) < 260:
            raise RuntimeError(f"Insufficient indicator-ready candles for {ticker}: {len(x)}")
        fixed_oos = pd.Timestamp(OOS_STARTS[ticker])
        split = int(x.index.searchsorted(fixed_oos))
        if split <= 0 or split >= len(x) or x.index[split].date() != fixed_oos.date():
            raise RuntimeError(
                f"Frozen OOS start {fixed_oos.date()} is not an eligible indicator date for {ticker}; "
                "refusing to move the out-of-sample boundary."
            )
        production_run = run_backtest(eligible)
        dynamic_split = int(len(x) * 0.70)
        run_backtest_split_alignment = {
            "ticker": ticker,
            "frozen_oos_start": OOS_STARTS[ticker],
            "run_backtest_dynamic_oos_start": production_run["test_start_date"],
            "matches_frozen_oos_start": production_run["test_start_date"] == OOS_STARTS[ticker],
            "note": (
                "run_backtest retains its default 70/30 split. The audit separately "
                "preserves the original frozen OOS date and compares that segment "
                "directly through _simulate_backtest."
            ),
        }
        # Compare both the frozen original segments and run_backtest's own
        # dynamic segments. Dynamic test results are diagnostics, not a
        # replacement for the frozen V64 out-of-sample period.
        segments = [
            ("full", x, {
                "stats": production_run["full_stats"],
                "return_pct": production_run["return_pct"],
                "max_drawdown_pct": production_run["max_drawdown_pct"],
            }),
            ("train_frozen", x.iloc[:split].copy(), None),
            ("out_of_sample_frozen", x.iloc[split - 1:].copy(), None),
            ("run_backtest_train_dynamic", x.iloc[:dynamic_split].copy(), {
                "stats": production_run["train_stats"],
                "return_pct": production_run["train_return_pct"],
                "max_drawdown_pct": production_run["train_max_drawdown_pct"],
            }),
            ("run_backtest_test_dynamic", x.iloc[dynamic_split - 1:].copy(), {
                "stats": production_run["test_stats"],
                "return_pct": production_run["test_return_pct"],
                "max_drawdown_pct": production_run["test_max_drawdown_pct"],
            }),
        ]
        for segment, frame, stats in segments:
            result, trades, curve = reconcile_segment(frame, ticker, segment, stats)
            reconciliation_rows.append(result)
            all_trades.extend(trades)
            all_curves.extend(curve)
            eq = [row["equity_native"] for row in curve]
            all_summaries.append({
                "ticker": ticker,
                "segment": segment,
                "quote_currency": quote.get("quote_currency"),
                "equity_unit": quote.get("quote_currency") or "UNVERIFIED_NATIVE_UNIT",
                "initial_equity_native": INITIAL_NATIVE,
                "source_rows": len(adjusted),
                "eligible_completed_bars": len(eligible),
                "excluded_rows": len(excluded),
                "first_eligible_candle": str(eligible.index.min().date()),
                "last_eligible_candle": str(eligible.index.max().date()),
                "train_end": str(x.index[split - 1].date()),
                "frozen_oos_start": str(x.index[split].date()),
                "trade_count": len(trades),
                "net_pnl_native": float(sum(t["net_pnl"] for t in trades)),
                "ending_equity_native": float(eq[-1]) if eq else INITIAL_NATIVE,
                "max_drawdown_pct": max_drawdown(eq),
                "total_fees_native": float(sum(t["total_fees"] for t in trades)),
                "production_exposed_fields_match": result["production_exposed_fields_match"],
            })
        source_manifest[ticker]["run_backtest_split_alignment"] = run_backtest_split_alignment

        currency = str(quote.get("quote_currency") or "").strip()
        if currency == "GBp" or currency.upper() in {"GBX", "GBXP"}:
            conversion_status = "pence_to_gbp_requires_divide_by_100; unit test added"
        elif currency.upper() == "GBP":
            conversion_status = "GBP_native; no FX conversion required"
        elif currency.upper() == "USD":
            conversion_status = (
                "BLOCKED_FOR_GBP_RESULTS: 10y daily FX OHLC does not establish an "
                "independently verified FX close at each eligible asset candle timestamp. "
                "Production bot.price_in_gbp requires an explicit timezone-aware asset "
                "timestamp and delegates to select_fx_for_asset, which accepts exactly "
                "one matching timestamp and rejects prior, future, duplicate or naive "
                "observations. The selector is wired into the production conversion "
                "path, but this daily provider dataset cannot prove synchronized closes."
            )
        else:
            conversion_status = "BLOCKED: quote currency metadata unresolved or unsupported"
        currency_report[ticker] = {
            **quote,
            "backtest_unit": currency or "UNVERIFIED_NATIVE_UNIT",
            "gbp_conversion_status": conversion_status,
            "fx_policy": "USD conversion requires exactly one FX observation at the exact asset timestamp.",
            "production_fx_policy": (
                "bot.price_in_gbp requires an explicit timezone-aware asset timestamp and "
                "delegates to select_fx_for_asset, which requires exactly one matching "
                "UTC timestamp. Prior-session and same-day-different-time observations "
                "are rejected. USD authorisation remains blocked because the daily FX "
                "provider observations do not independently establish eligible market-close timestamps."
            ),
        }

    pd.DataFrame(indicator_rows).to_csv(OUT / "indicator-comparison.csv", index=False)
    pd.DataFrame(all_trades).to_csv(OUT / "trade-by-trade-ledger.csv", index=False)
    pd.DataFrame(all_curves).to_csv(OUT / "equity-curves.csv", index=False)
    pd.DataFrame(all_summaries).to_csv(OUT / "segment-summary-native-units.csv", index=False)
    pd.DataFrame(reconciliation_rows).to_csv(OUT / "production-ledger-reconciliation.csv", index=False)
    pd.concat(observation_rows, ignore_index=True).to_csv(OUT / "all-source-observations.csv", index=False)
    pd.concat(excluded_rows, ignore_index=True).to_csv(OUT / "all-excluded-rows.csv", index=False)
    pd.DataFrame(missing_rows, columns=[
        "ticker", "exchange_calendar", "missing_session",
        "missing_in_adjusted", "missing_in_unadjusted",
    ]).to_csv(OUT / "missing-expected-sessions.csv", index=False)

    report = {
        "audit": "SAFETRADE V64 reproducible historical data, indicator and direct production backtest audit",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source": "Yahoo Finance via yfinance; adjusted and unadjusted 10y daily requests; actions=True",
        "universe": list(DEFAULT_WATCHLIST),
        "strategy_config_unchanged": CONFIG,
        "initial_equity": INITIAL_NATIVE,
        "initial_equity_unit": "native quote units per instrument; not labelled GBP",
        "frozen_out_of_sample_start_dates": OOS_STARTS,
        "split_policy": "Preserve the exact original V64 OOS start for each instrument; fail if unavailable.",
        "source_manifest": source_manifest,
        "currency_and_fx": currency_report,
        "data_quality_and_results": all_summaries,
        "production_reconciliation": reconciliation_rows,
        "independent_indicator_comparison": indicator_comparisons,
        "indicator_edge_case_fixture_suite": {
            "test_module": "tests/test_v64_reproducible_audit.py",
            "expected_behaviors": {
                "all_gains_rsi": "NaN because production average loss is zero",
                "all_losses_rsi": "0 after the first valid change",
                "flat_series_rsi": "NaN because both smoothed gain and loss are zero",
                "zero_true_range": "ATR is zero and ADX is NaN",
                "overnight_gap": "true range includes the gap from previous close",
                "atr": "production uses rolling SMA; canonical Wilder ATR is reported separately",
                "ohlc_rounding": "only machine-precision range inversions within 1e-12 relative tolerance are retained unchanged",
                "fx": "USD conversion requires one exact timezone-aware timestamp match",
            },
        },
        "run_backtest_split_policy": (
            "The original frozen out-of-sample start is preserved for each instrument. "
            "bot.run_backtest's internal 70/30 split is also reported separately; when "
            "filtered invalid observations change the split date, its dynamic train/test "
            "segments are reconciled separately and are not substituted for frozen OOS."
        ),
        "production_api_limitations": [
            "bot._simulate_backtest returns an equity curve, max drawdown and net trade P&L sequence, but does not expose per-trade entry/exit dates or a fee breakdown.",
            "Fee totals are independently calculated from recorded ledger fills and unchanged CONFIG; production net trade P&L includes entry and exit fees but the production API does not expose them separately.",
            "Per-trade execution dates are recorded by the research ledger; direct date-by-date comparison against production cannot be certified until the production API exposes a trace.",
        ],
        "indicator_method_notes": [
            "EMA, RSI and ADX reference recurrences are implemented in research/v64_audit_reference.py without pandas ewm.",
            "Production ATR is a simple rolling mean of true range. Canonical Wilder ATR is separately reported by the reference implementation and is not substituted into strategy results.",
            "Production RSI replaces zero average loss with NaN; all-gain and flat fixtures therefore remain NaN rather than being forced to 100.",
        ],
        "data_quality_policy": [
            "Every downloaded adjusted and unadjusted row is retained in source-observations CSV files.",
            "Rows excluded from strategy calculations are written to explicit excluded-row files with reasons; no row is silently repaired or dropped.",
            "Zero/low volume is flagged but not automatically excluded.",
            "Corporate-action and adjustment classifications are diagnostic only; ambiguous causes remain unresolved.",
            "Daily FX bars are not treated as exact session-close FX observations. USD GBP results remain blocked without same-timestamp FX.",
            "No profitability claim is made. This is a reproducibility and data-quality audit only.",
            "No paper account, broker, dashboard or live trading state is accessed or modified.",
        ],
        "files": [
            "*-unadjusted-source.csv", "*-adjusted-source.csv", "*-source-observations.csv",
            "*-excluded-rows.csv", "all-source-observations.csv", "all-excluded-rows.csv",
            "missing-expected-sessions.csv", "indicator-comparison.csv",
            "trade-by-trade-ledger.csv", "equity-curves.csv",
            "segment-summary-native-units.csv", "production-ledger-reconciliation.csv",
        ],
    }
    (OUT / "audit.json").write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
