#!/usr/bin/env python3
"""Daily routine-METAR max/min per local date from per-station 72h pulls (wx/metar-single)."""
import re, json
from pathlib import Path
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
TZ={"RPLL":"Asia/Manila","ZBAA":"Asia/Shanghai","LFPB":"Europe/Paris","SAEZ":"America/Argentina/Buenos_Aires","LTAC":"Europe/Istanbul","RJTT":"Asia/Tokyo","RKSI":"Asia/Seoul","VHHH":"Asia/Hong_Kong","ZSPD":"Asia/Shanghai","ZGGG":"Asia/Shanghai","RKPK":"Asia/Seoul","ZSQD":"Asia/Shanghai","ZGSZ":"Asia/Shanghai","RCSS":"Asia/Taipei","WSSS":"Asia/Singapore"}
D=Path("/workspace/polymarket-weather/scans/2026-12-05-am/wx/metar-single")
res={}
for icao,tz in TZ.items():
    days={}
    for line in (D/f"{icao}.txt").read_text().splitlines():
        line=line.strip()
        if not line or line.startswith("SPECI"): continue
        m=re.search(r"\b(\d{2})(\d{2})(\d{2})Z\b",line); t=re.search(r"\s(M?\d{2})/(M?\d{2})?\s",line); T=re.search(r"\bT([01])(\d{3})([01]\d{3})\b",line)
        if not m or not (t or T): continue
        dd,hh,mm=map(int,m.groups())
        anchor=datetime.now(timezone.utc)
        ut=None
        for year,month in ((2026,11),(2026,12),(2026,10)):
            try:
                cand=datetime(year,month,dd,hh,mm,tzinfo=timezone.utc)
            except ValueError:
                continue
            if cand <= anchor + timedelta(hours=8) and cand >= anchor - timedelta(hours=90):
                ut=cand
                break
        if ut is None:
            continue
        loc=ut.astimezone(ZoneInfo(tz))
        val=(-1 if T.group(1)=="1" else 1)*int(T.group(2))/10 if T else int(t.group(1).replace("M","-"))
        k=loc.date().isoformat(); d=days.setdefault(k,{"n":0,"max":None,"max_at":None,"min":None,"T":0})
        d["n"]+=1; d["T"]+= 1 if T else 0
        if d["max"] is None or val>d["max"]: d["max"],d["max_at"]=val,loc.strftime("%H:%M")
        if d["min"] is None or val<d["min"]: d["min"]=val
    res[icao]=days
    for k in sorted(days): print(icao,k,days[k])
(D/"daily.json").write_text(json.dumps(res,indent=1))
