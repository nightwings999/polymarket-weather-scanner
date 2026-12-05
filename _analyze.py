#!/usr/bin/env python3
"""Analyze 2026-12-01 AM weather scan: METAR/TAF, official, models vs books."""
from __future__ import annotations
import json, math, re
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import defaultdict
from zoneinfo import ZoneInfo

OUT = Path("/workspace/polymarket-weather/scans/2026-12-05-am")
WX = OUT / "wx"
CST = timezone(timedelta(hours=8))

def save_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str))

def fnum(x):
    try:
        return float(x)
    except Exception:
        return None

def round_half_up(x: float) -> int:
    return math.floor(x + 0.5)

# ---------------- METAR ----------------
TGRP = re.compile(r"\bT([01])(\d{3})[01]\d{3}\b")
BODY = re.compile(r"\s(M?\d{1,2})/(M?\d{1,2}|//)\s")
SPECI_START = re.compile(r"^(?:[A-Z]{4}\s+)?SPECI\b")

def parse_body_temp(s):
    if s is None:
        return None
    s = s.strip()
    if s.startswith("M"):
        return -int(s[1:])
    return int(s)

def parse_raw_temp(raw: str):
    if not raw:
        return None, None, False
    # T group may appear in remarks
    m = TGRP.search(raw)
    if m:
        sign = -1 if m.group(1) == "1" else 1
        tenths = int(m.group(2))
        val = sign * tenths / 10.0
        return val, "T", True
    m = BODY.search(" " + raw + " ")
    if m:
        return parse_body_temp(m.group(1)), "body", True
    return None, None, False

def is_speci(raw: str, metar_type: str | None) -> bool:
    if (metar_type or "").upper() == "SPECI":
        return True
    if not raw:
        return False
    line = raw.strip()
    # drop leading METAR/SPECI station if present
    if line.startswith("SPECI ") or " SPECI " in line[:20]:
        return True
    return bool(re.match(r"^(?:METAR\s+)?[A-Z]{4}\s+SPECI\b", line)) or line.startswith("SPECI")

TZ_BY_ICAO = {
    "RKSI": "Asia/Seoul", "RJTT": "Asia/Tokyo", "VHHH": "Asia/Hong_Kong",
    "RKPK": "Asia/Seoul", "ZHHH": "Asia/Shanghai", "ZSPD": "Asia/Shanghai",
    "ZSSS": "Asia/Shanghai", "ZUCK": "Asia/Shanghai", "ZBAA": "Asia/Shanghai",
    "ZGGG": "Asia/Shanghai", "ZGSZ": "Asia/Shanghai", "ZSQD": "Asia/Shanghai",
    "WSSS": "Asia/Singapore", "RCSS": "Asia/Taipei", "RPLL": "Asia/Manila",
    "WMKK": "Asia/Kuala_Lumpur", "NZWN": "Pacific/Auckland", "LFPB": "Europe/Paris",
    "EDDM": "Europe/Berlin", "EGLC": "Europe/London", "EGLL": "Europe/London",
    "EHAM": "Europe/Amsterdam", "EFHK": "Europe/Helsinki", "UUEE": "Europe/Moscow",
    "LIMC": "Europe/Rome", "FACT": "Africa/Johannesburg",
    "SAEZ": "America/Argentina/Buenos_Aires", "SBGR": "America/Sao_Paulo",
    "MMMX": "America/Mexico_City", "KDAL": "America/Chicago", "KATL": "America/New_York",
    "KHOU": "America/Chicago", "KAUS": "America/Chicago", "KDEN": "America/Denver",
    "KLGA": "America/New_York", "KMIA": "America/New_York", "KLAX": "America/Los_Angeles",
    "KSFO": "America/Los_Angeles", "KSEA": "America/Los_Angeles", "KORD": "America/Chicago",
    "KMDW": "America/Chicago", "CYYZ": "America/Toronto", "LTAC": "Europe/Istanbul",
    "LTFM": "Europe/Istanbul", "OEJN": "Asia/Riyadh", "OPKC": "Asia/Karachi",
    "MPMG": "America/Panama", "UUWW": "Europe/Moscow", "ZUUU": "Asia/Shanghai",
    "LEMD": "Europe/Madrid", "VILK": "Asia/Kolkata", "EPWA": "Europe/Warsaw",
}

