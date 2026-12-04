from __future__ import annotations
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
from bot import yf, _normalise_columns, _completed_daily_candles

ASSETS=["VUSA.L","VWRL.L","MSFT","AAPL","SGLN.L","IGLT.L","SPY","QQQ","GLD","TLT"]
USD={"MSFT","AAPL","SPY","QQQ","GLD","TLT"}
WARMUP=260
TRADING_COSTS=[0.0025,0.005]
FX_COST=0.001
INITIAL=10000.0
MAX_EXPOSURE=0.80
OUT=Path("test-results")
OUT.mkdir(exist_ok=True)

def get_prices(ticker):
    raw=yf.download(ticker,period="10y",interval="1d",auto_adjust=True,progress=False,threads=False)
    if raw.empty: raise ValueError(f"No history for {ticker}")
    d=_normalise_columns(raw)
    needed=["Open","Close"]
    if any(c not in d.columns for c in needed): raise ValueError(f"Missing Open/Close for {ticker}")
    d=d.copy()
    for c in needed: d[c]=pd.to_numeric(d[c],errors="coerce")
    a=d[needed].to_numpy(dtype=float)
    valid=np.isfinite(a).all(axis=1)&(a>0).all(axis=1)
    excluded=int((~valid).sum())
    d=d.loc[valid].copy()
    if d.index.has_duplicates or not d.index.is_monotonic_increasing:
        raise ValueError(f"Duplicate or unsorted sessions for {ticker}")
    d=_completed_daily_candles(d,ticker)
    if d.empty: raise ValueError(f"No completed sessions for {ticker}")
    return d[needed],excluded,len(raw)

def align_daily_fx_with_age_limit(asset_index, fx, max_age_days=4):
    """Align daily FX bars by date, refusing missing history or stale forward fills.

    This is the frozen V48 date-aligned approximation, not timestamp-matched FX.
    """
    asset_dates = pd.DatetimeIndex(asset_index)
    if isinstance(max_age_days, (bool, np.bool_)):
        raise ValueError("Maximum forward-fill age must be a finite non-negative number of days")
    try:
        max_age_days = float(max_age_days)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Maximum forward-fill age must be a finite non-negative number of days") from exc
    if not math.isfinite(max_age_days) or max_age_days < 0:
        raise ValueError("Maximum forward-fill age must be a finite non-negative number of days")
    if not isinstance(fx, pd.DataFrame) or not {"Open", "Close"} <= set(fx.columns):
        raise ValueError("FX frame requires Open and Close columns")
    if asset_dates.hasnans or fx.index.has_duplicates or not fx.index.is_monotonic_increasing:
        raise ValueError("Invalid asset or FX date index")
    if asset_dates.tz != fx.index.tz:
        raise ValueError("Asset and FX date indexes must use matching timezone conventions")
    exact_aligned = fx.reindex(asset_dates)
    missing = exact_aligned["Open"].isna() | exact_aligned["Close"].isna()
    source_dates = pd.Series(fx.index, index=fx.index).reindex(asset_dates, method="ffill")
    if source_dates.isna().any():
        raise ValueError("FX history cannot cover asset dates")
    asset_series = pd.Series(asset_dates, index=asset_dates)
    age_days = (asset_series - source_dates).dt.total_seconds() / 86400.0
    if (age_days > max_age_days).any():
        worst = float(age_days.max())
        raise ValueError(f"FX observation exceeds maximum forward-fill age: {worst:.2f} days")
    # Reindex with ffill so the prior FX row is available even when the
    # first requested asset date is itself a missing FX date.
    filled = fx.reindex(asset_dates, method="ffill")
    if filled.isna().any().any():
        raise ValueError("FX history cannot cover asset dates")
    return filled, {
        "exact_date_gaps": int(missing.sum()),
        "gap_pct": round(100 * int(missing.sum()) / len(asset_dates), 4) if len(asset_dates) else 0.0,
        "max_forward_fill_calendar_days": round(float(age_days[missing].max()), 6) if missing.any() else 0,
        "max_allowed_forward_fill_calendar_days": int(max_age_days),
    }


def signals(close):
    mid=close.rolling(20).mean()
    sd=close.rolling(20).std(ddof=0)
    width=(4*sd/mid).replace([np.inf,-np.inf],np.nan)
    threshold=width.rolling(252,min_periods=126).quantile(.20).shift(1)
    squeeze=width<=threshold
    prior_high=close.rolling(20).max().shift(1)
    prior_low=close.rolling(10).min().shift(1)
    trend=close.rolling(200).mean()
    enter=squeeze.shift(1).fillna(False)&(close>prior_high)&(close>trend)
    exit_=(close<prior_low)|(close<trend)
    return enter,exit_

