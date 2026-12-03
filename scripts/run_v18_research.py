from __future__ import annotations
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
import pandas as pd
from bot import load_prices
ASSETS=["VWRL.L","SGLN.L","IGLT.L"]
RISKY=["VWRL.L","SGLN.L"]
COSTS=[0.001,0.0025,0.005]; WARMUP=260; FOLDS=3; DAYS=252
OUT=Path("test-results"); OUT.mkdir(exist_ok=True)

def metrics(v):
 s=pd.Series(v,dtype=float)
 if len(s)<3 or (s<=0).any(): raise ValueError("Invalid equity curve")
 r=s.pct_change().dropna(); sd=r.std(ddof=1); years=len(r)/DAYS
 return {"total_return_pct":round((s.iloc[-1]/s.iloc[0]-1)*100,4),
 "cagr_pct":round(((s.iloc[-1]/s.iloc[0])**(1/years)-1)*100,4),
 "annual_volatility_pct":round(float(sd*math.sqrt(DAYS)*100),4),
 "sharpe_rf0":round(float(r.mean()/sd*math.sqrt(DAYS)),4) if sd else 0.0,
 "max_drawdown_pct":round(float((s/s.cummax()-1).min()*100),4)}

def weights(p,start,end):
 c=p.xs("Close",axis=1,level=1); mom=c/c.shift(252)-1; sma=c.rolling(200).mean()
 out=pd.DataFrame(0.0,index=p.index,columns=ASSETS); current=pd.Series(0.0,index=ASSETS)
 for i in range(start,end):
  d=p.index[i]
  if i>start and d.month!=p.index[i-1].month:
   prev=p.index[i-1]
   eligible=[t for t in RISKY if pd.notna(mom.loc[prev,t]) and mom.loc[prev,t]>0 and c.loc[prev,t]>sma.loc[prev,t]]
   current[:]=0.0
   if eligible:
    winner=max(eligible,key=lambda t:float(mom.loc[prev,t])); current.loc[winner]=1.0
   else:
    t="IGLT.L"
    if pd.notna(mom.loc[prev,t]) and mom.loc[prev,t]>0 and c.loc[prev,t]>sma.loc[prev,t]: current.loc[t]=1.0
  out.loc[d]=current
 return out

def simulate(p,start,end,fee):
 w=weights(p,start-WARMUP,end); o=p.xs("Open",axis=1,level=1)
 eq=10000.; curve=[eq]; prev=pd.Series(0.,index=ASSETS); n=0; invested=0
 for i in range(start,end-1):
  d,nxt=p.index[i],p.index[i+1]; now=w.loc[d]; turnover=float((now-prev).abs().sum())
  n+=int(turnover>0); eq*=max(0.,1-turnover*fee)
  eq*=1+float((now*(o.loc[nxt]/o.loc[d]-1)).sum()); curve.append(eq)
  invested+=int(now.sum()>0); prev=now.copy()
 eq*=max(0.,1-float(w.loc[p.index[end-1]].sum())*fee); curve[-1]=eq
 return curve,{"rebalance_events":n,"invested_days_pct":round(100*invested/max(1,end-start-1),2)}

def bench(p,start,end,fee):
 o=p.xs("Open",axis=1,level=1); dates=p.index[start:end]
 units=pd.Series({"VWRL.L":6000/o.loc[dates[0],"VWRL.L"],"IGLT.L":4000/o.loc[dates[0],"IGLT.L"]})
 curve=[10000.]
 for i in range(start,end-1): curve.append(float((units*o.loc[p.index[i+1],["VWRL.L","IGLT.L"]]).sum()))
 return [x*(1-fee)**2 for x in curve]

def main():
 frames={}; errors=[]
 for t in ASSETS:
  try:
   d=load_prices(t,period="5y")[["Open","Close"]].copy()
   d=d.rename(columns={"Open":(t,"Open"),"Close":(t,"Close")}); frames[t]=d
  except Exception as e: errors.append({"ticker":t,"error":str(e)})
 if errors or len(frames)!=len(ASSETS): raise RuntimeError(f"Missing price data: {errors}")
 p=pd.concat(frames.values(),axis=1).sort_index(); p.columns=pd.MultiIndex.from_tuples(p.columns); p=p.dropna()
 if len(p)<WARMUP+90: raise RuntimeError(f"Insufficient aligned data: {len(p)}")
 start=max(WARMUP,int(len(p)*.40)); size=(len(p)-start)//FOLDS; scenarios=[]
 for fee in COSTS:
  rows=[]
  for k in range(FOLDS):
   lo=start+k*size; hi=len(p) if k==FOLDS-1 else start+(k+1)*size
   sc,st=simulate(p,lo,hi,fee); bc=bench(p,lo,hi,fee); sm,bm=metrics(sc),metrics(bc)
   rows.append({"fold":k+1,"start":str(p.index[lo].date()),"end":str(p.index[hi-1].date()),
    "strategy":sm,"benchmark_60_40":bm,"cagr_relative_pp":round(sm["cagr_pct"]-bm["cagr_pct"],4),**st})
  scenarios.append({"cost_per_side_pct":fee*100,"folds":rows})
 report={"version":"V18","generated_utc":datetime.now(timezone.utc).isoformat(),"universe":ASSETS,
 "rule":"At each month start, choose the stronger of global equity (VWRL) and gold (SGLN) if 12-month momentum is positive and price is above its 200-day SMA. If neither qualifies, hold UK gilts (IGLT) only when it passes the same absolute trend filter; otherwise cash. Hold one asset at a time.",
 "benchmark":"Static 60% VWRL / 40% IGLT, rebalanced only at fold start for comparison.",
 "execution":"Prior-close signals applied to next-open-to-following-open returns; proportional turnover costs and final liquidation.",
 "costs_per_side_pct":[x*100 for x in COSTS],"results":scenarios,
 "limitations":["Three assets; one five-year data window and three chronological folds, exploratory only.",
 "The benchmark is a static 60/40 portfolio without periodic rebalancing; comparison is not a complete portfolio study.",
 "No cash interest, tax, FX, spread, slippage, market impact or detailed dividend reconciliation.",
 "Yahoo adjusted prices and open-to-open execution are simplifying assumptions.",
 "No parameter tuning; promising results still require untouched holdout and 8-12 weeks forward paper validation.",
 "Research only; production settings and paper balance are not modified."]}
 (OUT/"v18-report.json").write_text(json.dumps(report,indent=2))
 lines=["# SAFETRADE V18 — Defensive dual momentum","",f"Generated UTC: {report['generated_utc']}","",f"Universe: {', '.join(ASSETS)}","",report["rule"],"",
 "| Cost/side | Fold | Dates | Strategy CAGR | 60/40 CAGR | Relative pp | Volatility | Max DD | Sharpe | Invested days | Rebalances |",
 "|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
 for z in scenarios:
  for f in z["folds"]:
   s,b=f["strategy"],f["benchmark_60_40"]
   lines.append(f"| {z['cost_per_side_pct']:.2f}% | {f['fold']} | {f['start']} to {f['end']} | {s['cagr_pct']:.3f}% | {b['cagr_pct']:.3f}% | {f['cagr_relative_pp']:+.3f} | {s['annual_volatility_pct']:.3f}% | {s['max_drawdown_pct']:.3f}% | {s['sharpe_rf0']:.3f} | {f['invested_days_pct']:.1f}% | {f['rebalance_events']} |")
 lines+=["","## Limitations"]+[f"- {x}" for x in report["limitations"]]
 (OUT/"v18-report.md").write_text("\n".join(lines)+"\n"); print("\n".join(lines))
if __name__=="__main__": main()
