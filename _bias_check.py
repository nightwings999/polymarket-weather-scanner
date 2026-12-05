#!/usr/bin/env python3
"""Compare previous-day scans' station-model hourly max vs realized routine METAR max.
Prefer 72h single-station daily.json when available (batch 40h often under-reports).
"""
import json
from pathlib import Path

B = Path("/workspace/polymarket-weather/scans")
TODAY = B / "2026-12-05-am"

def load_actuals():
    single = TODAY / "wx/metar-single/daily.json"
    batch = TODAY / "wx/metar-daily.json"
    out = {}
    if batch.exists():
        md = json.loads(batch.read_text())
        for icao, rec in md.items():
            days = (rec or {}).get("days") or {}
            for date, d in days.items():
                r = (d or {}).get("routine") or {}
                out.setdefault(icao, {})[date] = {
                    "max_temp": r.get("max_temp"),
                    "n": r.get("n"),
                    "src": "batch",
                }
    if single.exists():
        md = json.loads(single.read_text())
        for icao, days in md.items():
            for date, d in (days or {}).items():
                out.setdefault(icao, {})[date] = {
                    "max_temp": d.get("max"),
                    "n": d.get("n"),
                    "src": "single72",
                    "max_at": d.get("max_at"),
                    "T": d.get("T"),
                }
    return out

actuals = load_actuals()
rows = []
pairs = [("2026-12-04-am", "2026-12-04"), ("2026-12-03-am", "2026-12-03")]
icaos = ["ZBAA","LFPB","SAEZ","LTAC","RJTT","RKSI","VHHH","ZSPD","EFHK","WMKK","WSSS","ZGGG","UUWW","LIMC","NZWN","RKPK","ZGSZ","EHAM","EGLC","EDDM","ZSQD","ZUUU","RCSS","LEMD"]
for scan, date in pairs:
    pth = B / scan / "wx/open-meteo-summary.json"
    if not pth.exists():
        print("missing models", pth)
        continue
    om = json.loads(pth.read_text())["stations"]
    for icao in icaos:
        d = (actuals.get(icao) or {}).get(date)
        act = d["max_temp"] if d else None
        mods = {mn: (mv.get("days") or {}).get(date, {}).get("hourly_max")
                for mn, mv in ((om.get(icao) or {}).get("models") or {}).items()}
        mods = {k: v for k, v in mods.items() if v is not None}
        if not mods:
            continue
        vals = sorted(mods.values())
        n = d["n"] if d else 0
        src = d.get("src") if d else None
        diff = None if act is None else round(act - vals[len(vals)//2], 1)
        print("%s %s %s: actual METAR max=%s (n=%s src=%s); models %.1f-%.1f median %.1f; diff(actual-median)=%s" % (
            scan, icao, date, act, n, src, vals[0], vals[-1], vals[len(vals)//2], diff))
        rows.append(dict(scan=scan, icao=icao, date=date, actual=act, n=n, src=src, models=mods, diff=diff))
(TODAY / "bias-check.json").write_text(json.dumps(rows, indent=1))
print("wrote", TODAY / "bias-check.json", "rows", len(rows))
