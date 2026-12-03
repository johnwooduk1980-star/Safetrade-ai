from __future__ import annotations
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
import pandas as pd
from bot import load_prices
ASSETS=["VUSA.L","MSFT","AAPL"]
COSTS=[0.001,0.0025,0.005]; WARMUP=220; FOLDS=3; DAYS=252
RSI_ENTRY=10.0; HOLD_BARS=5; MAX_EXPOSURE=.60
OUT=Path("test-results"); OUT.mkdir(exist_ok=True)

def rsi(series,period=2):
 delta=series.diff(); gain=delta.clip(lower=0).ewm(alpha=1/period,adjust=False,min_periods=period).mean()
 loss=(-delta.clip(upper=0)).ewm(alpha=1/period,adjust=False,min_periods=period).mean()
 rs=gain/loss.replace(0,float("nan"))
 return 100-100/(1+rs)

def metrics(values):
 s=pd.Series(values,dtype=float)
 if len(s)<3 or (s<=0).any(): raise ValueError("Invalid equity curve")
 r=s.pct_change().dropna(); sd=r.std(ddof=1); years=len(r)/DAYS
 return {"total_return_pct":round((s.iloc[-1]/s.iloc[0]-1)*100,4),
 "cagr_pct":round(((s.iloc[-1]/s.iloc[0])**(1/years)-1)*100,4),
 "annual_volatility_pct":round(float(sd*math.sqrt(DAYS)*100),4),
 "sharpe_rf0":round(float(r.mean()/sd*math.sqrt(DAYS)),4) if sd else 0.0,
 "max_drawdown_pct":round(float((s/s.cummax()-1).min()*100),4)}

def signals(p):
 close=p.xs("Close",axis=1,level=1); sma=close.rolling(200).mean()
 rs=close.apply(rsi)
 return (rs<RSI_ENTRY)&(close>sma)

def simulate(p,start,end,fee):
 o=p.xs("Open",axis=1,level=1); sig=signals(p)
 active={t:0 for t in ASSETS}; prev=pd.Series(0.,index=ASSETS)
 eq=10000.; curve=[eq]; invested=0; exps=[]; events=0
 for i in range(start,end-1):
  d,nxt=p.index[i],p.index[i+1]
  # Signal at today's close; exposure is applied to the next open-to-open interval.
  for t in ASSETS:
   if bool(sig.loc[d,t]): active[t]=HOLD_BARS
  eligible=[t for t in ASSETS if active[t]>0]
  now=pd.Series(0.,index=ASSETS)
  if eligible: now.loc[eligible]=min(MAX_EXPOSURE,MAX_EXPOSURE*len(eligible)/len(ASSETS))/len(eligible)
  turnover=float((now-prev).abs().sum()); events+=int(turnover>1e-10)
  eq*=max(0.,1-turnover*fee)
  eq*=1+float((now*(o.loc[nxt]/o.loc[d]-1)).sum())
  curve.append(eq); invested+=int(now.sum()>0); exps.append(float(now.sum()))
  prev=now.copy()
  for t in ASSETS:
   if active[t]>0: active[t]-=1
 eq*=max(0.,1-float(prev.sum())*fee); curve[-1]=eq
 return curve,{"invested_days_pct":round(100*invested/max(1,end-start-1),2),
 "mean_exposure_pct":round(100*sum(exps)/max(1,len(exps)),2),"rebalance_events":events}

def benchmark(p,start,end,fee):
 o=p.xs("Open",axis=1,level=1); dates=p.index[start:end]
 units=pd.Series({t:(10000/len(ASSETS))/o.loc[dates[0],t] for t in ASSETS})
 values=[10000.]
 for i in range(start,end-1): values.append(float((units*o.loc[p.index[i+1],ASSETS]).sum()))
 return [v*(1-fee)**2 for v in values]