metar_json = json.loads((WX / "metar-json.json").read_text())
daily = defaultdict(lambda: defaultdict(list))  # icao -> local_date -> obs list

for rec in metar_json:
    icao = rec.get("icaoId")
    raw = rec.get("rawOb") or ""
    speci = is_speci(raw, rec.get("metarType"))
    tval, src, ok = parse_raw_temp(raw)
    if tval is None and rec.get("temp") is not None:
        tval, src, ok = float(rec["temp"]), "json_temp", True
    tzname = TZ_BY_ICAO.get(icao, "UTC")
    tz = ZoneInfo(tzname)
    obs_epoch = rec.get("obsTime")
    if obs_epoch:
        utc = datetime.fromtimestamp(obs_epoch, tz=timezone.utc)
    else:
        rt = rec.get("reportTime")
        utc = datetime.fromisoformat(rt.replace("Z", "+00:00")) if rt else None
    if utc is None:
        continue
    local = utc.astimezone(tz)
    rounded = round_half_up(tval) if tval is not None else None
    item = {
        "utc": utc.isoformat(),
        "local": local.isoformat(timespec="seconds"),
        "local_date": local.date().isoformat(),
        "local_hm": local.strftime("%H:%M"),
        "raw": raw,
        "temp": tval,
        "src": src,
        "rounded": rounded,
        "speci": speci,
        "metarType": rec.get("metarType"),
        "has_T": src == "T",
    }
    daily[icao][item["local_date"]].append(item)

# summarize per station/date using routine only
metar_summary = {}
for icao, dates in daily.items():
    metar_summary[icao] = {"tz": TZ_BY_ICAO.get(icao), "days": {}}
    for d, rows in sorted(dates.items()):
        rows_sorted = sorted(rows, key=lambda x: x["local"])
        routine = [r for r in rows_sorted if not r["speci"] and r["temp"] is not None]
        speci_rows = [r for r in rows_sorted if r["speci"] and r["temp"] is not None]
        def extrema(xs):
            if not xs:
                return None
            mx = max(xs, key=lambda r: (r["temp"], r["local"]))
            mn = min(xs, key=lambda r: (r["temp"], r["local"]))
            n_t = sum(1 for r in xs if r["has_T"])
            return {
                "n": len(xs),
                "n_with_T": n_t,
                "max_temp": mx["temp"],
                "max_src": mx["src"],
                "max_rounded": mx["rounded"],
                "max_local": mx["local"],
                "max_raw": mx["raw"],
                "min_temp": mn["temp"],
                "min_src": mn["src"],
                "min_rounded": mn["rounded"],
                "min_local": mn["local"],
                "min_raw": mn["raw"],
                "latest": xs[-1]["raw"],
                "latest_local": xs[-1]["local"],
                "latest_temp": xs[-1]["temp"],
                "latest_rounded": xs[-1]["rounded"],
            }
        metar_summary[icao]["days"][d] = {
            "routine": extrema(routine),
            "all_incl_speci": extrema([r for r in rows_sorted if r["temp"] is not None]),
            "n_speci": len(speci_rows),
        }

save_json(WX / "metar-daily.json", metar_summary)

# ---------------- TAF ----------------
taf_text = (WX / "taf-key.txt").read_text()
# split blocks starting with TAF
blocks = re.split(r"(?=^TAF\b)", taf_text, flags=re.M)
taf_parsed = {}
TX = re.compile(r"\bTX(M?\d{2})/(\d{4})Z")
TN = re.compile(r"\bTN(M?\d{2})/(\d{4})Z")
HDR = re.compile(r"^TAF(?:\s+COR)?(?:\s+AMD)?\s+([A-Z]{4})\s+(\d{6}Z)")

def taf_temp(s):
    s = s.strip()
    if s.startswith("M"):
        return -int(s[1:])
    return int(s)

