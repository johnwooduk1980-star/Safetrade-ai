from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

OUT = Path("audit-output")
OUT.mkdir(exist_ok=True)
TICKERS = ["VUSA.L", "VUAG.L", "MSFT", "AAPL"]
MIN_CANDLES = 250
MAX_STALENESS_DAYS = 4
RSI_PERIOD = 14
ATR_PERIOD = 14
INITIAL_ATR_MULTIPLE = 2.5
TRAILING_ATR_MULTIPLE = 3.0
RSI_ENTRY_LOW, RSI_ENTRY_HIGH, RSI_EXIT = 45.0, 68.0, 40.0


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download(symbol: str, close_only: bool = False) -> pd.DataFrame:
    df = yf.download(symbol, period="3y", interval="1d", auto_adjust=True,
                     actions=False, progress=False, threads=False)
    if df is None or df.empty:
        raise ValueError(f"{symbol}: provider returned no candles")
    if isinstance(df.columns, pd.MultiIndex):
        # Select this ticker's field columns. Do not replace the columns with
        # the ticker level: that produces repeated ticker labels and loses OHLCV.
        levels = [df.columns.get_level_values(i) for i in range(df.columns.nlevels)]
        matching_levels = [i for i, values in enumerate(levels) if symbol in values]
        if not matching_levels:
            raise ValueError(f"{symbol}: ticker not present in returned column levels")
        ticker_level = matching_levels[-1]
        df = df.xs(symbol, axis=1, level=ticker_level, drop_level=True)
        if isinstance(df.columns, pd.MultiIndex):
            raise ValueError(f"{symbol}: unexpected remaining MultiIndex columns")
    required = ["Close"] if close_only else ["Open", "High", "Low", "Close", "Volume"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{symbol}: missing fields {missing}")
    df = df[required].copy()
    df.index = pd.to_datetime(df.index)
    if getattr(df.index, "tz", None) is not None:
        df.index = df.index.tz_localize(None)
    df.index = df.index.normalize()
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df = df.apply(pd.to_numeric, errors="coerce")
    df = df.dropna(subset=required if close_only else ["Open", "High", "Low", "Close"])
    if close_only:
        if (df["Close"] <= 0).any():
            raise ValueError(f"{symbol}: non-positive close value")
    else:
        if (df[["Open", "High", "Low", "Close"]] <= 0).any().any():
            raise ValueError(f"{symbol}: non-positive OHLC value")
        if (df["High"] < df[["Open", "Close", "Low"]].max(axis=1)).any():
            raise ValueError(f"{symbol}: invalid high/low relationship")
        if (df["Low"] > df[["Open", "Close", "High"]].min(axis=1)).any():
            raise ValueError(f"{symbol}: invalid low/high relationship")
    return df


def wilder_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)
    out = pd.Series(np.nan, index=close.index, dtype=float)
    if len(close) <= period:
        return out
    avg_gain = gains.iloc[1:period + 1].mean()
    avg_loss = losses.iloc[1:period + 1].mean()
    if avg_loss == 0:
        out.iloc[period] = 100.0 if avg_gain > 0 else 50.0
    else:
        out.iloc[period] = 100 - 100 / (1 + avg_gain / avg_loss)
    for i in range(period + 1, len(close)):
        avg_gain = ((period - 1) * avg_gain + float(gains.iloc[i])) / period
        avg_loss = ((period - 1) * avg_loss + float(losses.iloc[i])) / period
        out.iloc[i] = 100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)
    return out


def wilder_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    prev = df["Close"].shift(1)
    tr = pd.concat([(df["High"] - df["Low"]).abs(),
                    (df["High"] - prev).abs(),
                    (df["Low"] - prev).abs()], axis=1).max(axis=1)
    out = pd.Series(np.nan, index=df.index, dtype=float)
    if len(df) <= period:
        return out
    value = float(tr.iloc[1:period + 1].mean())
    out.iloc[period] = value
    for i in range(period + 1, len(df)):
        value = ((period - 1) * value + float(tr.iloc[i])) / period
        out.iloc[i] = value
    return out


