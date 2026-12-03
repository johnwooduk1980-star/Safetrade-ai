from __future__ import annotations
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
import pandas as pd
from bot import load_prices
ASSETS=["VUSA.L","VWRL.L","MSFT","AAPL","SGLN.L","IGLT.L","SPY","QQQ","GLD","TLT"]
COSTS=[0.001,0.0025,0.005,0.0075,0.01]
WARMUP=260  # allow the longer 10-year history to warm indicators
FOLDS=5
DAYS=252
MAX_EXPOSURE=.80
USD_ASSETS={"MSFT","AAPL","SPY","QQQ","GLD","TLT"}
FX_COST_PER_SIDE=.001
OUT=Path("test-results")
OUT.mkdir(exist_ok=True)

def metrics(values):
    s=pd.Series(values,dtype=float)
    if len(s)<3 or (s<=0).any(): raise ValueError("Invalid equity curve")
    r=s.pct_change().dropna()
    sd=r.std(ddof=1)
    years=len(r)/DAYS
    return {
      "total_return_pct":round((s.iloc[-1]/s.iloc[0]-1)*100,4),
      "cagr_pct":round(((s.iloc[-1]/s.iloc[0])**(1/years)-1)*100,4),
      "annual_volatility_pct":round(float(sd*math.sqrt(DAYS)*100),4),
      "sharpe_rf0":round(float(r.mean()/sd*math.sqrt(DAYS)),4) if sd else 0.0,
      "max_drawdown_pct":round(float((s/s.cummax()-1).min()*100),4)
    }

def make_signals(p):
    c=p.xs("Close",axis=1,level=1)
    mid=c.rolling(20).mean()
    sd=c.rolling(20).std(ddof=0)
    width=(4*sd/mid).replace([float("inf"),-float("inf")],float("nan"))
    # A squeeze is a Bollinger bandwidth in the bottom quintile of its trailing 252 sessions.
    threshold=width.rolling(252,min_periods=126).quantile(.20).shift(1)
    squeeze=width<=threshold
    high=c.rolling(20).max().shift(1)
    low=c.rolling(10).min().shift(1)
    trend=c.rolling(200).mean()
    enter=squeeze.shift(1).fillna(False)&(c>high)&(c>trend)
    exit_=(c<low)|(c<trend)
    return enter,exit_

def simulate(p,start,end,fee):
    o=p.xs("Open",axis=1,level=1)
    enter,exit_=make_signals(p)
    held={t:False for t in ASSETS}
    prev=pd.Series(0.,index=ASSETS)
    eq=10000.
    curve=[eq]
    invested=0
    exps=[]
    events=0
    for i in range(start,end-1):
        d,nxt=p.index[i],p.index[i+1]
        # Signals from the previous completed close are executable at today's open.
        signal_date=p.index[i-1]
        for t in ASSETS:
            if bool(exit_.loc[signal_date,t]): held[t]=False
            elif bool(enter.loc[signal_date,t]): held[t]=True
        active=[t for t in ASSETS if held[t]]
        now=pd.Series(0.,index=ASSETS)
        if active: now.loc[active]=MAX_EXPOSURE/len(active)
        turnover=float((now-prev).abs().sum())
        usd_tickers=[t for t in ASSETS if t in USD_ASSETS]
        usd_turnover=float((now.loc[usd_tickers]-prev.loc[usd_tickers]).abs().sum()) if usd_tickers else 0.0
        events+=int(turnover>1e-10)
        eq*=max(0.,1-turnover*fee-usd_turnover*FX_COST_PER_SIDE)
        eq*=1+float((now*(o.loc[nxt,ASSETS]/o.loc[d,ASSETS]-1)).sum())
        curve.append(eq)
        invested+=int(now.sum()>0)
        exps.append(float(now.sum()))
        prev=now.copy()
    usd_tickers=[t for t in ASSETS if t in USD_ASSETS]
    final_usd_exposure=float(prev.loc[usd_tickers].sum()) if usd_tickers else 0.0
    eq*=max(0.,1-float(prev.sum())*fee-final_usd_exposure*FX_COST_PER_SIDE)
    curve[-1]=eq
    return curve,{"invested_days_pct":round(100*invested/max(1,end-start-1),2),
                  "mean_exposure_pct":round(100*sum(exps)/max(1,len(exps)),2),
                  "rebalance_events":events}