for blk in blocks:
    blk = blk.strip()
    if not blk.startswith("TAF"):
        continue
    # first line header
    first = blk.splitlines()[0]
    m = HDR.search(blk.replace("\n", " "))
    # more robust
    hm = re.search(r"TAF(?:\s+COR)?(?:\s+AMD)?\s+([A-Z]{4})\s+(\d{6}Z)", blk)
    if not hm:
        continue
    icao, issued = hm.group(1), hm.group(2)
    txs = [{"raw": m.group(0), "temp": taf_temp(m.group(1)), "ddhh": m.group(2)} for m in TX.finditer(blk)]
    tns = [{"raw": m.group(0), "temp": taf_temp(m.group(1)), "ddhh": m.group(2)} for m in TN.finditer(blk)]
    taf_parsed[icao] = {"issued": issued, "raw": " ".join(blk.split()), "TX": txs, "TN": tns}

save_json(WX / "taf-parsed.json", taf_parsed)

# ---------------- Open-Meteo hourly peaks ----------------
om = json.loads((WX / "open-meteo-stations.json").read_text())

def hourly_peaks(model_obj, tzname):
    hourly = model_obj.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    by_date = {}
    tz = ZoneInfo(tzname)
    for t, v in zip(times, temps):
        if v is None or t is None:
            continue
        # times are already in requested timezone (local clock, no offset in string)
        try:
            dt = datetime.fromisoformat(t)
        except Exception:
            continue
        d = dt.date().isoformat()
        rec = by_date.setdefault(d, {"max": v, "max_time": t, "min": v, "min_time": t})
        if v > rec["max"]:
            rec["max"] = v
            rec["max_time"] = t
        if v < rec["min"]:
            rec["min"] = v
            rec["min_time"] = t
    out = {}
    for d, rec in by_date.items():
        out[d] = {
            "hourly_max": rec["max"],
            "hourly_max_time": rec["max_time"],
            "hourly_max_rounded": round_half_up(rec["max"]),
            "hourly_min": rec["min"],
            "hourly_min_time": rec["min_time"],
            "hourly_min_rounded": round_half_up(rec["min"]),
        }
    return out

om_summary = {"fetched_at": om.get("fetched_at"), "errors": om.get("errors"), "stations": {}}
for sid, s in om.get("stations", {}).items():
    meta = s.get("meta") or {}
    tzname = meta.get("tz") or "UTC"
    entry = {"meta": meta, "models": {}}
    for model, mv in (s.get("models") or {}).items():
        daily_om = mv.get("daily") or {}
        days = daily_om.get("time") or []
        dmax = daily_om.get("temperature_2m_max") or []
        dmin = daily_om.get("temperature_2m_min") or []
        peaks = hourly_peaks(mv, tzname)
        model_days = {}
        for i, d in enumerate(days):
            rec = peaks.get(d, {})
            raw_max = dmax[i] if i < len(dmax) else None
            raw_min = dmin[i] if i < len(dmin) else None
            model_days[d] = {
                "daily_max": raw_max,
                "daily_max_rounded": round_half_up(raw_max) if raw_max is not None else None,
                "daily_min": raw_min,
                "daily_min_rounded": round_half_up(raw_min) if raw_min is not None else None,
                **rec,
                "latitude_used": mv.get("latitude_used"),
                "longitude_used": mv.get("longitude_used"),
            }
        # include hourly-only days not in daily
        for d, rec in peaks.items():
            model_days.setdefault(d, rec)
        entry["models"][model] = {
            "latitude_used": mv.get("latitude_used"),
            "longitude_used": mv.get("longitude_used"),
            "days": model_days,
        }
    om_summary["stations"][sid] = entry

save_json(WX / "open-meteo-summary.json", om_summary)

