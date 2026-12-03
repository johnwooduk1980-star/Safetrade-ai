from __future__ import annotations
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
import pandas as pd
from bot import load_prices
ASSETS=["VUSA.L","VWRL.L","MSFT","AAPL","SGLN.L","IGLT.L"]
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
        exps.append(float(now.sum()))
        prev=now.copy()
    eq*=max(0.,1-float(prev.sum())*fee)
    curve[-1]=eq
    return curve,{"invested_days_pct":round(100*invested/max(1,end-start-1),2),
                  "mean_exposure_pct":round(100*sum(exps)/max(1,len(exps)),2),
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
            # Ex-post diagnostic: scale benchmark daily returns to strategy realised volatility.
            br=pd.Series(bm,dtype=float).pct_change().dropna()
            sr=pd.Series(sc,dtype=float).pct_change().dropna()
            scale=(sr.std(ddof=1)/br.std(ddof=1)) if br.std(ddof=1)>0 else 1.0
            matched=[10000.0]
            for ret in br:
                matched.append(matched[-1]*(1+float(ret)*scale))
            mm=metrics(matched)
            rows.append({"fold":k+1,"start":str(p.index[lo].date()),"end":str(p.index[hi-1].date()),
                         "strategy":sm,"benchmark_equal_weight_buy_hold":bmet,
                         "benchmark_ex_post_volatility_matched":mm,
                         "volatility_match_scale":round(float(scale),4),
                         "cagr_relative_pp":round(sm["cagr_pct"]-bmet["cagr_pct"],4),
                         "cagr_vs_volatility_matched_pp":round(sm["cagr_pct"]-mm["cagr_pct"],4),**stats})
        scenarios.append({"cost_per_side_pct":fee*100,"folds":rows})
    rule=("Daily volatility-squeeze breakout. Require 20-day Bollinger bandwidth to be in its "
          "trailing 252-session bottom quintile, then enter on a close above the prior 20-session "
          "high while above the 200-day SMA. Exit below the prior 10-session low or below the "
          "200-day SMA. Close signals apply to the next open-to-open interval. Equal-weight active "
          "assets, cap total exposure at 80%, otherwise hold cash.")
    limitations=[
      "Six instruments and one five-year window; three chronological folds are exploratory.",
      "Squeeze thresholds and lookbacks are fixed rules, not evidence of universal market edge.",
      "No FX, tax, spread, slippage, market impact, cash interest or detailed dividend reconciliation.",
      "Yahoo adjusted prices and open-to-open execution are simplifying assumptions.",
      "The equal-weight benchmark is not volatility-matched; an ex-post matched-risk diagnostic is included and is not investable.",
      "Any promising result requires an untouched holdout and 8-12 weeks forward paper validation.",
      "Research only; production settings and paper balance are not modified."
    ]
    report={"version":"V27","generated_utc":datetime.now(timezone.utc).isoformat(),
            "universe":ASSETS,"rule":rule,
            "benchmark":"Equal-weight buy-and-hold across six assets plus ex-post volatility-matched diagnostic scaled to strategy realised volatility; diagnostic only, not investable.",
            "execution":"Prior-close signals applied to next open-to-open interval; proportional turnover costs and final liquidation.",
            "bollinger_period":20,"bandwidth_lookback":252,"squeeze_quantile":.20,
            "entry_breakout_sessions":20,"exit_low_sessions":10,"trend_filter_sma_sessions":200,
            "max_exposure_pct":80,"costs_per_side_pct":[x*100 for x in COSTS],
            "results":scenarios,"limitations":limitations}
    (OUT/"v27-report.json").write_text(json.dumps(report,indent=2))
    lines=["# SAFETRADE V27 — Expanded-universe volatility-squeeze breakout","",f"Generated UTC: {report['generated_utc']}","","Universe: "+", ".join(ASSETS),"",rule,"",
    "| Cost/side | Fold | Dates | Strategy CAGR | Equal-weight CAGR | Matched-risk CAGR | vs equal-weight pp | vs matched-risk pp | Max DD | Sharpe |",
    "|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
    for scenario in scenarios:
        for f in scenario["folds"]:
            s,b=f["strategy"],f["benchmark_equal_weight_buy_hold"]
            m=f["benchmark_ex_post_volatility_matched"]
            lines.append(f"| {scenario['cost_per_side_pct']:.2f}% | {f['fold']} | {f['start']} to {f['end']} | {s['cagr_pct']:.3f}% | {b['cagr_pct']:.3f}% | {m['cagr_pct']:.3f}% | {f['cagr_relative_pp']:+.3f} | {f['cagr_vs_volatility_matched_pp']:+.3f} | {s['max_drawdown_pct']:.3f}% | {s['sharpe_rf0']:.3f} |")
    lines+=["","*Matched-risk benchmark is an ex-post diagnostic scaled to strategy realised volatility, not an investable or predictive strategy.*","","## Limitations"]+["- "+x for x in limitations]
    (OUT/"v27-report.md").write_text("\n".join(lines)+"\n")
    print("\n".join(lines))
if __name__=="__main__": main()