def main():
 frames={}; errors=[]
 for t in ASSETS:
  try:
   d=load_prices(t,period="5y")[["Open","Close"]].copy()
   d=d.rename(columns={"Open":(t,"Open"),"Close":(t,"Close")}); frames[t]=d
  except Exception as e: errors.append({"ticker":t,"error":str(e)})
 if errors or len(frames)!=len(ASSETS): raise RuntimeError(f"Missing price history: {errors}")
 p=pd.concat(frames.values(),axis=1).sort_index(); p.columns=pd.MultiIndex.from_tuples(p.columns); p=p.dropna()
 if len(p)<WARMUP+90: raise RuntimeError(f"Insufficient aligned history: {len(p)}")
 start=max(WARMUP,int(len(p)*.40)); size=(len(p)-start)//FOLDS; scenarios=[]
 for fee in COSTS:
  rows=[]
  for k in range(FOLDS):
   lo=start+k*size; hi=len(p) if k==FOLDS-1 else start+(k+1)*size
   sc,st=simulate(p,lo,hi,fee); bc=benchmark(p,lo,hi,fee); sm,bm=metrics(sc),metrics(bc)
   rows.append({"fold":k+1,"start":str(p.index[lo].date()),"end":str(p.index[hi-1].date()),
    "strategy":sm,"benchmark_equal_weight_buy_hold":bm,"cagr_relative_pp":round(sm["cagr_pct"]-bm["cagr_pct"],4),**st})
  scenarios.append({"cost_per_side_pct":fee*100,"folds":rows})
 report={"version":"V22","generated_utc":datetime.now(timezone.utc).isoformat(),"universe":ASSETS,
 "rule":"Daily trend-filtered short-term mean reversion. At each close, enter an asset when 2-period RSI is below 10 and close is above its 200-day SMA. Hold for five open-to-open sessions, then exit; overlapping signals refresh the five-session holding clock. Equal-weight active positions, cap total exposure at 60%, and otherwise hold cash.",
 "benchmark":"Equal-weight buy-and-hold across VUSA.L, MSFT and AAPL, held from each fold start.",
 "execution":"Close-based signals applied to next open-to-open interval; proportional turnover costs and final liquidation.",
 "rsi_period":2,"rsi_entry":RSI_ENTRY,"hold_bars":HOLD_BARS,"max_exposure_pct":60,
 "costs_per_side_pct":[x*100 for x in COSTS],"results":scenarios,
 "limitations":["Three instruments and one five-year window; three chronological folds are exploratory.",
 "RSI mean-reversion rules can be regime-sensitive and can suffer persistent losses in falling markets.",
 "No FX, tax, spread, slippage, market impact, cash interest or detailed dividend reconciliation.",
 "Yahoo adjusted prices and open-to-open execution are simplifying assumptions.",
 "The equal-weight buy-and-hold benchmark is not volatility-matched.",
 "Fixed rules without parameter tuning; promising results require an untouched holdout and 8-12 weeks forward paper validation.",
 "Research only; production settings and paper balance are not modified."]}
 (OUT/"v22-report.json").write_text(json.dumps(report,indent=2))
 lines=["# SAFETRADE V22 — Trend-filtered mean reversion","",f"Generated UTC: {report['generated_utc']}","",f"Universe: {', '.join(ASSETS)}","",report["rule"],"",
 "| Cost/side | Fold | Dates | Strategy CAGR | Benchmark CAGR | Relative pp | Volatility | Max DD | Sharpe | Invested days | Mean exposure | Rebalances |",
 "|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
 for z in scenarios:
  for f in z["folds"]:
   s,b=f["strategy"],f["benchmark_equal_weight_buy_hold"]
   lines.append(f"| {z['cost_per_side_pct']:.2f}% | {f['fold']} | {f['start']} to {f['end']} | {s['cagr_pct']:.3f}% | {b['cagr_pct']:.3f}% | {f['cagr_relative_pp']:+.3f} | {s['annual_volatility_pct']:.3f}% | {s['max_drawdown_pct']:.3f}% | {s['sharpe_rf0']:.3f} | {f['invested_days_pct']:.1f}% | {f['mean_exposure_pct']:.1f}% | {f['rebalance_events']} |")
 lines+=["","## Limitations"]+[f"- {x}" for x in report["limitations"]]
 (OUT/"v22-report.md").write_text("\n".join(lines)+"\n"); print("\n".join(lines))
if __name__=="__main__": main()
