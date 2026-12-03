from __future__ import annotations
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
import pandas as pd
from bot import load_prices
ASSETS=["VUSA.L","MSFT","AAPL"]
COSTS=[0.001,0.0025,0.005]
WARMUP=220
FOLDS=3
DAYS=252
MAX_EXPOSURE=.80
OUT=Path("test-results")
OUT.mkdir(exist_ok=True)

def metrics(values):
    s=pd.Series(values,dtype=float)
    if len(s)<3 or (s<=0).any(): raise ValueError("Invalid equity curve")
    r=s.pct_change().dropna()
    sd=r.std(ddof=1)
    years=len(r)/DAYS
    return {"total_return_pct":round((s.iloc[-1]/s.iloc[0]-1)*100,4),
            "cagr_pct":round(((s.iloc[-1]/s.iloc[0])**(1/years)-1)*100,4),
            "annual_volatility_pct":round(float(sd*math.sqrt(DAYS)*100),4),
            "sharpe_rf0":round(float(r.mean()/sd*math.sqrt(DAYS)),4) if sd else 0.0,
            "max_drawdown_pct":round(float((s/s.cummax()-1).min()*100),4)}

def rsi(c,period=3):
    d=c.diff()
    up=d.clip(lower=0).ewm(alpha=1/period,adjust=False,min_periods=period).mean()
    dn=(-d.clip(upper=0)).ewm(alpha=1/period,adjust=False,min_periods=period).mean()
    rs=up/dn.replace(0,float("nan"))
    return 100-100/(1+rs)

def make_signals(p):
    c=p.xs("Close",axis=1,level=1)
    sma50=c.rolling(50).mean()
    sma200=c.rolling(200).mean()
    strength=c.apply(rsi)
    # Buy a short-term pullback only while the longer trend remains positive.
    enter=(strength<20)&(c>sma200)&(sma50>sma200)
    exit_=(strength>70)|(c<sma50)|(c<sma200)
    return enter,exit_

def simulate(p,start,end,fee):
    o=p.xs("Open",axis=1,level=1)
    enter,exit_=make_signals(p)
    held={t:False for t in ASSETS}
    prev=pd.Series(0.,index=ASSETS)
    eq=10000.
    curve=[eq]
    invested=0
    exposures=[]
    events=0
    for i in range(start,end-1):
        d,nxt=p.index[i],p.index[i+1]
        for t in ASSETS:
            if bool(exit_.loc[d,t]): held[t]=False
            elif bool(enter.loc[d,t]): held[t]=True
        active=[t for t in ASSETS if held[t]]
        now=pd.Series(0.,index=ASSETS)
        if active: now.loc[active]=MAX_EXPOSURE/len(active)
        turnover=float((now-prev).abs().sum())
        events+=int(turnover>1e-10)
        eq*=max(0.,1-turnover*fee)
        eq*=1+float((now*(o.loc[nxt,ASSETS]/o.loc[d,ASSETS]-1)).sum())
        curve.append(eq)
        invested+=int(now.sum()>0)
        exposures.append(float(now.sum()))
        prev=now.copy()
    eq*=max(0.,1-float(prev.sum())*fee)
    curve[-1]=eq
    return curve,{"invested_days_pct":round(100*invested/max(1,end-start-1),2),
                  "mean_exposure_pct":round(100*sum(exposures)/max(1,len(exposures)),2),
                  "rebalance_events":events}

def benchmark(p,start,end,fee):
    o=p.xs("Open",axis=1,level=1)
    dates=p.index[start:end]
    units=pd.Series({t:(10000/len(ASSETS))/o.loc[dates[0],t] for t in ASSETS})
    values=[10000.]
    for i in range(start,end-1):
        values.append(float((units*o.loc[p.index[i+1],ASSETS]).sum()))
    return [v*(1-fee)**2 for v in values]

def main():
    frames={}; errors=[]
    for ticker in ASSETS:
        try:
            d=load_prices(ticker,period="5y")[["Open","Close"]].copy()
            d=d.rename(columns={"Open":(ticker,"Open"),"Close":(ticker,"Close")})
            frames[ticker]=d
        except Exception as e: errors.append({"ticker":ticker,"error":str(e)})
    if errors or len(frames)!=len(ASSETS): raise RuntimeError(f"Missing price history: {errors}")
    p=pd.concat(frames.values(),axis=1).sort_index()
    p.columns=pd.MultiIndex.from_tuples(p.columns)
    p=p.dropna()
    if len(p)<WARMUP+90: raise RuntimeError(f"Insufficient aligned history: {len(p)}")
    start=max(WARMUP,int(len(p)*.40))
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
    rule=("Daily trend-pullback strategy. Enter when 3-period RSI falls below 20 while close "
          "remains above the 200-day SMA and the 50-day SMA is above the 200-day SMA. Exit when "
          "RSI rises above 70 or close falls below either the 50-day or 200-day SMA. Signals at "
          "close apply to the next open-to-open interval. Equal-weight active assets, cap total "
          "exposure at 80%, otherwise hold cash.")
    limitations=[
      "Three instruments and one five-year window; three chronological folds are exploratory.",
      "The 3-period RSI pullback rule may be sensitive to market regime and signal frequency.",
      "No FX, tax, spread, slippage, market impact, cash interest or detailed dividend reconciliation.",
      "Yahoo adjusted prices and open-to-open execution are simplifying assumptions.",
      "The equal-weight buy-and-hold benchmark is not volatility-matched.",
      "Any promising result requires an untouched holdout and 8-12 weeks forward paper validation.",
      "Research only; production settings and paper balance are not modified."
    ]
    report={"version":"V25","generated_utc":datetime.now(timezone.utc).isoformat(),
            "universe":ASSETS,"rule":rule,
            "benchmark":"Equal-weight buy-and-hold across VUSA.L, MSFT and AAPL, held from each fold start.",
            "execution":"Prior-close signals applied to next open-to-open interval; proportional turnover costs and final liquidation.",
            "rsi_period":3,"rsi_entry":20,"rsi_exit":70,"trend_filter_sma_sessions":200,
            "pullback_trend_sma_sessions":50,"max_exposure_pct":80,
            "costs_per_side_pct":[x*100 for x in COSTS],"results":scenarios,"limitations":limitations}
    (OUT/"v25-report.json").write_text(json.dumps(report,indent=2))
    lines=["# SAFETRADE V25 — Trend pullback","",f"Generated UTC: {report['generated_utc']}","","Universe: "+", ".join(ASSETS),"",rule,"",
    "| Cost/side | Fold | Dates | Strategy CAGR | Benchmark CAGR | Relative pp | Volatility | Max DD | Sharpe | Invested days | Mean exposure | Rebalances |",
    "|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for scenario in scenarios:
        for f in scenario["folds"]:
            s,b=f["strategy"],f["benchmark_equal_weight_buy_hold"]
            lines.append(f"| {scenario['cost_per_side_pct']:.2f}% | {f['fold']} | {f['start']} to {f['end']} | {s['cagr_pct']:.3f}% | {b['cagr_pct']:.3f}% | {f['cagr_relative_pp']:+.3f} | {s['annual_volatility_pct']:.3f}% | {s['max_drawdown_pct']:.3f}% | {s['sharpe_rf0']:.3f} | {f['invested_days_pct']:.1f}% | {f['mean_exposure_pct']:.1f}% | {f['rebalance_events']} |")
    lines+=["","## Limitations"]+["- "+x for x in limitations]
    (OUT/"v25-report.md").write_text("\n".join(lines)+"\n")
    print("\n".join(lines))
if __name__=="__main__": main()
