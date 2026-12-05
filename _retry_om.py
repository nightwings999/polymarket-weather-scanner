#!/usr/bin/env python3
"""Retry failed (non-UKMO) Open-Meteo requests for 2026-12-01 AM scan."""
import json, time, urllib.parse, urllib.request
from pathlib import Path
from datetime import datetime, timezone, timedelta
CST = timezone(timedelta(hours=8))
P = Path("/workspace/polymarket-weather/scans/2026-12-05-am/wx/open-meteo-stations.json")
om = json.loads(P.read_text())
left = []
for e in om["errors"]:
    if e["model"] == "ukmo_seamless_global":
        left.append(e); continue
    meta = om["stations"][e["station"]]["meta"]
    q = {"latitude": meta["lat"], "longitude": meta["lon"], "hourly": "temperature_2m",
         "daily": "temperature_2m_max,temperature_2m_min", "timezone": meta["tz"],
         "past_days": 1, "forecast_days": 4, "models": e["model"]}
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q)
    ok = False
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as r:
                data = json.loads(r.read())
            ok = True; break
        except Exception as ex:
            err = str(ex); time.sleep(2)
    if ok:
        h = data.get("hourly") or {}
        om["stations"][e["station"]]["models"][e["model"]] = {
            "latitude_used": data.get("latitude"), "longitude_used": data.get("longitude"),
            "elevation": data.get("elevation"), "utc_offset_seconds": data.get("utc_offset_seconds"),
            "daily": data.get("daily"), "hourly": {"time": h.get("time"), "temperature_2m": h.get("temperature_2m")},
            "retried_at": datetime.now(CST).isoformat(timespec="seconds")}
        print("OK", e["station"], e["model"])
    else:
        e["retry_error"] = err; left.append(e); print("FAIL", e["station"], e["model"], err)
om["errors"] = left
om["retry_done_at"] = datetime.now(CST).isoformat(timespec="seconds")
P.write_text(json.dumps(om, indent=2, ensure_ascii=False))