def metric_pack(curve,dates):
    s=pd.Series(curve,dtype=float)
    if len(s)<3 or not np.isfinite(s).all() or (s<=0).any():
        raise ValueError("Invalid equity curve")
    r=s.pct_change().dropna()
    elapsed=max((pd.Timestamp(dates[-1])-pd.Timestamp(dates[0])).total_seconds()/86400/365.2425,1e-9)
    sessions_per_year=len(r)/elapsed
    sd=float(r.std(ddof=1)) if len(r)>1 else 0.0
    return {
        "total_return_pct":round((s.iloc[-1]/s.iloc[0]-1)*100,4),
        "cagr_pct":round(((s.iloc[-1]/s.iloc[0])**(1/elapsed)-1)*100,4),
        "annual_volatility_pct":round(sd*math.sqrt(sessions_per_year)*100,4),
        "sharpe_rf0":round(float(r.mean()/sd*math.sqrt(sessions_per_year)),4) if sd>0 else 0.0,
        "max_drawdown_pct":round(float((s/s.cummax()-1).min()*100),4),
        "observations":len(r),
        "observed_sessions_per_year":round(sessions_per_year,2),
        "elapsed_years":round(elapsed,4)
    }

def run_single(frame,ticker,start_date,end_date,trading_fee):
    # Signals are calculated on this variant's own session sequence. Only the
    # evaluation boundaries are shared between native and common variants.
    o=frame["Open"].astype(float)
    c=frame["Close"].astype(float)
    enter,exit_=signals(c)
    lo=int(frame.index.searchsorted(pd.Timestamp(start_date),side="left"))
    hi=int(frame.index.searchsorted(pd.Timestamp(end_date),side="right"))-1
    if lo<WARMUP or hi-lo<30: raise ValueError(f"Insufficient warmup/evaluation rows for {ticker}: {lo}, {hi}")
    dates=frame.index[lo:hi+1]
    units=0.0
    cash=INITIAL
    curve=[INITIAL]
    rebalance_count=0
    trading_cost_total=0.0
    fx_cost_total=0.0
    held=False
    for i in range(lo,hi):
        signal_date=frame.index[i-1]
        was_held=held
        if bool(exit_.loc[signal_date]): held=False
        elif bool(enter.loc[signal_date]): held=True
        px=float(o.iloc[i])
        equity=cash+units*px
        if not math.isfinite(equity) or equity<=0 or not math.isfinite(px) or px<=0:
            raise ValueError(f"Invalid equity/price for {ticker} on {frame.index[i]}")
        # This is a single-asset hold-to-exit ledger: size on entry and
        # liquidate on exit. Rebalancing to 80% every session creates
        # fee-driven churn even when the signal has not changed.
        current_value=units*px
        target_value=(equity*MAX_EXPOSURE if held else 0.0) if held != was_held else current_value
        trade=target_value-current_value
        notional=abs(trade)
        tc=notional*trading_fee
        fc=notional*FX_COST if ticker in USD else 0.0
        cash-=trade+tc+fc
        units+=trade/px
        trading_cost_total+=tc
        fx_cost_total+=fc
        if notional>1e-8: rebalance_count+=1
        if units < -1e-9 or not math.isfinite(cash): raise AssertionError("Invalid paper ledger state")
        post_trade_equity=cash+units*px
        expected_post_trade_equity=equity-tc-fc
        if abs(post_trade_equity-expected_post_trade_equity)>max(1e-6,equity*1e-9):
            raise AssertionError(f"Post-trade accounting reconciliation failed for {ticker} on {frame.index[i]}")
        if cash < -1e-7:
            raise AssertionError(f"Negative cash balance for {ticker} on {frame.index[i]}")
        next_equity=cash+units*float(o.iloc[i+1])
        curve.append(next_equity)
    # Liquidate at the final common evaluation open; charge both cost classes.
    final_px=float(o.iloc[hi])
    gross=units*final_px
    pre_liquidation_equity=cash+gross
    final_tc=gross*trading_fee
    final_fc=gross*FX_COST if ticker in USD else 0.0
    if gross > 1e-8:
        rebalance_count += 1
    cash+=gross-final_tc-final_fc
    if abs(cash-(pre_liquidation_equity-final_tc-final_fc))>max(1e-6,pre_liquidation_equity*1e-9):
        raise AssertionError(f"Final liquidation accounting reconciliation failed for {ticker}")
    trading_cost_total+=final_tc
    fx_cost_total+=final_fc
    units=0.0
    curve[-1]=cash
    if abs(units)>1e-12: raise AssertionError("Final liquidation failed")
    stats=metric_pack(curve,dates)
    stats.update({
        "rebalance_events":rebalance_count,
        "trading_cost_gbp":round(trading_cost_total,4),
        "fx_cost_gbp":round(fx_cost_total,4),
        "final_cash_gbp":round(cash,4),
        "final_units_zero":units==0.0
    })
    return stats

