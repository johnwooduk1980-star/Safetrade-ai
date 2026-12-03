from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
import pandas as pd
import numpy as np
from bot import yf, _normalise_columns, _completed_daily_candles

ASSETS=["VUSA.L","VWRL.L","MSFT","AAPL","SGLN.L","IGLT.L","SPY","QQQ","GLD","TLT"]
USD={"MSFT","AAPL","SPY","QQQ","GLD","TLT"}
OUT=Path("test-results")
OUT.mkdir(exist_ok=True)

def main():
    frames={}
    source_rows={}
    ohlc_excluded={}
    ohlc_quality_detail={}
    for ticker in ASSETS:
        # This is an audit of native source calendars, so collect raw bars and
        # count vendor OHLC anomalies rather than aborting the whole audit on
        # the first malformed adjusted candle. Invalid rows are excluded.
        d=yf.download(ticker,period="10y",interval="1d",auto_adjust=True,
                      progress=False,threads=False)
        if d.empty:
            raise ValueError(f"No native price history returned for {ticker}.")
        d=_normalise_columns(d)
        required=["Open","High","Low","Close"]
        if any(column not in d.columns for column in required):
            raise ValueError(f"Missing OHLC columns for {ticker}.")
        source_rows[ticker]=len(d)
        d=d.copy()
        missing=d[required].isna().any(axis=1)
        for column in required:
            d[column]=pd.to_numeric(d[column],errors="coerce")
        values=d[required].to_numpy(dtype=float)
        nonfinite=~np.isfinite(values).all(axis=1)
        nonpositive=(values <= 0).any(axis=1)
        high_inconsistent=d["High"] < d[["Open","Close","Low"]].max(axis=1)
        low_inconsistent=d["Low"] > d[["Open","Close","High"]].min(axis=1)
        # The calendar comparison and the V45 strategy use Open/Close only.
        # Flag High/Low inconsistencies, but do not silently drop an otherwise
        # usable Open/Close session from this calendar-only audit.
        oc=d[["Open","Close"]].to_numpy(dtype=float)
        unusable_oc=(~np.isfinite(oc).all(axis=1))|(oc<=0).any(axis=1)|d[["Open","Close"]].isna().any(axis=1)
        ohlc_excluded[ticker]=int(unusable_oc.sum())
        bad=d.loc[missing|nonfinite|nonpositive|high_inconsistent|low_inconsistent,required].head(5)
        ohlc_quality_detail[ticker]={
            "missing_ohlc_rows":int(missing.sum()),
            "nonfinite_ohlc_rows":int(nonfinite.sum()),
            "nonpositive_ohlc_rows":int(nonpositive.sum()),
            "high_inconsistent_rows":int(high_inconsistent.sum()),
            "low_inconsistent_rows":int(low_inconsistent.sum()),
            "unusable_open_close_rows_excluded":int(unusable_oc.sum()),
            "high_low_anomalies_flagged_not_excluded":int((high_inconsistent|low_inconsistent).sum()),
            "sample_flagged_rows":[
                {"date":str(index.date()),**{col:(float(row[col]) if pd.notna(row[col]) else None) for col in required}}
                for index,row in bad.iterrows()
            ]
        }
        d=d.loc[~unusable_oc].copy()
        if d.index.has_duplicates or not d.index.is_monotonic_increasing:
            raise ValueError(f"Duplicate or unsorted source timestamps for {ticker}.")
        d=_completed_daily_candles(d,ticker)
        if d.empty:
            raise ValueError(f"No valid completed native sessions for {ticker}.")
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
    # FX has a weekday market calendar, not the US equity calendar. Fetch
    # native FX bars directly so US equity holidays do not discard valid FX days.
    fx=yf.download("GBPUSD=X",period="10y",interval="1d",auto_adjust=True,
                   progress=False,threads=False)
    if fx.empty:
        raise ValueError("No FX history returned for GBPUSD=X.")
    fx=_normalise_columns(fx)
    required_fx=["Open","Close"]
    if any(column not in fx.columns for column in required_fx):
        raise ValueError("FX history is missing Open or Close.")
    fx=fx.dropna(subset=required_fx)[required_fx].copy()
    for column in required_fx:
        fx[column]=pd.to_numeric(fx[column],errors="coerce")
    if fx.empty or not fx.index.is_monotonic_increasing or fx.index.has_duplicates:
        raise ValueError("FX history is empty, duplicated, or not chronological.")
    fx_values=fx.to_numpy(dtype=float)
    if not np.isfinite(fx_values).all() or (fx_values <= 0).any():
        raise ValueError("FX history contains non-finite or non-positive values.")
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
        "source_row_counts":source_rows,
        "asset_row_counts":counts,
        "unusable_open_close_rows_excluded":ohlc_excluded,
        "ohlc_quality_detail":ohlc_quality_detail,
        "unusable_open_close_row_pct":{t:round(100*ohlc_excluded[t]/max(1,source_rows[t]),3) for t in ASSETS},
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
