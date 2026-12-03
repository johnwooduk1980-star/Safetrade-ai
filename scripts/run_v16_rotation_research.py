from __future__ import annotations
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
import pandas as pd
from bot import load_prices

UNIVERSE=["VUSA.L","MSFT","AAPL"]
COSTS=[0.001,0.0025,0.005]
WARMUP=260
FOLDS=3
DAYS=252
OUT=Path("test-results"); OUT.mkdir(exist_ok=True)

def metrics(values):
    s=pd.Series(values,dtype=float)
    if len(s)<3 or (s<=0).any(): raise ValueError("Invalid equity curve")
    r=s.pct_change().dropna()
    years=len(r)/DAYS
    vol=float(r.std(ddof=1)*math.sqrt(DAYS)*100)
    sharpe=float(r.mean()/r.std(ddof=1)*math.sqrt(DAYS)) if r.std(ddof=1) else 0.0
    return {"total_return_pct":round((s.iloc[-1]/s.iloc[0]-1)*100,4),
            "cagr_pct":round(((s.iloc[-1]/s.iloc[0])**(1/years)-1)*100,4),
            "annual_volatility_pct":round(vol,4),"sharpe_rf0":round(sharpe,4),
            "max_drawdown_pct":round(float((s/s.cummax()-1).min()*100),4)}

def make_weights(prices,start,end):
    close=prices.xs("Close",axis=1,level=1)
    mom=close/close.shift(252)-1
    sma=close.rolling(200).mean()
    weights=pd.DataFrame(0.0,index=prices.index,columns=UNIVERSE)
    current=pd.Series(0.0,index=UNIVERSE)
    for i in range(start,end):
        date=prices.index[i]
        if i>start and date.month!=prices.index[i-1].month:
            prev=prices.index[i-1]
            eligible=[t for t in UNIVERSE if pd.notna(mom.loc[prev,t]) and mom.loc[prev,t]>0 and close.loc[prev,t]>sma.loc[prev,t]]
            current[:]=0.0
            if eligible:
                # Hold only the strongest eligible asset; otherwise remain in cash.
                winner=max(eligible,key=lambda t:float(mom.loc[prev,t]))
                current.loc[winner]=1.0
        weights.loc[date]=current
    return weights

def run_strategy(prices,start,end,fee):
    weights=make_weights(prices,start-WARMUP,end)
    opens=prices.xs("Open",axis=1,level=1)
    equity=10000.0; curve=[equity]; prev=pd.Series(0.0,index=UNIVERSE)
    turnover_events=0; invested=0
    for i in range(start,end-1):
        date,nxt=prices.index[i],prices.index[i+1]
        w=weights.loc[date]
        turnover=float((w-prev).abs().sum())
        if turnover>0: turnover_events+=1
        equity*=max(0.0,1.0-turnover*fee)
        daily=opens.loc[nxt]/opens.loc[date]-1
        equity*=1.0+float((w*daily).sum())
        curve.append(equity)
        invested+=int(w.sum()>0)
        prev=w.copy()
    final=weights.loc[prices.index[end-1]]
    equity*=max(0.0,1.0-float(final.abs().sum())*fee)
    curve[-1]=equity
    return curve,{"rebalance_events":turnover_events,"invested_days_pct":round(100*invested/max(1,end-start-1),2)}

def benchmark(prices,start,end,fee):
    opens=prices.xs("Open",axis=1,level=1); dates=prices.index[start:end]
    units=(10000.0/len(UNIVERSE))/opens.loc[dates[0]]
    curve=[10000.0]
    for i in range(start,end-1):
        curve.append(float((units*opens.loc[prices.index[i+1]]).sum()))
    # Buy at first open and liquidate at final open.
    factor=(1.0-fee)**2
    return [x*factor for x in curve]

def main():
    frames={}; errors=[]
    for ticker in UNIVERSE:
        try:
            d=load_prices(ticker,period="5y")[["Open","Close"]].copy()
            d=d.rename(columns={"Open":(ticker,"Open"),"Close":(ticker,"Close")})
            frames[ticker]=d
        except Exception as e: errors.append({"ticker":ticker,"error":str(e)})
    if errors or len(frames)!=len(UNIVERSE): raise RuntimeError(f"Incomplete data: {errors}")
    p=pd.concat(frames.values(),axis=1).sort_index(); p.columns=pd.MultiIndex.from_tuples(p.columns); p=p.dropna()
    if len(p)<WARMUP+90: raise RuntimeError(f"Insufficient aligned history: {len(p)}")
    start=max(WARMUP,int(len(p)*0.40)); size=(len(p)-start)//FOLDS
    scenarios=[]
    for fee in COSTS:
        rows=[]
        for k in range(FOLDS):
            lo=start+k*size; hi=len(p) if k==FOLDS-1 else start+(k+1)*size
            sc,stats=run_strategy(p,lo,hi,fee); bc=benchmark(p,lo,hi,fee)
            sm,bm=metrics(sc),metrics(bc)
            rows.append({"fold":k+1,"start":str(p.index[lo].date()),"end":str(p.index[hi-1].date()),
                         "strategy":sm,"equal_weight_buy_hold":bm,
                         "cagr_relative_pp":round(sm["cagr_pct"]-bm["cagr_pct"],4),**stats})
        scenarios.append({"cost_per_side_pct":fee*100,"folds":rows})
    report={"version":"V16","generated_utc":datetime.now(timezone.utc).isoformat(),
            "universe":UNIVERSE,
            "rule":"At each month start, rank assets by prior-close 12-month momentum; hold only the strongest asset with positive momentum and close above its 200-day SMA; otherwise hold cash. Rebalance monthly.",
            "execution":"Prior-close signals applied to next-open-to-following-open returns; costs on one-way turnover and final liquidation.",
            "costs_per_side":[x for x in COSTS],"results":scenarios,
            "limitations":["Three assets and three chronological folds; exploratory, concentrated test only.",
             "No cash interest, taxes, FX costs, spread, slippage or market impact.",
             "Yahoo adjusted price data and open-to-open fills are simplifying assumptions.",
             "Fixed rules were specified before this run; no parameter tuning.",
             "A candidate requires untouched holdout and 8-12 weeks forward paper validation.",
             "Research only: no production settings or paper account state changed."]}
    (OUT/"v16-rotation-report.json").write_text(json.dumps(report,indent=2))
    lines=["# SAFETRADE V16 — Relative-strength rotation research","",f"Generated UTC: {report['generated_utc']}","",
           f"Universe: {', '.join(UNIVERSE)}","",report["rule"],"",
           "| Cost/side | Fold | Dates | Strategy CAGR | Equal-weight B&H CAGR | Relative pp | Volatility | Max DD | Sharpe | Invested days | Rebalances |",
           "|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for scenario in scenarios:
        for f in scenario["folds"]:
            s,b=f["strategy"],f["equal_weight_buy_hold"]
            lines.append(f"| {scenario['cost_per_side_pct']:.2f}% | {f['fold']} | {f['start']} to {f['end']} | {s['cagr_pct']:.3f}% | {b['cagr_pct']:.3f}% | {f['cagr_relative_pp']:+.3f} | {s['annual_volatility_pct']:.3f}% | {s['max_drawdown_pct']:.3f}% | {s['sharpe_rf0']:.3f} | {f['invested_days_pct']:.1f}% | {f['rebalance_events']} |")
    lines+=["","## Limitations"]+[f"- {x}" for x in report["limitations"]]
    (OUT/"v16-rotation-report.md").write_text("\n".join(lines)+"\n")
    print("\n".join(lines))
if __name__=="__main__": main()