def main():
    raw_frames={}
    quality={}
    for ticker in ASSETS:
        d,bad,raw_count=get_prices(ticker)
        raw_frames[ticker]=d
        quality[ticker]={"source_rows":raw_count,"unusable_open_close_rows_excluded":bad,
                         "native_completed_sessions":len(d)}
    fx=yf.download("GBPUSD=X",period="10y",interval="1d",auto_adjust=True,progress=False,threads=False)
    if fx.empty: raise ValueError("No GBP/USD history")
    fx=_normalise_columns(fx)
    fx=fx[["Open","Close"]].copy()
    for col in ["Open","Close"]: fx[col]=pd.to_numeric(fx[col],errors="coerce")
    fx=fx.dropna()
    if fx.index.has_duplicates or not fx.index.is_monotonic_increasing: raise ValueError("Invalid FX index")
    if not np.isfinite(fx.to_numpy(dtype=float)).all() or (fx<=0).any().any(): raise ValueError("Invalid FX rates")
    fx_gaps={}
    frames={}
    for ticker,d in raw_frames.items():
        d=d.copy()
        if ticker in USD:
            filled, fx_gaps[ticker] = align_daily_fx_with_age_limit(d.index, fx, max_age_days=4)
            d["Open"]=d["Open"]/filled["Open"]
            d["Close"]=d["Close"]/filled["Close"]
        frames[ticker]=d[["Open","Close"]]
    common=sorted(set.intersection(*(set(d.index) for d in frames.values())))
    if len(common)<=WARMUP+60: raise ValueError("Insufficient common calendar history")
    eval_start=common[WARMUP]
    eval_end=common[-1]
    results=[]
    for ticker,frame in frames.items():
        common_frame=frame.loc[frame.index.isin(common)].copy()
        native_frame=frame.copy()
        row={"ticker":ticker,"evaluation_start":str(eval_start.date()),"evaluation_end":str(eval_end.date()),
             "native_warmup_sessions_before_evaluation":int((native_frame.index<eval_start).sum()),
             "common_warmup_sessions_before_evaluation":int((common_frame.index<eval_start).sum()),
             "native_sessions_in_window":int(((native_frame.index>=eval_start)&(native_frame.index<=eval_end)).sum()),
             "common_sessions_in_window":int(((common_frame.index>=eval_start)&(common_frame.index<=eval_end)).sum()),
             "calendar_sessions_removed_pct":round(100*(1-common_frame.loc[eval_start:eval_end].shape[0]/native_frame.loc[eval_start:eval_end].shape[0]),4)}
        scenarios=[]
        for fee in TRADING_COSTS:
            native=run_single(native_frame,ticker,eval_start,eval_end,fee)
            shared=run_single(common_frame,ticker,eval_start,eval_end,fee)
            scenarios.append({"trading_cost_per_side_pct":fee*100,
                "native_calendar":native,"common_calendar":shared,
                "common_minus_native_cagr_pp":round(shared["cagr_pct"]-native["cagr_pct"],4),
                "common_minus_native_total_return_pp":round(shared["total_return_pct"]-native["total_return_pct"],4)})
        row["cost_scenarios"]=scenarios
        results.append(row)
    report={
        "audit":"V48 fixed-rule single-asset native versus common calendar comparison",
        "generated_utc":datetime.now(timezone.utc).isoformat(),
        "research_only":True,
        "strategy_rule":"V45/V24 fixed rule: 20-session Bollinger bandwidth in trailing 252-session bottom quintile; enter on close above prior 20-session high and above 200-session SMA; exit below prior 10-session low or below 200-session SMA; prior completed close signal applied at next session open; open-to-next-open returns.",
        "ledger":"Single asset, 80% target exposure while active, 20% cash reserve, GBP ledger, actual units and cash; costs on traded notional and final liquidation.",
        "universe":ASSETS,
        "evaluation_start":str(eval_start.date()),"evaluation_end":str(eval_end.date()),
        "warmup_sessions":WARMUP,
        "costs_per_side_pct": [x*100 for x in TRADING_COSTS],
        "fx_cost_per_side_pct":FX_COST*100,
        "fx_exact_date_gaps":fx_gaps,
        "data_quality":quality,
        "common_calendar_sessions":len(common),
        "results":results,
        "method_notes":[
            "Signals are recomputed on each variant's own session sequence; common-calendar rows are removed before indicator calculation in that variant.",
            "Both variants use the same calendar-date evaluation boundaries, fixed rule, starting GBP notional, exposure, fees and liquidation convention. The common variant has 260 common-calendar warm-up sessions; the native variant has additional native sessions before the same evaluation start because its exchange calendar contains more sessions.",
            "CAGR uses actual elapsed calendar time; Sharpe and volatility use each variant's observed sessions per elapsed year.",
            "USD prices are converted using date-aligned GBP/USD daily Open and Close, with forward-fill only where the historical V45 method did so; exact-date gaps and maximum fill age are recorded. This is not timestamp-matched execution FX.",
            "Single-asset diagnostics isolate calendar sampling effects; they do not establish multi-asset portfolio performance or future profitability.",
            "Yahoo Finance adjusted daily data may be revised; no vendor revision identifiers are available.",
            "No live trading, broker access, production state reads/writes, or parameter tuning."
        ]
    }
    (OUT/"v48-calendar-performance-comparison.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=="__main__": main()
