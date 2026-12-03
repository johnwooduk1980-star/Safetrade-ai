from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
import pandas as pd
from bot import load_prices

ASSETS=["VUSA.L","VWRL.L","MSFT","AAPL","SGLN.L","IGLT.L","SPY","QQQ","GLD","TLT"]
USD={"MSFT","AAPL","SPY","QQQ","GLD","TLT"}
OUT=Path("test-results")
OUT.mkdir(exist_ok=True)

def main():
    frames={}
    for ticker in ASSETS:
        d=load_prices(ticker,period="10y")
        frames[ticker]=d[["Open","Close"]].copy()
    counts={t:len(d) for t,d in frames.items()}
    union=sorted(set().union(*(set(d.index) for d in frames.values())))
    common=sorted(set.intersection(*(set(d.index) for d in frames.values())))
    common_set=set(common)
    rows=[]
    for ticker,d in frames.items():
        absent=[x for x in union if x not in d.index]
        native_not_common=[x for x in d.index if x not in common_set]
        rows.append({
            "ticker":ticker,"native_rows":len(d),
            "rows_on_common_calendar":sum(x in common_set for x in d.index),
            "native_sessions_removed_by_intersection":len(native_not_common),
            "native_sessions_removed_pct":round(100*len(native_not_common)/max(1,len(d)),3),
            "first_date":str(d.index.min().date()),"last_date":str(d.index.max().date()),
            "missing_from_union_dates":len(absent)
        })
    fx=load_prices("GBPUSD=X",period="10y")[["Open","Close"]]
    fx_rows=[]
    for ticker in sorted(USD):
        idx=frames[ticker].index
        aligned=fx.reindex(idx)
        missing_before=int(aligned["Open"].isna().sum())
        filled=aligned.ffill()
        stale=filled.index[aligned["Open"].isna()]
        fx_rows.append({
            "ticker":ticker,"asset_rows":len(idx),
            "fx_missing_exact_date":missing_before,
            "fx_missing_exact_date_pct":round(100*missing_before/max(1,len(idx)),3),
            "first_asset_date":str(idx.min().date()),
            "last_asset_date":str(idx.max().date()),
            "fx_available_after_ffill":int(filled["Open"].notna().sum()),
            "ffill_substitutions":len(stale)
        })
    report={
        "audit":"V47 common-calendar and FX alignment diagnostics",
        "generated_utc":datetime.now(timezone.utc).isoformat(),
        "method":"Download each symbol's adjusted daily OHLC independently; compare each native session index with the common intersection used by V45. Count FX dates that require forward-fill. No strategy simulation or state writes.",
        "asset_row_counts":counts,
        "union_calendar_rows":len(union),
        "common_intersection_rows":len(common),
        "union_first_date":str(union[0].date()),
        "union_last_date":str(union[-1].date()),
        "common_first_date":str(common[0].date()) if common else None,
        "common_last_date":str(common[-1].date()) if common else None,
        "common_calendar_asset_detail":rows,
        "usd_fx_alignment":fx_rows,
        "limitations":["This quantifies session removal and exact-date FX gaps; it does not establish the P&L impact of restoring native calendars.","Yahoo Finance data can be revised; raw payload hashes and vendor revision IDs are not available from this wrapper.","FX date alignment does not reproduce exchange execution timestamps."]
    }
    (OUT/"v47-calendar-fx-audit.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=="__main__": main()