# ---------------- official parsed ----------------
RAW = WX / "official-raw"
official = {}
# HKO
fnd = json.loads((RAW / "hko_fnd.json").read_text())
flw = json.loads((RAW / "hko_flw.json").read_text())
rhr = json.loads((RAW / "hko_rhrread.json").read_text())
ext = {}
extract_days = {}
for month, prefix in (("11", "hko_extract_nov"), ("12", "hko_extract_dec")):
    ext = {}
    for cand in (f"{prefix}.json", f"{prefix}.html", f"{prefix}.xml"):
        fp = RAW / cand
        if not fp.exists():
            continue
        txt = fp.read_text()
        try:
            ext = json.loads(txt)
            break
        except Exception:
            official_extract_raw_name = cand
            ext = {"_raw_file": cand, "_raw_preview": txt[:400], "stn": {"data": [{}]}}
            break
    daydata = (((ext.get("stn") or {}).get("data") or [{}])[0].get("dayData") or [])
    for row in daydata:
        if not row or not re.match(r"^\d{2}$", str(row[0])):
            continue
        extract_days[f"2026-{month}-{row[0]}"] = {
        "pressure": row[1],
        "abs_max": fnum(row[2]),
        "mean": fnum(row[3]),
        "abs_min": fnum(row[4]),
        "dew": fnum(row[5]) if len(row) > 5 else None,
        "rh": row[6] if len(row) > 6 else None,
        "cloud": row[7] if len(row) > 7 else None,
        "rain": row[8] if len(row) > 8 else None,
        "raw": row,
    }
hko_now = None
for item in ((rhr.get("temperature") or {}).get("data") or []):
    if item.get("place") == "Hong Kong Observatory":
        hko_now = item
        break
official["hko"] = {
    "fnd_update": fnd.get("updateTime"),
    "flw_update": flw.get("updateTime"),
    "rhr_update": rhr.get("updateTime"),
    "forecast": [
        {
            "date": x.get("forecastDate"),
            "weather": x.get("forecastWeather"),
            "max": (x.get("forecastMaxtemp") or {}).get("value"),
            "min": (x.get("forecastMintemp") or {}).get("value"),
        }
        for x in (fnd.get("weatherForecast") or [])
    ],
    "today_flw": {"period": flw.get("forecastPeriod"), "desc": flw.get("forecastDesc"), "outlook": flw.get("outlook")},
    "rhr_hko": hko_now,
    "rhr_all": (rhr.get("temperature") or {}).get("data"),
    "mintempFrom00To09": rhr.get("mintempFrom00To09"),
    "extract_through": max(extract_days) if extract_days else None,
    "extract": extract_days,
}

# JMA
jma_fc = json.loads((RAW / "jma_tokyo_forecast.json").read_text())
jma_ov = json.loads((RAW / "jma_tokyo_overview.json").read_text())
official["jma"] = {
    "overview_time": jma_ov.get("reportDatetime"),
    "overview_area": jma_ov.get("targetArea"),
    "overview_text": jma_ov.get("text"),
    "short_temps": None,
    "week_temps_tokyo": None,
}
if isinstance(jma_fc, list) and jma_fc:
    for ts in jma_fc[0].get("timeSeries") or []:
        for a in ts.get("areas") or []:
            name = (a.get("area") or {}).get("name")
            if name == "東京" and a.get("temps"):
                official["jma"]["short_temps"] = {
                    "reportDatetime": jma_fc[0].get("reportDatetime"),
                    "timeDefines": ts.get("timeDefines"),
                    "temps": a.get("temps"),
                    "note": "JMA 东京站点/地方，不是羽田结算站",
                }
    if len(jma_fc) > 1:
        for ts in jma_fc[1].get("timeSeries") or []:
            for a in ts.get("areas") or []:
                name = (a.get("area") or {}).get("name")
                if name == "東京" and (a.get("tempsMax") or a.get("tempsMin")):
                    official["jma"]["week_temps_tokyo"] = {
                        "reportDatetime": jma_fc[1].get("reportDatetime"),
                        "timeDefines": ts.get("timeDefines"),
                        "tempsMax": a.get("tempsMax"),
                        "tempsMaxUpper": a.get("tempsMaxUpper"),
                        "tempsMaxLower": a.get("tempsMaxLower"),
                        "tempsMin": a.get("tempsMin"),
                        "tempsMinUpper": a.get("tempsMinUpper"),
                        "tempsMinLower": a.get("tempsMinLower"),
                        "note": "JMA 东京站点/地方，不是羽田结算站",
                    }

