from __future__ import annotations
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
import pandas as pd
from bot import load_prices

UNIVERSE=["VWRL.L","VUSA.L","IGLT.L","SGLN.L"]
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
    sd=r.std(ddof=1)
    return {"total_return_pct":round((s.iloc[-1]/s.iloc[0]-1)*100,4),
      "cagr_pct":round(((s.iloc[-1]/s.iloc[0])**(1/years)-1)*100,4),
      "annual_volatility_pct":round(float(sd*math.sqrt(DAYS)*100),4),
      "sharpe_rf0":round(float(r.mean()/sd*math.sqrt(DAYS)),4) if sd else 0.0,
      "max_drawdown_pct":round(float((s/s.cummax()-1).min()*100),4)}

def make_weights(p,start,end):
    close=p.xs("Close",axis=1,level=1)
    mom=close/close.shift(252)-1
    sma=close.rolling(200).mean()
    vol=close.pct_change().rolling(60).std()*math.sqrt(DAYS)
    out=pd.DataFrame(0.0,index=p.index,columns=UNIVERSE)
    current=pd.Series(0.0,index=UNIVERSE)
    for i in range(start,end):
      date=p.index[i]
      if i>start and date.month!=p.index[i-1].month:
        prev=p.index[i-1]
        eligible=[t for t in UNIVERSE if pd.notna(mom.loc[prev,t]) and pd.notna(vol.loc[prev,t]) and mom.loc[prev,t]>0 and close.loc[prev,t]>sma.loc[prev,t] and vol.loc[prev,t]>0]
        current[:]=0.0
        if eligible:
          inv=pd.Series({t:1.0/float(vol.loc[prev,t]) for t in eligible})
          alloc=inv/inv.sum()
          # No asset can exceed 40%; excess is held as cash.
          alloc=alloc.clip(upper=0.40)
          current.loc[alloc.index]=alloc
      out.loc[date]=current
    return out

def run_strategy(p,start,end,fee):
    w=make_weights(p,start-WARMUP,end); op=p.xs("Open",axis=1,level=1)
    equity=10000.0; curve=[equity]; prev=pd.Series(0.0,index=UNIVERSE)
    events=0; invested=0; gross=[]
    for i in range(start,end-1):
      date,nxt=p.index[i],p.index[i+1]; now=w.loc[date]
      turnover=float((now-prev).abs().sum())
      if turnover>0: events+=1
      equity*=max(0.0,1.0-turnover*fee)
      daily=op.loc[nxt]/op.loc[date]-1
      equity*=1.0+float((now*daily).sum())
      curve.append(equity); prev=now.copy()
      invested+=int(now.sum()>0); gross.append(float(now.sum()))
    equity*=max(0.0,1.0-float(w.loc[p.index[end-1]].sum())*fee)
    curve[-1]=equity
    return curve,{"rebalance_events":events,"invested_days_pct":round(100*invested/max(1,end-start-1),2),
      "mean_gross_exposure_pct":round(100*sum(gross)/max(1,len(gross)),2)}

def benchmark(p,start,end,fee):
    op=p.xs("Open",axis=1,level=1); dates=p.index[start:end]
    units=(10000.0/len(UNIVERSE))/op.loc[dates[0]]
    curve=[10000.0]
    for i in range(start,end-1): curve.append(float((units*op.loc[p.index[i+1]]).sum()))
    return [x*(1-fee)**2 for x in curve]

def main():
    frames={}; errors=[]
    for t in UNIVERSE:
      try:
        d=load_prices(t,period="5y")[["Open","Close"]].copy()
        d=d.rename(columns={"Open":(t,"Open"),"Close":(t,"Close")})
        frames[t]=d
      except Exception as e: errors.append({"ticker":t,"error":str(e)})
    if errors or len(frames)!=len(UNIVERSE): raise RuntimeError(f"Missing price history: {errors}")
    p=pd.concat(frames.values(),axis=1).sort_index(); p.columns=pd.MultiIndex.from_tuples(p.columns); p=p.dropna()
    if len(p)<WARMUP+90: raise RuntimeError(f"Insufficient aligned history: {len(p)}")
    start=max(WARMUP,int(len(p)*0.40)); size=(len(p)-start)//FOLDS; scenarios=[]
    for fee in COSTS:
      rows=[]
      for k in range(FOLDS):
        lo=start+k*size; hi=len(p) if k==FOLDS-1 else start+(k+1)*size
        sc,stats=run_strategy(p,lo,hi,fee); bm=benchmark(p,lo,hi,fee)
        sm,mm=metrics(sc),metrics(bm)
        rows.append({"fold":k+1,"start":str(p.index[lo].date()),"end":str(p.index[hi-1].date()),
          "strategy":sm,"equal_weight_buy_hold":mm,"cagr_relative_pp":round(sm["cagr_pct"]-mm["cagr_pct"],4),**stats})
      scenarios.append({"cost_per_side_pct":fee*100,"folds":rows})
    report={"version":"V17","generated_utc":datetime.now(timezone.utc).isoformat(),"universe":UNIVERSE,
      "rule":"Monthly rebalance. Qualify assets only if prior-close 12-month momentum is positive and close is above 200-day SMA. Allocate inverse 60-day realised volatility weights across qualifying assets, capped at 40% per asset; unallocated capital stays in cash.",
      "execution":"Prior-close signals, next-open-to-following-open returns; proportional turnover costs and final liquidation.",
      "costs_per_side_pct":[x*100 for x in COSTS],"results":scenarios,
      "limitations":["Four UK-listed ETFs provide broader exposure but are not independent risk factors; VWRL and VUSA overlap substantially.",
      "Three chronological folds over one five-year window; exploratory only.",
      "No cash interest, tax, FX costs, spread, slippage, market impact or dividend-specific reconciliation.",
      "Yahoo adjusted price data and open-to-open execution are simplifying assumptions.",
      "Fixed rules; no parameter tuning. Needs untouched holdout and 8-12 weeks forward paper validation.",
      "Research only; no production parameters or paper balance modified."]}
    (OUT/"v17-report.json").write_text(json.dumps(report,indent=2))
    lines=["# SAFETRADE V17 — Diversified trend rotation","",f"Generated UTC: {report['generated_utc']}","",
      f"Universe: {', '.join(UNIVERSE)}","",report["rule"],"",
      "| Cost/side | Fold | Dates | Strategy CAGR | Equal-weight B&H CAGR | Relative pp | Volatility | Max DD | Sharpe | Invested days | Mean exposure | Rebalances |",
      "|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for z in scenarios:
      for f in z["folds"]:
        s,b=f["strategy"],f["equal_weight_buy_hold"]
        lines.append(f"| {z['cost_per_side_pct']:.2f}% | {f['fold']} | {f['start']} to {f['end']} | {s['cagr_pct']:.3f}% | {b['cagr_pct']:.3f}% | {f['cagr_relative_pp']:+.3f} | {s['annual_volatility_pct']:.3f}% | {s['max_drawdown_pct']:.3f}% | {s['sharpe_rf0']:.3f} | {f['invested_days_pct']:.1f}% | {f['mean_gross_exposure_pct']:.1f}% | {f['rebalance_events']} |")
    lines+=["","## Limitations"]+[f"- {x}" for x in report["limitations"]]
    (OUT/"v17-report.md").write_text("\n".join(lines)+"\n"); print("\n".join(lines))
if __name__=="__main__": main()