def benchmark(p,start,end,fee):
    # Exposure-matched benchmark: 80% equal-weight buy-and-hold, 20% cash.
    o=p.xs("Open",axis=1,level=1)
    dates=p.index[start:end]
    initial=10000.0
    usd_tickers=[t for t in ASSETS if t in USD_ASSETS]
    usd_weight=len(usd_tickers)/len(ASSETS)
    entry_cost=fee*MAX_EXPOSURE+FX_COST_PER_SIDE*MAX_EXPOSURE*usd_weight
    invested_capital=initial*MAX_EXPOSURE*(1-entry_cost)
    cash=initial*(1-MAX_EXPOSURE)
    units=pd.Series({t:(invested_capital/len(ASSETS))/o.loc[dates[0],t] for t in ASSETS})
    values=[initial]
    for i in range(start,end-1):
        values.append(cash+float((units*o.loc[p.index[i+1],ASSETS]).sum()))
    gross=float((units*o.loc[dates[-1],ASSETS]).sum())
    usd_value=float((units.loc[usd_tickers]*o.loc[dates[-1],usd_tickers]).sum()) if usd_tickers else 0.0
    values[-1]=cash+gross-fee*gross-FX_COST_PER_SIDE*usd_value
    return values

def main():
    global ASSETS
    frames={}; errors=[]
    try:
        fx=load_prices("GBPUSD=X",period="10y")[["Open","Close"]].copy()
        fx=fx.rename(columns={"Open":"GBPUSD_Open","Close":"GBPUSD_Close"})
    except Exception as e:
        raise RuntimeError(f"Unable to load GBP/USD history; refusing mixed-currency backtest: {e}")
    for ticker in ASSETS:
        try:
            d=load_prices(ticker,period="10y")[["Open","Close"]].copy()
            if ticker in USD_ASSETS:
                aligned_fx=fx.reindex(d.index).ffill()
                if aligned_fx[["GBPUSD_Open","GBPUSD_Close"]].isna().any().any():
                    raise ValueError("Missing aligned GBP/USD conversion data")
                d["Open"]=d["Open"]/aligned_fx["GBPUSD_Open"]
                d["Close"]=d["Close"]/aligned_fx["GBPUSD_Close"]
            d=d.rename(columns={"Open":(ticker,"Open"),"Close":(ticker,"Close")})
            frames[ticker]=d
        except Exception as e: errors.append({"ticker":ticker,"error":str(e)})
    if errors or len(frames)!=len(ASSETS): raise RuntimeError(f"Missing price history: {errors}")
    p=pd.concat(frames.values(),axis=1).sort_index()
    p.columns=pd.MultiIndex.from_tuples(p.columns)
    p=p.dropna()
    if len(p)<WARMUP+90: raise RuntimeError(f"Insufficient aligned history: {len(p)}")
    start=max(WARMUP,int(len(p)*.20))
    size=(len(p)-start)//FOLDS
    scenarios=[]
    for fee in COSTS:
        rows=[]
        for k in range(FOLDS):
            lo=start+k*size
            hi=len(p) if k==FOLDS-1 else start+(k+1)*size
            sc,stats=simulate(p,lo,hi,fee)
            bm=benchmark(p,lo,hi,fee)
            sm,bmet=metrics(sc),metrics(bm)
            rows.append({"fold":k+1,"start":str(p.index[lo].date()),"end":str(p.index[hi-1].date()),
                         "strategy":sm,"benchmark_equal_weight_buy_hold":bmet,
                         "cagr_relative_pp":round(sm["cagr_pct"]-bmet["cagr_pct"],4),**stats})
        scenarios.append({"cost_per_side_pct":fee*100,"folds":rows})
    # Leave-one-asset-out and single-asset diagnostics: identify whether results
    # depend on one instrument or only work as a diversified basket.
    original_assets=list(ASSETS)
    asset_diagnostics=[]
    for ticker in original_assets:
        ASSETS=[ticker]
        per_cost=[]
        for fee in COSTS:
            folds=[]
            for k in range(FOLDS):
                lo=start+k*size
                hi=len(p) if k==FOLDS-1 else start+(k+1)*size
                sc,stats=simulate(p,lo,hi,fee)
                bm=benchmark(p,lo,hi,fee)
                sm,bmet=metrics(sc),metrics(bm)
                folds.append({"fold":k+1,"start":str(p.index[lo].date()),"end":str(p.index[hi-1].date()),
                              "strategy":sm,"benchmark":bmet,
                              "relative_cagr_pp":round(sm["cagr_pct"]-bmet["cagr_pct"],4),
                              **stats})
            per_cost.append({"cost_per_side_pct":fee*100,"folds":folds})
        asset_diagnostics.append({"ticker":ticker,"cost_scenarios":per_cost})
    ASSETS=original_assets
    # Leave-one-out portfolio robustness: remove each asset and compare the
    # reduced strategy with buy-and-hold on the same reduced universe.
    leave_one_out=[]
    for removed in original_assets:
        reduced=[t for t in original_assets if t!=removed]
        ASSETS=reduced
        cost_rows=[]
        for fee in COSTS:
            folds=[]
            for k in range(FOLDS):
                lo=start+k*size
                hi=len(p) if k==FOLDS-1 else start+(k+1)*size
                sc,stats=simulate(p,lo,hi,fee)
                bm=benchmark(p,lo,hi,fee)
                sm,bmet=metrics(sc),metrics(bm)
                folds.append({"fold":k+1,"start":str(p.index[lo].date()),"end":str(p.index[hi-1].date()),
                              "strategy":sm,"benchmark":bmet,
                              "relative_cagr_pp":round(sm["cagr_pct"]-bmet["cagr_pct"],4),
                              **stats})
            cost_rows.append({"cost_per_side_pct":fee*100,"folds":folds})
        leave_one_out.append({"excluded_asset":removed,"remaining_assets":reduced,"cost_scenarios":cost_rows})
    ASSETS=original_assets
    rule=("Daily volatility-squeeze breakout. Require 20-day Bollinger bandwidth to be in its "
          "trailing 252-session bottom quintile, then enter on a close above the prior 20-session "
          "high while above the 200-day SMA. Exit below the prior 10-session low or below the "
          "200-day SMA. Close signals apply to the next open-to-open interval. Equal-weight active "
          "assets, cap total exposure at 80%, otherwise hold cash.")
    limitations=[
      "Ten instruments and one Yahoo Finance ten-year request; common history may be shorter; five chronological folds are exploratory.",
      "Squeeze thresholds and lookbacks are fixed rules, not evidence of universal market edge.",
      "USD assets converted to GBP using daily GBP/USD open and close rates; additional 0.10% per-side FX cost on USD turnover. No tax, slippage, market impact, cash interest or detailed dividend reconciliation.",
      "Yahoo adjusted prices and open-to-open execution are simplifying assumptions. Daily GBP/USD bars are aligned by date; they are not timestamp-matched to each exchange's actual execution time, so FX conversion remains an approximation.",
      "The 80%-invested buy-and-hold benchmark matches the strategy's maximum exposure, but is not volatility-matched.",
      "Any promising result requires an untouched holdout and 8-12 weeks forward paper validation.",
      "Research only; production settings and paper balance are not modified."
    ]
    report={"version":"V44","signal_execution_timing":"Signal at prior close applied at current open; P&L measured current open to next open.","reporting_currency":"GBP","usd_assets":sorted(USD_ASSETS),"fx_conversion_cost_per_side_pct":FX_COST_PER_SIDE*100,"generated_utc":datetime.now(timezone.utc).isoformat(),
            "universe":original_assets,"rule":rule,
            "benchmark":"Exposure-matched benchmark: 80% equal-weight buy-and-hold across the same universe and 20% cash, held from each fold start.",
            "execution":"Prior-close signals applied to next open-to-open interval; proportional turnover costs and final liquidation.",
            "bollinger_period":20,"bandwidth_lookback":252,"squeeze_quantile":.20,
            "entry_breakout_sessions":20,"exit_low_sessions":10,"trend_filter_sma_sessions":200,
            "max_exposure_pct":80,"costs_per_side_pct":[x*100 for x in COSTS],
            "results":scenarios,"single_asset_diagnostics":asset_diagnostics,"leave_one_out_diagnostics":leave_one_out,"limitations":limitations}
    (OUT/"v44-report.json").write_text(json.dumps(report,indent=2))
    lines=["# SAFETRADE V44 — GBP-converted ten-asset validation of frozen V24 breakout rules","",f"Generated UTC: {report['generated_utc']}","","Universe: "+", ".join(ASSETS),"",rule,"",
    "| Cost/side | Fold | Dates | Strategy CAGR | Benchmark CAGR | Relative pp | Strategy vol | Benchmark vol | Strategy max DD | Benchmark max DD | Strategy Sharpe | Benchmark Sharpe |",
    "|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for scenario in scenarios:
        for f in scenario["folds"]:
            s,b=f["strategy"],f["benchmark_equal_weight_buy_hold"]
            lines.append(f"| {scenario['cost_per_side_pct']:.2f}% | {f['fold']} | {f['start']} to {f['end']} | {s['cagr_pct']:.3f}% | {b['cagr_pct']:.3f}% | {f['cagr_relative_pp']:+.3f} | {s['annual_volatility_pct']:.3f}% | {b['annual_volatility_pct']:.3f}% | {s['max_drawdown_pct']:.3f}% | {b['max_drawdown_pct']:.3f}% | {s['sharpe_rf0']:.3f} | {b['sharpe_rf0']:.3f} |")
    lines+=["","## Single-asset diagnostics","| Asset | Cost/side | Fold | Strategy CAGR | Buy-and-hold CAGR | Relative pp | Max DD |","|---|---:|---:|---:|---:|---:|---:|"]
    for asset in asset_diagnostics:
        for scenario in asset["cost_scenarios"]:
            for f in scenario["folds"]:
                lines.append(f"| {asset['ticker']} | {scenario['cost_per_side_pct']:.2f}% | {f['fold']} | {f['strategy']['cagr_pct']:.3f}% | {f['benchmark']['cagr_pct']:.3f}% | {f['relative_cagr_pp']:+.3f} | {f['strategy']['max_drawdown_pct']:.3f}% |")
    lines+=["","## Leave-one-asset-out portfolio diagnostics","| Excluded asset | Cost/side | Fold | Strategy CAGR | Reduced-universe buy-and-hold CAGR | Relative pp | Max DD |","|---|---:|---:|---:|---:|---:|---:|"]
    for excluded in leave_one_out:
        for scenario in excluded["cost_scenarios"]:
            for f in scenario["folds"]:
                lines.append(f"| {excluded['excluded_asset']} | {scenario['cost_per_side_pct']:.2f}% | {f['fold']} | {f['strategy']['cagr_pct']:.3f}% | {f['benchmark']['cagr_pct']:.3f}% | {f['relative_cagr_pp']:+.3f} | {f['strategy']['max_drawdown_pct']:.3f}% |")
    lines+=["","## Limitations"]+["- "+x for x in limitations]
    (OUT/"v44-report.md").write_text("\n".join(lines)+"\n")
    print("\n".join(lines))
if __name__=="__main__": main()

# Trigger V42 expanded-universe validation.

# Trigger V42 exposure-matched benchmark validation.

# Trigger V43 GBP FX validation.

# Re-run after adding FX cost to final liquidation.

# Trigger V43 after fixing diagnostic subsets.

# Regenerate corrected V43 report with aligned table headings and FX timing caveat.

# Trigger V44 corrected timing validation.