save_json(WX / "official-parsed.json", official)

# ---------------- focus print / comparisons ----------------
def model_cluster(sid, date):
    s = om_summary["stations"].get(sid) or {}
    rows = []
    for model, mv in (s.get("models") or {}).items():
        day = (mv.get("days") or {}).get(date) or {}
        if not day:
            continue
        rows.append({
            "model": model,
            "hourly_max": day.get("hourly_max"),
            "hourly_max_time": day.get("hourly_max_time"),
            "hourly_max_rounded": day.get("hourly_max_rounded"),
            "daily_max": day.get("daily_max"),
            "daily_max_rounded": day.get("daily_max_rounded"),
            "hourly_min": day.get("hourly_min"),
            "hourly_min_time": day.get("hourly_min_time"),
            "hourly_min_rounded": day.get("hourly_min_rounded"),
            "lat": mv.get("latitude_used"),
            "lon": mv.get("longitude_used"),
        })
    return rows

inv = json.loads((OUT / "inventory.json").read_text())
focus_slugs = [
    "highest-temperature-in-seoul-on-november-28-2026",
    "highest-temperature-in-seoul-on-november-29-2026",
    "highest-temperature-in-seoul-on-november-30-2026",
    "highest-temperature-in-seoul-on-december-1-2026",
    "lowest-temperature-in-seoul-on-november-28-2026",
    "lowest-temperature-in-seoul-on-november-29-2026",
    "lowest-temperature-in-seoul-on-november-30-2026",
    "lowest-temperature-in-seoul-on-december-1-2026",
    "highest-temperature-in-tokyo-on-november-28-2026",
    "highest-temperature-in-tokyo-on-november-29-2026",
    "highest-temperature-in-tokyo-on-november-30-2026",
    "highest-temperature-in-tokyo-on-december-1-2026",
    "lowest-temperature-in-tokyo-on-november-28-2026",
    "lowest-temperature-in-tokyo-on-november-29-2026",
    "lowest-temperature-in-tokyo-on-november-30-2026",
    "lowest-temperature-in-tokyo-on-december-1-2026",
    "highest-temperature-in-hong-kong-on-november-28-2026",
    "highest-temperature-in-hong-kong-on-november-29-2026",
    "highest-temperature-in-hong-kong-on-november-30-2026",
    "highest-temperature-in-hong-kong-on-december-1-2026",
    "lowest-temperature-in-hong-kong-on-november-28-2026",
    "lowest-temperature-in-hong-kong-on-november-29-2026",
    "lowest-temperature-in-hong-kong-on-november-30-2026",
    "lowest-temperature-in-hong-kong-on-december-1-2026",
    "highest-temperature-in-seoul-on-december-2-2026",
    "highest-temperature-in-seoul-on-december-3-2026",
    "lowest-temperature-in-seoul-on-december-2-2026",
    "lowest-temperature-in-seoul-on-december-3-2026",
    "highest-temperature-in-tokyo-on-december-2-2026",
    "highest-temperature-in-tokyo-on-december-3-2026",
    "lowest-temperature-in-tokyo-on-december-2-2026",
    "lowest-temperature-in-tokyo-on-december-3-2026",
    "highest-temperature-in-hong-kong-on-december-2-2026",
    "highest-temperature-in-hong-kong-on-december-3-2026",
    "lowest-temperature-in-hong-kong-on-december-2-2026",
    "lowest-temperature-in-hong-kong-on-december-3-2026",
    "highest-temperature-in-seoul-on-december-4-2026",
    "lowest-temperature-in-seoul-on-december-4-2026",
    "highest-temperature-in-tokyo-on-december-4-2026",
    "lowest-temperature-in-tokyo-on-december-4-2026",
    "highest-temperature-in-hong-kong-on-december-4-2026",
    "lowest-temperature-in-hong-kong-on-december-4-2026",
    "highest-temperature-in-seoul-on-december-5-2026",
    "lowest-temperature-in-seoul-on-december-5-2026",
    "highest-temperature-in-tokyo-on-december-5-2026",
    "lowest-temperature-in-tokyo-on-december-5-2026",
    "highest-temperature-in-hong-kong-on-december-5-2026",
    "lowest-temperature-in-hong-kong-on-december-5-2026",
    "highest-temperature-in-seoul-on-december-6-2026",
    "lowest-temperature-in-seoul-on-december-6-2026",
    "highest-temperature-in-tokyo-on-december-6-2026",
    "lowest-temperature-in-tokyo-on-december-6-2026",
    "highest-temperature-in-hong-kong-on-december-6-2026",
    "lowest-temperature-in-hong-kong-on-december-6-2026",
]

