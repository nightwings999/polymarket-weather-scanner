#!/usr/bin/env python3
"""Systematic screen (2026-12-01 AM): for every open, accepting highest-temp event dated 11-30/12-01/12-02,
compare each cheap (1-10c ask) bucket vs settlement-station models (Open-Meteo), TAF TX and METAR max so far.
Buckets parsed from groupItemTitle; F markets converted. Output: screen.json / screen-print.txt"""
import json, re, math
from pathlib import Path
OUT = Path("/workspace/polymarket-weather/scans/2026-12-05-am")
ev = json.loads((OUT/"events-slim.json").read_text())
om = json.loads((OUT/"wx/open-meteo-summary.json").read_text())["stations"]
md = json.loads((OUT/"wx/metar-daily.json").read_text())
taf = json.loads((OUT/"wx/taf-parsed.json").read_text())
def f(x):
    try: return float(x)
    except Exception: return None
def rhu(x): return math.floor(x+0.5)
def bucket(title):
    t = title.replace("°", "").replace("−","-")
    unit = "F" if "F" in t else "C"
    nums = [int(n) for n in re.findall(r"-?\d+", t)]
    if "or below" in t or "or lower" in t: return unit, -999, nums[0]
    if "or higher" in t or "or above" in t: return unit, nums[0], 999
    if len(nums) == 2: return unit, nums[0], nums[1]
    return unit, nums[0], nums[0]
out=[]; lines=[]
for e in ev:
    t=(e.get("title") or ""); ed=e.get("eventDate") or ""
    if e.get("closed") or "Highest temperature" not in t or ed not in ("2026-12-04","2026-12-05","2026-12-06","2026-12-07"): continue
    m0=re.search(r"ids=([A-Z]{4})", (e.get("markets") or [{}])[0].get("resolutionSource") or e.get("resolutionSource") or "")
    desc=e.get("description") or ""
    icao = m0.group(1) if m0 else ("HKO" if "Hong Kong Observatory" in desc else None)
    if not icao:
        m1=re.search(r"\(([A-Z]{4})\)", desc); icao=m1.group(1) if m1 else None
    mods = {}
    for mn, mv in ((om.get(icao) or {}).get("models") or {}).items():
        d=(mv.get("days") or {}).get(ed)
        if d and d.get("hourly_max") is not None: mods[mn]=(d["hourly_max"], d.get("daily_max"), d.get("hourly_max_time"))
    obs=((md.get(icao) or {}).get("days") or {}).get(ed,{}).get("routine") if icao in md else None
    tx=[x for x in (taf.get(icao) or {}).get("TX",[]) if x["ddhh"][:2]==ed[-2:] or True]
    rows=[]
    for m in e.get("markets") or []:
        if not m.get("acceptingOrders"): continue
        ask=f(m.get("bestAsk")); bid=f(m.get("bestBid"))
        unit,lo,hi=bucket(m.get("groupItemTitle") or "")
        def conv(c): return c*9/5+32 if unit=="F" else c
        hits=[mn for mn,(hm,dm,_) in mods.items() if lo<=rhu(conv(hm))<=hi]
        hits_d=[mn for mn,(hm,dm,_) in mods.items() if dm is not None and lo<=rhu(conv(dm))<=hi]
        obsmax=obs["max_temp"] if obs else None
        dead = obsmax is not None and rhu(conv(obsmax))>hi
        rows.append(dict(bucket=m.get("groupItemTitle"),bid=bid,ask=ask,last=f(m.get("lastTradePrice")),liq=f(m.get("liquidityNum")),
                         model_hits=hits,model_hits_daily=hits_d,dead_by_obs=dead))
    flag=[r for r in rows if r["ask"] is not None and 0.01<=r["ask"]<=0.10 and not r["dead_by_obs"] and (len(r["model_hits"])>=2 or len(r["model_hits_daily"])>=2)]
    rec=dict(title=t,slug=e["slug"],date=ed,icao=icao,vol24=e.get("volume24hr"),models={k:v for k,v in mods.items()},
             obs_max=(obs or {}).get("max_temp"),obs_latest=(obs or {}).get("latest_temp"),obs_latest_local=(obs or {}).get("latest_local"),
             taf_tx=[x["raw"] for x in (taf.get(icao) or {}).get("TX",[])],rows=rows,flags=flag)
    out.append(rec)
    if flag:
        lines.append(f"\n## {t} [{icao}] vol24={e.get('volume24hr')} https://polymarket.com/event/{e['slug']}")
        lines.append(f"  obs max so far={rec['obs_max']} latest={rec['obs_latest']} @ {rec['obs_latest_local']}; TAF TX={rec['taf_tx']}")
        lines.append("  models(hourly,daily,time): "+"; ".join(f"{k}:{v[0]}/{v[1]}@{(v[2] or '')[11:16]}" for k,v in mods.items()))
        for r in rows:
            mk = " <== FLAG" if r in flag else ""
            lines.append(f"    {r['bucket']}: bid={r['bid']} ask={r['ask']} last={r['last']} liq={r['liq']} hits={len(r['model_hits'])}/{len(r['model_hits_daily'])}{' DEAD' if r['dead_by_obs'] else ''}{mk}")
(OUT/"screen.json").write_text(json.dumps(out,indent=1,ensure_ascii=False))
(OUT/"screen-print.txt").write_text("\n".join(lines))
print("\n".join(lines)); print("events screened", len(out), "with flags", sum(1 for r in out if r["flags"]))