def currency_for(symbol: str) -> str:
    info = yf.Ticker(symbol).fast_info
    currency = info.get("currency")
    if not currency:
        raise ValueError(f"{symbol}: quote currency metadata unavailable")
    return str(currency)


def main() -> None:
    now = datetime.now(timezone.utc)
    today = pd.Timestamp(now.date())
    fx = download("USDGBP=X", close_only=True)
    fx_path = OUT / "USDGBP_X.csv"
    fx.to_csv(fx_path, index_label="Date")
    fx_hash = sha256(fx_path)

    results = []
    failures = []
    raw_hashes = {}
    for symbol in TICKERS:
        try:
            raw = download(symbol)
            raw_path = OUT / (symbol.replace(".", "_") + "_raw.csv")
            raw.to_csv(raw_path, index_label="Date")
            raw_hashes[symbol] = sha256(raw_path)

            last_date = raw.index[-1]
            age = (today - last_date).days
            if age < 0:
                raise ValueError(f"{symbol}: future-dated candle")
            if age > MAX_STALENESS_DAYS:
                raise ValueError(f"{symbol}: stale latest candle ({age} calendar days)")
            if len(raw) < MIN_CANDLES:
                raise ValueError(f"{symbol}: only {len(raw)} candles; need {MIN_CANDLES}")

            ccy = currency_for(symbol)
            x = raw.copy()
            if ccy == "GBp":
                factor = pd.Series(0.01, index=x.index)
                fx_date = None
                fx_rate = None
            elif ccy == "GBP":
                factor = pd.Series(1.0, index=x.index)
                fx_date = None
                fx_rate = None
            elif ccy == "USD":
                fx_series = fx["Close"].dropna()
                fx_frame = fx_series.rename("USDGBP").rename_axis("FXDate").reset_index().sort_values("FXDate")
                asset_frame = pd.DataFrame({"Date": x.index}).sort_values("Date")
                joined = pd.merge_asof(
                    asset_frame, fx_frame, left_on="Date", right_on="FXDate",
                    direction="backward", allow_exact_matches=True
                ).set_index("Date")
                # Asset and FX providers can begin a few sessions apart even
                # when both requested the same lookback. Exclude only asset
                # sessions before the first available FX observation; never
                # forward-fill them or invent a conversion rate.
                joined = joined.dropna(subset=["USDGBP", "FXDate"])
                if joined.empty:
                    raise ValueError(f"{symbol}: no overlapping historical USD/GBP conversion")
                x = x.loc[joined.index]
                if len(x) < MIN_CANDLES:
                    raise ValueError(
                        f"{symbol}: only {len(x)} candles remain after historical FX alignment; "
                        f"need {MIN_CANDLES}"
                    )
                fx_age = (joined.index.to_series().reset_index(drop=True) -
                          pd.to_datetime(joined["FXDate"]).reset_index(drop=True)).dt.days
                if (fx_age < 0).any() or (fx_age > MAX_STALENESS_DAYS).any():
                    raise ValueError(f"{symbol}: stale or future historical USD/GBP observation")
                factor = pd.Series(joined["USDGBP"].to_numpy(), index=x.index)
                fx_date = str(pd.Timestamp(joined["FXDate"].iloc[-1]).date())
                fx_rate = float(factor.iloc[-1])
            else:
                raise ValueError(f"{symbol}: unsupported quote currency {ccy}")

            close_gbp = x["Close"] * factor
            high_gbp = x["High"] * factor
            low_gbp = x["Low"] * factor
            ema20 = close_gbp.ewm(span=20, adjust=False, min_periods=200).mean()
            ema50 = close_gbp.ewm(span=50, adjust=False, min_periods=200).mean()
            ema200 = close_gbp.ewm(span=200, adjust=False, min_periods=200).mean()
            rsi = wilder_rsi(close_gbp, RSI_PERIOD)
            atr_frame = pd.DataFrame({"High": high_gbp, "Low": low_gbp, "Close": close_gbp})
            atr = wilder_atr(atr_frame, ATR_PERIOD)

            close = float(close_gbp.iloc[-1])
            e20, e50, e200 = float(ema20.iloc[-1]), float(ema50.iloc[-1]), float(ema200.iloc[-1])
            rv, av = float(rsi.iloc[-1]), float(atr.iloc[-1])
            if not all(np.isfinite(v) for v in [close, e20, e50, e200, rv, av]):
                raise ValueError(f"{symbol}: non-finite final indicator")
            bullish = e20 > e50 > e200
            sell = (e20 < e50) or (close < e50) or (rv < RSI_EXIT)
            signal = "SELL" if sell else ("BUY" if bullish and RSI_ENTRY_LOW <= rv <= RSI_ENTRY_HIGH else "HOLD")
            reason = ("Exit: EMA20 below EMA50" if e20 < e50 else
                      "Exit: close below EMA50" if close < e50 else
                      "Exit: RSI below 40" if rv < RSI_EXIT else
                      "Entry: bullish EMA20/50/200 alignment and RSI 45–68" if signal == "BUY" else
                      "No confirmed entry or exit condition")
            initial_stop = close - INITIAL_ATR_MULTIPLE * av
            trailing_reference = close - TRAILING_ATR_MULTIPLE * av
            results.append({
                "ticker": symbol, "last_candle_date": str(last_date.date()),
                "calendar_age_days": int(age), "candles": int(len(raw)),
                "quote_currency": ccy, "latest_price_gbp": close,
                "ema20_gbp": e20, "ema50_gbp": e50, "ema200_gbp": e200,
                "bullish_alignment": bool(bullish), "rsi14": rv, "atr14_gbp": av,
                "initial_stop_from_latest_close_gbp": initial_stop,
                "trailing_stop_reference_latest_close_minus_3atr_gbp": trailing_reference,
                "signal": signal, "reason": reason,
                "fx_observation_date": fx_date, "usd_gbp_rate": fx_rate,
                "fx_covered_candles": int(len(x)),
                "first_fx_covered_candle_date": str(x.index[0].date()),
                "raw_csv_sha256": raw_hashes[symbol]
            })
        except Exception as exc:
            failures.append({"ticker": symbol, "error": str(exc)})

    report = {
        "audit_name": "SAFETRADE four-instrument balanced-growth numerical audit",
        "retrieved_at_utc": now.isoformat(),
        "repository_commit": os.getenv("GITHUB_SHA", "local-uncommitted"),
        "branch": os.getenv("GITHUB_REF_NAME", "local"),
        "provider": "Yahoo Finance via yfinance",
        "runtime": {
            "python": __import__("platform").python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "yfinance": yf.__version__
        },
        "method": {
            "prices": "auto-adjusted daily OHLCV; indicators calculated in GBP",
            "ema": "pandas EWM span 20/50/200, adjust=False, min_periods=200",
            "rsi": "Wilder smoothing, 14 periods, SMA initial seed from first 14 changes",
            "atr": "Wilder smoothing, 14 periods, SMA initial seed from first 14 true ranges",
            "entry": "EMA20 > EMA50 > EMA200 and RSI 45–68; close must not be below EMA50 because that is an exit",
            "exit": "EMA20 < EMA50 OR close < EMA50 OR RSI < 40; exit takes precedence",
            "initial_stop": "latest GBP close - 2.5 * ATR14",
            "trailing_context": "latest GBP close - 3 * ATR14; actual trailing stop requires position high-water mark",
            "freshness": f"latest candle and FX observation no older than {MAX_STALENESS_DAYS} calendar days",
            "minimum_candles": MIN_CANDLES,
            "orders": "none; script does not import or access paper account state"
        },
        "fx_usdgbp_csv_sha256": fx_hash,
        "results": results,
        "failures": failures,
        "overall_status": "PASS" if len(results) == len(TICKERS) and not failures else "BLOCKED",
        "signal_permission": "research-only; no order or paper-account integration"
    }
    report_path = OUT / "four_instrument_audit.json"
    report_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    (OUT / "manifest.json").write_text(json.dumps({
        "report_sha256": sha256(report_path),
        "fx_csv_sha256": fx_hash,
        "raw_csv_sha256": raw_hashes,
        "repository_commit": report["repository_commit"]
    }, indent=2) + "\n")
    pd.DataFrame(results).to_csv(OUT / "four_instrument_audit.csv", index=False)
    print(json.dumps(report, indent=2))
    if report["overall_status"] != "PASS":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