# also other open highest-temp Nov 23-25 with liquidity and cheap asks
extra = []
for e in inv["inventory"]:
    t = (e.get("title") or "").lower()
    if "highest temperature" not in t:
        continue
    ed = e.get("eventDate") or ""
    if e.get("closed"):
        continue
    if ed < "2026-12-03" or ed > "2026-12-07":
        continue
    if e.get("slug") in focus_slugs:
        continue
    v24 = fnum(e.get("volume24hr")) or 0
    liq = fnum(e.get("liquidity")) or 0
    cheap = [m for m in e["markets"] if fnum(m.get("ask")) is not None and 0.01 <= fnum(m["ask"]) <= 0.12 and m.get("acc")]
    if v24 >= 4000 or (cheap and liq >= 8000 and v24 >= 1500):
        extra.append(e.get("slug"))

comparisons = {
    "fetched_inventory": inv.get("fetched_at_asia_shanghai"),
    "focus": {},
    "other_high_vol": extra,
}

# print human summary
lines = []
def p(s=""):
    lines.append(s)
    print(s)

def show_metar(icao, dates):
    info = metar_summary.get(icao, {})
    p(f"  METAR {icao} tz={info.get('tz')}")
    for d in dates:
        day = (info.get("days") or {}).get(d)
        if not day:
            p(f"    {d}: no routine METAR in window")
            continue
        r = day["routine"]
        if not r:
            p(f"    {d}: no routine with temp")
            continue
        p(f"    {d} routine n={r['n']} T-groups={r['n_with_T']} max={r['max_temp']}C ({r['max_src']}) rounded={r['max_rounded']} at {r['max_local']}")
        p(f"         max raw: {r['max_raw']}")
        p(f"         min={r['min_temp']}C rounded={r['min_rounded']} at {r['min_local']}")
        p(f"         latest {r['latest_temp']}C at {r['latest_local']}: {r['latest']}")

def show_taf(icao):
    t = taf_parsed.get(icao)
    if not t:
        p(f"  TAF {icao}: missing")
        return
    p(f"  TAF {icao} issued {t['issued']} TX={t['TX']} TN={t['TN']}")
    p(f"       {t['raw'][:400]}")

def show_models(sid, dates, station_coords=None):
    p(f"  Open-Meteo {sid} (grid, not instrument)")
    for d in dates:
        rows = model_cluster(sid, d)
        if not rows:
            p(f"    {d}: no model data")
            continue
        p(f"    {d}:")
        for r in rows:
            p(f"      {r['model']}: hourly_max {r['hourly_max']} at {r['hourly_max_time']} -> {r['hourly_max_rounded']}; daily_max {r['daily_max']}->{r['daily_max_rounded']}; min {r['hourly_min']} at {r['hourly_min_time']}->{r['hourly_min_rounded']}; grid {r['lat']},{r['lon']}")

p("======= TAF FOCUS =======")
for icao in ["RKSI","RJTT","VHHH","ZBAA","ZSPD","ZSQD","LFPB","NZWN","RKPK"]:
    show_taf(icao)
    p()

p("======= METAR FOCUS =======")
for icao, dates in {
    "RKSI": ["2026-12-04","2026-12-05"],
    "RJTT": ["2026-12-04","2026-12-05"],
    "VHHH": ["2026-12-04","2026-12-05"],
}.items():
    show_metar(icao, dates)
    p()

