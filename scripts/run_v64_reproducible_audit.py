from __future__ import annotations
import hashlib, json, math, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import yfinance as yf
from bot import CONFIG, DEFAULT_WATCHLIST, _normalise_columns, _completed_daily_candles, load_prices, indicators, _risk_sized_quantity

OUT=Path("test-results/v64")
OUT.mkdir(parents=True,exist_ok=True)
INITIAL=10000.0

def independent_indicators(d):
    c=d.Close.astype(float); h=d.High.astype(float); l=d.Low.astype(float)
    p=CONFIG["rsi_period"]; a=1/p
    delta=c.diff()
    gain=delta.clip(lower=0).ewm(alpha=a,adjust=False).mean()
    loss=(-delta.clip(upper=0)).ewm(alpha=a,adjust=False).mean()
    rsi=100-100/(1+gain/loss.replace(0,np.nan))
    # Preserve source implementation's flat/all-gain edge behaviour for comparison;
    # flag it explicitly rather than silently substituting a convention.
    tr=pd.concat([(h-l).abs(),(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.rolling(CONFIG["atr_period"]).mean()
    up=h.diff(); down=-l.diff()
    plus=up.where((up>down)&(up>0),0.0); minus=down.where((down>up)&(down>0),0.0)
    smooth_tr=tr.ewm(alpha=a,adjust=False).mean()
    pdi=100*plus.ewm(alpha=a,adjust=False).mean()/smooth_tr.replace(0,np.nan)
    mdi=100*minus.ewm(alpha=a,adjust=False).mean()/smooth_tr.replace(0,np.nan)
    dx=100*(pdi-mdi).abs()/(pdi+mdi).replace(0,np.nan)
    return pd.DataFrame({
      "ema_fast":c.ewm(span=CONFIG["fast_ema"],adjust=False).mean(),
      "ema_slow":c.ewm(span=CONFIG["slow_ema"],adjust=False).mean(),
      "ema_trend":c.ewm(span=CONFIG["trend_ema"],adjust=False).mean(),
      "rsi":rsi,"atr":atr,"adx":dx.ewm(alpha=a,adjust=False).mean()
    },index=d.index)

def simulate_with_ledger(x,ticker,segment):
    cash=INITIAL; qty=0.; stop=None; high=None; entry=None; entry_date=None; entry_fee=0.
    fee=CONFIG["cost_per_side"]; trades=[]; curve=[]
    for i in range(1,len(x)):
        prev,row=x.iloc[i-1],x.iloc[i]
        op,hi,lo,cl=map(float,(row.Open,row.High,row.Low,row.Close))
        exited=False
        if qty>0:
            exit_signal=(prev.ema_fast<prev.ema_slow or prev.Close<prev.ema_fast or prev.rsi<CONFIG["rsi_exit"])
            reason=None; fill=None
            if exit_signal: reason="prior_close_signal_at_next_open"; fill=op
            elif lo<=stop: reason="stop_gap_at_open" if op<stop else "stop_touched_intraday"; fill=min(op,float(stop))
            if reason:
                gross=qty*fill; exit_fee=gross*fee; proceeds=gross-exit_fee
                pnl=proceeds-(qty*entry+entry_fee)
                trades.append({"ticker":ticker,"segment":segment,"entry_date":str(entry_date.date()),"entry_price":entry,
                  "entry_quantity":qty,"entry_fee":entry_fee,"exit_date":str(x.index[i].date()),"exit_price":fill,
                  "exit_reason":reason,"exit_fee":exit_fee,"gross_pnl":qty*(fill-entry),
                  "net_pnl":pnl,"return_on_entry_cost_pct":100*pnl/(qty*entry+entry_fee)})
                cash+=proceeds; qty=0.; stop=None; high=None; entry=None; entry_date=None; entry_fee=0.; exited=True
            else:
                high=max(float(high),hi)
                stop=max(float(stop),high-CONFIG["trailing_atr_multiple"]*float(prev.atr))
        aligned=(prev.ema_slow>prev.ema_trend and prev.ema_fast>prev.ema_slow and
                 prev.Close>prev.ema_trend and bool(prev.ema_trend_rising))
        ok=(qty==0 and not exited and aligned and prev.adx>=CONFIG["min_adx"] and
            CONFIG["rsi_min"]<=prev.rsi<=CONFIG["rsi_max"])
        if ok:
            distance=CONFIG["initial_atr_multiple"]*float(prev.atr)
            q=_risk_sized_quantity(cash,cash,op,distance,fee)
            if q>0:
                qty=q; entry=op; entry_date=x.index[i]; entry_fee=q*op*fee
                cash-=q*op+entry_fee; stop=op-distance; high=op
                if lo<=stop:
                    fill=min(op,float(stop)); gross=qty*fill; exit_fee=gross*fee
                    proceeds=gross-exit_fee; pnl=proceeds-(qty*entry+entry_fee)
                    trades.append({"ticker":ticker,"segment":segment,"entry_date":str(entry_date.date()),"entry_price":entry,
                      "entry_quantity":qty,"entry_fee":entry_fee,"exit_date":str(x.index[i].date()),"exit_price":fill,
                      "exit_reason":"entry_day_stop","exit_fee":exit_fee,"gross_pnl":qty*(fill-entry),
                      "net_pnl":pnl,"return_on_entry_cost_pct":100*pnl/(qty*entry+entry_fee)})
                    cash+=proceeds; qty=0.; stop=None; high=None; entry=None; entry_date=None; entry_fee=0.
        curve.append({"date":str(x.index[i].date()),"equity_gbp":cash+qty*cl,"cash_gbp":cash,"quantity":qty,"close":cl})
    if qty>0:
        cl=float(x.iloc[-1].Close); gross=qty*cl; exit_fee=gross*fee; proceeds=gross-exit_fee
        pnl=proceeds-(qty*entry+entry_fee)
        trades.append({"ticker":ticker,"segment":segment,"entry_date":str(entry_date.date()),"entry_price":entry,
          "entry_quantity":qty,"entry_fee":entry_fee,"exit_date":str(x.index[-1].date()),"exit_price":cl,
          "exit_reason":"final_close_liquidation","exit_fee":exit_fee,"gross_pnl":qty*(cl-entry),
          "net_pnl":pnl,"return_on_entry_cost_pct":100*pnl/(qty*entry+entry_fee)})
        if curve: curve[-1]["equity_gbp"]=cash+proceeds
    return trades,curve

def main():
    summary=[]; all_trades=[]; all_curves=[]; indicator_rows=[]
    for ticker in DEFAULT_WATCHLIST:
        raw=yf.download(ticker,period="10y",interval="1d",auto_adjust=True,actions=True,progress=False,threads=False)
        if raw is None or raw.empty: raise RuntimeError(f"No historical data for {ticker}")
        d=_normalise_columns(raw.copy())
        cols=[c for c in ["Open","High","Low","Close","Volume","Dividends","Stock Splits"] if c in d.columns]
        source_count=len(d); d=d[cols].copy()
        required=["Open","High","Low","Close"]
        bad=d[required].isna().any(axis=1)
        for c in required: d[c]=pd.to_numeric(d[c],errors="coerce")
        vals=d[required].to_numpy(float)
        bad |= ~np.isfinite(vals).all(axis=1) | (vals<=0).any(axis=1)
        bad_count=int(bad.sum()); d=d.loc[~bad].copy()
        if d.index.has_duplicates or not d.index.is_monotonic_increasing: raise RuntimeError(f"Duplicate/unsorted timestamps: {ticker}")
        d=_completed_daily_candles(d,ticker)
        # Raw adjusted OHLC are preserved verbatim in CSV with source date index.
        d.to_csv(OUT/f"{ticker.replace('.','_')}-adjusted-ohlc.csv",index_label="source_date")
        d["source_row_sha256"]=hashlib.sha256(d[required].to_csv().encode()).hexdigest()
        ref=indicators(d); independent=independent_indicators(d)
        comp=[]
        for col in ["ema_fast","ema_slow","ema_trend","rsi","atr","adx"]:
            diff=(ref[col]-independent[col]).abs()
            valid=diff.dropna()
            comp.append({"indicator":col,"compared_rows":int(valid.size),"max_abs_difference":float(valid.max()) if len(valid) else None,
                         "mean_abs_difference":float(valid.mean()) if len(valid) else None,
                         "missing_reference":int(ref[col].isna().sum()),"missing_independent":int(independent[col].isna().sum())})
        # The production indicator function drops warm-up rows; compare only
        # dates it actually returns, and align the independent series by date.
        independent=independent.reindex(ref.index)
        for stamp in ref.index:
            indicator_rows.append({"ticker":ticker,"date":str(stamp.date()),**{k:(float(ref.loc[stamp,k]) if pd.notna(ref.loc[stamp,k]) else None) for k in ["ema_fast","ema_slow","ema_trend","rsi","atr","adx"]},
                                   **{f"independent_{k}":(float(independent.loc[stamp,k]) if pd.notna(independent.loc[stamp,k]) else None) for k in ["ema_fast","ema_slow","ema_trend","rsi","atr","adx"]}})
        # Re-run the repository's indicator-ready series; 70/30 split by valid indicator rows.
        x=indicators(d)
        if len(x)<260: raise RuntimeError(f"Insufficient valid indicator history: {ticker} ({len(x)})")
        split=int(len(x)*.70)
        for segment,frame in [("full",x),("train",x.iloc[:split].copy()),("out_of_sample",x.iloc[split-1:].copy())]:
            trades,curve=simulate_with_ledger(frame,ticker,segment)
            all_trades.extend(trades); all_curves.extend([{**z,"ticker":ticker,"segment":segment} for z in curve])
            eq=[z["equity_gbp"] for z in curve]
            summary.append({"ticker":ticker,"segment":segment,"source_rows":source_count,"valid_completed_bars":len(d),
              "excluded_incomplete_or_invalid_rows":bad_count,"first_candle":str(d.index.min().date()),"last_candle":str(d.index.max().date()),
              "indicator_ready_rows":len(x),"train_end":str(x.index[split-1].date()),"oos_start":str(x.index[split].date()),
              "trade_count":len(trades),"net_pnl_gbp":round(sum(t["net_pnl"] for t in trades),6),
              "win_rate_pct":round(100*sum(t["net_pnl"]>0 for t in trades)/len(trades),4) if trades else 0,
              "ending_equity_gbp":round(eq[-1],6) if eq else INITIAL,
              "max_drawdown_pct":round(100*min((v/max(eq[:i+1])-1 for i,v in enumerate(eq))) if eq else 0,6)})
        summary[-3]["indicator_comparison"]=comp
    pd.DataFrame(indicator_rows).to_csv(OUT/"indicator-comparison.csv",index=False)
    pd.DataFrame(all_trades).to_csv(OUT/"trade-by-trade-ledger.csv",index=False)
    pd.DataFrame(all_curves).to_csv(OUT/"equity-curves.csv",index=False)
    report={"audit":"SAFETRADE V64 reproducible historical data, indicator and trade-ledger audit",
      "generated_utc":datetime.now(timezone.utc).isoformat(),"source":"Yahoo Finance via yfinance; auto_adjust=True; interval=1d; actions=True",
      "universe":list(DEFAULT_WATCHLIST),"strategy_config":CONFIG,"initial_simulated_equity_gbp":INITIAL,
      "split":"chronological 70% training / 30% out-of-sample; indicator-ready rows; OOS simulation includes preceding signal row",
      "data_quality_and_results":summary,
      "files":["*-adjusted-ohlc.csv","indicator-comparison.csv","trade-by-trade-ledger.csv","equity-curves.csv"],
      "limitations":["Yahoo Finance may revise historical adjusted data; no vendor revision ID is exposed.",
        "The independent indicator implementation deliberately uses the same stated formulas to test numerical reproducibility; it does not assert that the chosen formulas are canonical.",
        "RSI zero-loss behaviour remains NaN in both implementations for direct comparability and is flagged in missing-value counts.",
        "Backtest ledger mirrors V7 execution rules and records next-open exits, stop gaps, entry-day stops and final liquidation; it is a reproducibility audit, not proof of future returns.",
        "No paper account, broker, dashboard or live trading state is accessed or modified."]}
    (OUT/"audit.json").write_text(json.dumps(report,indent=2,default=str))
    print(json.dumps(report,indent=2,default=str))
if __name__=="__main__": main()