p("======= MODELS FOCUS =======")
show_models("RKSI", ["2026-12-04","2026-12-05","2026-12-06"])
p()
show_models("SEOUL_CITY", ["2026-12-04","2026-12-05","2026-12-06"])
p()
show_models("RJTT", ["2026-12-04","2026-12-05","2026-12-06"])
p()
show_models("TOKYO_CITY", ["2026-12-04","2026-12-05","2026-12-06"])
p()
show_models("HKO", ["2026-12-04","2026-12-05","2026-12-06"])
p()
show_models("VHHH", ["2026-12-04","2026-12-05","2026-12-06"])
p()

# other cities models + metar for high vol nov 23
p("======= OTHER HIGH-VOL Nov24/25 MODELS + METAR =======")
city_map = {
    "beijing": "ZBAA", "shanghai": "ZSPD", "qingdao": "ZSQD", "paris": "LFPB",
    "wellington": "NZWN", "busan": "RKPK", "dallas": "KDAL", "atlanta": "KATL",
    "houston": "KHOU", "amsterdam": "EHAM", "munich": "EDDM", "london": "EGLC",
    "cape town": "FACT", "buenos aires": "SAEZ", "nyc": "KLGA", "seattle": "KSEA",
    "milan": "LIMC", "chicago": "KORD", "toronto": "CYYZ", "los angeles": "KLAX",
    "san francisco": "KSFO", "miami": "KMIA", "austin": "KAUS", "denver": "KDEN",
    "shenzhen": "ZGSZ", "taipei": "RCSS", "ankara": "LTAC", "istanbul": "LTFM",
    "chengdu": "ZUUU", "moscow": "UUWW", "helsinki": "EFHK", "madrid": "LEMD",
    "lucknow": "VILK", "guangzhou": "ZGGG", "warsaw": "EPWA",
}
# print compact
for e in inv["inventory"]:
    t = (e.get("title") or "").lower()
    ed = e.get("eventDate") or ""
    if e.get("closed"):
        continue
    if "highest temperature" not in t:
        continue
    if ed not in ("2026-12-04","2026-12-05","2026-12-06","2026-12-07"):
        continue
    v24 = fnum(e.get("volume24hr")) or 0
    if v24 < 5000 and e.get("slug") not in extra:
        continue
    # skip already focus
    if any(c in t for c in ["seoul","tokyo","hong kong"]):
        continue
    p(f"{e['title']} vol24={v24:.0f} liq={e['liquidity']} {e['url']}")
    for mkt in e["markets"]:
        ask=fnum(mkt["ask"]); bid=fnum(mkt["bid"])
        if (ask is not None and ask>=0.008) or (bid is not None and bid>=0.01):
            flag=" <<" if ask is not None and 0.01<=ask<=0.12 else ""
            p(f"  {mkt['title']}: bid={mkt['bid']} ask={mkt['ask']} last={mkt['last']} spr={mkt['spread']} liq={mkt['liq']}{flag}")
    # station
    sid=None
    for name, icao in city_map.items():
        if name in t:
            sid=icao
            break
    if sid:
        show_taf(sid)
        show_metar(sid, [ed] if ed=="2026-12-05" else ["2026-12-05", ed] if ed>"2026-12-05" else [ed])
        if sid in om_summary["stations"]:
            show_models(sid, [ed])
    p()

(OUT / "analysis-print.txt").write_text("\n".join(lines))
save_json(OUT / "comparisons.json", {
    "metar_summary_focus": {k: metar_summary.get(k) for k in ["RKSI","RJTT","VHHH","ZBAA","ZSPD","ZSQD","LFPB","NZWN"]},
    "taf_focus": {k: taf_parsed.get(k) for k in ["RKSI","RJTT","VHHH","ZBAA","ZSPD","ZSQD","LFPB","NZWN"]},
    "official": official,
    "models_focus": {sid: {d: model_cluster(sid, d) for d in ["2026-12-04","2026-12-05","2026-12-06"]} for sid in ["RKSI","SEOUL_CITY","RJTT","TOKYO_CITY","HKO","VHHH"]},
})
print("\nSAVED analysis-print.txt and summaries")
