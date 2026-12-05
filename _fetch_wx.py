#!/usr/bin/env python3
"""Fetch official weather, models, and CLOB books for 2026-12-01 AM weather scan."""
from __future__ import annotations
import json, re, time, urllib.parse, urllib.request, ssl
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

OUT = Path("/workspace/polymarket-weather/scans/2026-12-05-am")
WX = OUT / "wx"
WX.mkdir(parents=True, exist_ok=True)
CST = timezone(timedelta(hours=8))
NOW = datetime.now(CST)
UA = {"User-Agent": "Mozilla/5.0 (compatible; weather-research-scan/1.0)"}

def http_get(url, timeout=40, binary=False):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            status = r.status
            ctype = r.headers.get("Content-Type", "")
    except Exception as ex:
        return {"ok": False, "url": url, "error": str(ex)}
    if binary:
        return {"ok": True, "url": url, "status": status, "bytes": len(raw), "content": raw}
    text = raw.decode("utf-8", errors="replace")
    if "json" in ctype or text[:1] in "{[":
        try:
            data = json.loads(text)
            return {"ok": True, "url": url, "status": status, "bytes": len(raw), "json": data}
        except Exception:
            pass
    return {"ok": True, "url": url, "status": status, "bytes": len(raw), "text": text}

def save_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str))

# ---------------- official pages / APIs ----------------
official_urls = {
    "hko_fnd": "https://data.weather.gov.hk/weatherAPI/opendata/weather.php?dataType=fnd&lang=en",
    "hko_flw": "https://data.weather.gov.hk/weatherAPI/opendata/weather.php?dataType=flw&lang=en",
    "hko_rhrread": "https://data.weather.gov.hk/weatherAPI/opendata/weather.php?dataType=rhrread&lang=en",
    "hko_today": "https://www.hko.gov.hk/en/wxinfo/currwx/current.htm",
    "hko_local": "https://www.hko.gov.hk/en/wxinfo/ts/index.htm",
    "hko_daily_extract": "https://www.weather.gov.hk/wxinfo/pastwx/metob202611.htm",
    "hko_climat": "https://www.weather.gov.hk/en/cis/climat.htm",
    "hko_extract_nov": "https://www.hko.gov.hk/cis/dailyExtract/dailyExtract_202611.xml",
    "hko_extract_dec": "https://www.hko.gov.hk/cis/dailyExtract/dailyExtract_202612.xml",
    "hko_opendata_clmtemp": "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=CLMTEMP&rformat=json&station=HKO&year=2026&month=11",
    "hko_opendata_clmtemp_dec": "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=CLMTEMP&rformat=json&station=HKO&year=2026&month=12",
    "hko_daily_extract_dec": "https://www.weather.gov.hk/wxinfo/pastwx/metob202612.htm",
    "hko_yesterday": "https://www.hko.gov.hk/en/wxinfo/pastwx/yestwx.htm",
    "jma_tokyo_forecast": "https://www.jma.go.jp/bosai/forecast/data/forecast/130000.json",
    "jma_tokyo_overview": "https://www.jma.go.jp/bosai/forecast/data/overview_forecast/130000.json",
    "jma_amedas_latest_map": "https://www.jma.go.jp/bosai/amedas/data/latest_time.txt",
    "kma_forecast": "https://www.weather.go.kr/w/forecast/digital-forecast.do?stnId=112",  # Incheon
    "kma_rss_en": "https://www.kma.go.kr/eng/rss/forecast.jsp",
}

print("Fetching official sources...", flush=True)
official = {}
for name, url in official_urls.items():
    print(" ", name, url, flush=True)
    official[name] = http_get(url, timeout=30)
    time.sleep(0.15)

# persist raw
raw_dir = WX / "official-raw"
raw_dir.mkdir(exist_ok=True)
official_meta = {}
for name, res in official.items():
    official_meta[name] = {k: res.get(k) for k in ("ok","url","status","bytes","error") if k in res}
    if "json" in res:
        save_json(raw_dir / f"{name}.json", res["json"])
        official_meta[name]["kind"] = "json"
    elif "text" in res:
        (raw_dir / f"{name}.html").write_text(res["text"])
        official_meta[name]["kind"] = "text"
        official_meta[name]["preview"] = res["text"][:500]
save_json(WX / "official-meta.json", {"fetched_at": NOW.isoformat(timespec="seconds"), "items": official_meta})

# ---------------- METAR / TAF ----------------
# Focus + other high-volume Nov 16-18 highest-temp stations
ICAOS = [
    "RKSI","RJTT","VHHH","RKPK",
    "ZHHH","ZSPD","ZSSS","ZUCK","ZBAA","ZGGG","ZGSZ","ZSQD",
    "WSSS","RCSS","RPLL","WMKK",
    "NZWN","LFPB","EDDM","EGLC","EGLL","EHAM","EFHK","UUEE","LIMC",
    "FACT","SAEZ","SBGR","MMMX",
    "KDAL","KATL","KHOU","KAUS","KDEN","KLGA","KMIA","KLAX","KSFO","KSEA","KORD","KMDW","CYYZ",
    "LTAC","LTFM","OEJN","OPKC","MPMG",
    "ZUUU","UUWW","LEMD","VILK","EPWA","KORD",
]
# unique preserve order
seen=set(); ICAOS=[x for x in ICAOS if not (x in seen or seen.add(x))]

def awc_metar(ids, hours=36, end=None, fmt="raw"):
    q = {"ids": ids, "format": fmt, "hours": str(hours)}
    if end:
        q["date"] = end
    url = "https://aviationweather.gov/api/data/metar?" + urllib.parse.urlencode(q)
    return url, http_get(url, timeout=45)

def awc_taf(ids):
    url = "https://aviationweather.gov/api/data/taf?" + urllib.parse.urlencode({"ids": ids, "format": "raw"})
    return url, http_get(url, timeout=45)

print("Fetching METARs/TAFs...", flush=True)
# batch in groups of 15
metar_raw_parts = []
metar_json_parts = []
for i in range(0, len(ICAOS), 15):
    chunk = ",".join(ICAOS[i:i+15])
    url, res = awc_metar(chunk, hours=60, fmt="raw")
    print(" METAR", chunk, res.get("ok"), res.get("bytes") or res.get("error"), flush=True)
    if res.get("ok"):
        metar_raw_parts.append(res.get("text") or "")
    time.sleep(0.2)
    urlj, resj = awc_metar(chunk, hours=60, fmt="json")
    if resj.get("ok") and "json" in resj:
        metar_json_parts.extend(resj["json"] if isinstance(resj["json"], list) else [resj["json"]])
    time.sleep(0.2)

(WX / "metar-key.txt").write_text("\n".join(metar_raw_parts))
save_json(WX / "metar-json.json", metar_json_parts)

taf_parts = []
for i in range(0, len(ICAOS), 15):
    chunk = ",".join(ICAOS[i:i+15])
    url, res = awc_taf(chunk)
    print(" TAF", chunk, res.get("ok"), res.get("bytes") or res.get("error"), flush=True)
    if res.get("ok"):
        taf_parts.append(res.get("text") or "")
    time.sleep(0.2)
(WX / "taf-key.txt").write_text("\n".join(taf_parts))

# also station info
print("Fetching station info...", flush=True)
stinfo = []
for i in range(0, len(ICAOS), 20):
    chunk = ",".join(ICAOS[i:i+20])
    url = "https://aviationweather.gov/api/data/stationinfo?" + urllib.parse.urlencode({"ids": chunk, "format": "json"})
    res = http_get(url, timeout=30)
    if res.get("ok") and "json" in res:
        data = res["json"]
        if isinstance(data, list):
            stinfo.extend(data)
        else:
            stinfo.append(data)
    elif res.get("ok") and "text" in res:
        (WX / f"stationinfo-{i}.txt").write_text(res["text"])
    time.sleep(0.15)
save_json(WX / "stationinfo.json", stinfo)

# ---------------- Open-Meteo ----------------
# coords: previous scan + extras
STATIONS = {
    "RKSI": {"lat": 37.469167, "lon": 126.450556, "tz": "Asia/Seoul", "name": "Incheon Intl Airport"},
    "RJTT": {"lat": 35.553333, "lon": 139.781111, "tz": "Asia/Tokyo", "name": "Tokyo Haneda Airport"},
    "HKO":  {"lat": 22.301944, "lon": 114.174167, "tz": "Asia/Hong_Kong", "name": "Hong Kong Observatory HQ"},
    "VHHH": {"lat": 22.308889, "lon": 114.194167, "tz": "Asia/Hong_Kong", "name": "Hong Kong Intl Airport"},
    # city grids for comparison only
    "SEOUL_CITY": {"lat": 37.5665, "lon": 126.978, "tz": "Asia/Seoul", "name": "Seoul city center (NOT settlement)"},
    "TOKYO_CITY": {"lat": 35.6812, "lon": 139.7671, "tz": "Asia/Tokyo", "name": "Tokyo city center (NOT settlement)"},
    "RKPK": {"lat": 35.179444, "lon": 128.938333, "tz": "Asia/Seoul", "name": "Gimhae / Busan"},
    "ZHHH": {"lat": 30.7838, "lon": 114.2081, "tz": "Asia/Shanghai", "name": "Wuhan Tianhe"},
    "ZSPD": {"lat": 31.1434, "lon": 121.8052, "tz": "Asia/Shanghai", "name": "Shanghai Pudong"},
    "ZSSS": {"lat": 31.1981, "lon": 121.3363, "tz": "Asia/Shanghai", "name": "Shanghai Hongqiao"},
    "ZUCK": {"lat": 29.7192, "lon": 106.6417, "tz": "Asia/Shanghai", "name": "Chongqing Jiangbei"},
    "ZBAA": {"lat": 40.080111, "lon": 116.584556, "tz": "Asia/Shanghai", "name": "Beijing Capital"},
    "ZGGG": {"lat": 23.3924, "lon": 113.2988, "tz": "Asia/Shanghai", "name": "Guangzhou Baiyun"},
    "ZGSZ": {"lat": 22.6393, "lon": 113.8107, "tz": "Asia/Shanghai", "name": "Shenzhen Baoan"},
    "WSSS": {"lat": 1.3502, "lon": 103.9944, "tz": "Asia/Singapore", "name": "Singapore Changi"},
    "RCSS": {"lat": 25.0694, "lon": 121.5522, "tz": "Asia/Taipei", "name": "Taipei Songshan"},
    "RPLL": {"lat": 14.5086, "lon": 121.0196, "tz": "Asia/Manila", "name": "Manila NAIA"},
    "WMKK": {"lat": 2.7456, "lon": 101.7099, "tz": "Asia/Kuala_Lumpur", "name": "KLIA"},
    "NZWN": {"lat": -41.3272, "lon": 174.8053, "tz": "Pacific/Auckland", "name": "Wellington Intl"},
    "LFPB": {"lat": 48.969444, "lon": 2.441389, "tz": "Europe/Paris", "name": "Paris-Le Bourget"},
    "EDDM": {"lat": 48.353783, "lon": 11.786086, "tz": "Europe/Berlin", "name": "Munich Airport"},
    "EGLC": {"lat": 51.505278, "lon": 0.055278, "tz": "Europe/London", "name": "London City"},
    "EHAM": {"lat": 52.3081, "lon": 4.7642, "tz": "Europe/Amsterdam", "name": "Amsterdam Schiphol"},
    "EFHK": {"lat": 60.317222, "lon": 24.963333, "tz": "Europe/Helsinki", "name": "Helsinki Vantaa"},
    "FACT": {"lat": -33.9648, "lon": 18.6017, "tz": "Africa/Johannesburg", "name": "Cape Town Intl"},
    "SAEZ": {"lat": -34.8222, "lon": -58.5358, "tz": "America/Argentina/Buenos_Aires", "name": "Ezeiza"},
    "KDAL": {"lat": 32.8470, "lon": -96.8518, "tz": "America/Chicago", "name": "Dallas Love Field"},
    "KATL": {"lat": 33.6367, "lon": -84.4281, "tz": "America/New_York", "name": "Atlanta Hartsfield"},
    "KHOU": {"lat": 29.6454, "lon": -95.2789, "tz": "America/Chicago", "name": "Houston Hobby"},
    "KAUS": {"lat": 30.1945, "lon": -97.6699, "tz": "America/Chicago", "name": "Austin Bergstrom"},
    "KDEN": {"lat": 39.8561, "lon": -104.6737, "tz": "America/Denver", "name": "Denver Intl"},
    "KLGA": {"lat": 40.7769, "lon": -73.8740, "tz": "America/New_York", "name": "NYC LaGuardia"},
    "KMIA": {"lat": 25.7959, "lon": -80.2870, "tz": "America/New_York", "name": "Miami Intl"},
    "KLAX": {"lat": 33.9425, "lon": -118.4081, "tz": "America/Los_Angeles", "name": "Los Angeles Intl"},
    "KSFO": {"lat": 37.6213, "lon": -122.3790, "tz": "America/Los_Angeles", "name": "San Francisco Intl"},
    "KSEA": {"lat": 47.4502, "lon": -122.3088, "tz": "America/Los_Angeles", "name": "Seattle-Tacoma"},
    "CYYZ": {"lat": 43.6772, "lon": -79.6306, "tz": "America/Toronto", "name": "Toronto Pearson"},
    "ZSQD": {"lat": 36.361944, "lon": 120.088333, "tz": "Asia/Shanghai", "name": "Qingdao Jiaodong"},
    "KMDW": {"lat": 41.7868, "lon": -87.7522, "tz": "America/Chicago", "name": "Chicago Midway"},
    "LIMC": {"lat": 45.6306, "lon": 8.7281, "tz": "Europe/Rome", "name": "Milan Malpensa"},
    "EGLL": {"lat": 51.4700, "lon": -0.4543, "tz": "Europe/London", "name": "London Heathrow"},
    "LTAC": {"lat": 40.1281, "lon": 32.9951, "tz": "Europe/Istanbul", "name": "Ankara Esenboga"},
    "LTFM": {"lat": 41.2753, "lon": 28.7519, "tz": "Europe/Istanbul", "name": "Istanbul Airport"},
    "UUWW": {"lat": 55.5996, "lon": 37.2731, "tz": "Europe/Moscow", "name": "Moscow Vnukovo"},
    "ZUUU": {"lat": 30.5785, "lon": 103.9471, "tz": "Asia/Shanghai", "name": "Chengdu Shuangliu"},
    "LEMD": {"lat": 40.4983, "lon": -3.5676, "tz": "Europe/Madrid", "name": "Madrid Barajas"},
    "VILK": {"lat": 26.7606, "lon": 80.8893, "tz": "Asia/Kolkata", "name": "Lucknow CCS"},
    "EPWA": {"lat": 52.1657, "lon": 21.0006, "tz": "Europe/Warsaw", "name": "Warsaw Chopin"},
    "KORD": {"lat": 41.9742, "lon": -87.9073, "tz": "America/Chicago", "name": "Chicago O'Hare"},
}

# if stationinfo has coords, prefer them
def _num(x):
    try:
        return float(x)
    except Exception:
        return None

for s in stinfo:
    icao = (s.get("icaoId") or s.get("icao") or s.get("id") or "").upper()
    lat = _num(s.get("lat") or s.get("latitude"))
    lon = _num(s.get("lon") or s.get("longitude"))
    if icao and lat is not None and lon is not None and icao in STATIONS:
        STATIONS[icao]["lat"] = lat
        STATIONS[icao]["lon"] = lon
        if s.get("siteType") or s.get("name"):
            STATIONS[icao]["awc_name"] = s.get("name") or s.get("site")

MODELS = [
    "best_match",
    "gfs_global",
    "ecmwf_ifs025",
    "icon_global",
    "jma_seamless",
    "ukmo_seamless_global",
    "gem_global",
]

# Open-Meteo can take one model per request more reliably for multi-model
# Use forecast API with hourly temperature_2m, past_days=1, forecast_days=4

def open_meteo(station_id, meta, model):
    q = {
        "latitude": meta["lat"],
        "longitude": meta["lon"],
        "hourly": "temperature_2m",
        "daily": "temperature_2m_max,temperature_2m_min",
        "timezone": meta["tz"],
        "past_days": 1,
        "forecast_days": 4,
        "models": model,
    }
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q)
    res = http_get(url, timeout=40)
    res["_station"] = station_id
    res["_model"] = model
    return res

print("Fetching Open-Meteo models...", flush=True)
om = {"fetched_at": NOW.isoformat(timespec="seconds"), "stations": {}, "errors": []}
# prioritize focus stations first
focus_ids = ["RKSI","RJTT","HKO","VHHH","SEOUL_CITY","TOKYO_CITY","RKPK","ZHHH","EDDM","LFPB","EGLC","NZWN","WSSS","RCSS","ZUCK","ZSQD"]
rest_ids = [k for k in STATIONS if k not in focus_ids]
order = focus_ids + rest_ids

# sequential with small parallelism to avoid rate limits
def fetch_one(args):
    sid, model = args
    return sid, model, open_meteo(sid, STATIONS[sid], model)

jobs = [(sid, model) for sid in order for model in MODELS]
print(f"  {len(jobs)} Open-Meteo requests", flush=True)

with ThreadPoolExecutor(max_workers=4) as ex:
    futs = [ex.submit(fetch_one, job) for job in jobs]
    done = 0
    for fut in as_completed(futs):
        sid, model, res = fut.result()
        done += 1
        if done % 20 == 0:
            print(f"  om {done}/{len(jobs)}", flush=True)
        om["stations"].setdefault(sid, {"meta": STATIONS[sid], "models": {}})
        if not res.get("ok") or "json" not in res:
            om["errors"].append({"station": sid, "model": model, "error": res.get("error") or res.get("text","")[:200]})
            continue
        data = res["json"]
        # slim: keep daily + hourly times/temps + metadata
        hourly = data.get("hourly") or {}
        daily = data.get("daily") or {}
        om["stations"][sid]["models"][model] = {
            "latitude_used": data.get("latitude"),
            "longitude_used": data.get("longitude"),
            "elevation": data.get("elevation"),
            "generationtime_ms": data.get("generationtime_ms"),
            "utc_offset_seconds": data.get("utc_offset_seconds"),
            "daily": daily,
            "hourly": {"time": hourly.get("time"), "temperature_2m": hourly.get("temperature_2m")},
        }

save_json(WX / "open-meteo-stations.json", om)
print("Open-Meteo done, errors", len(om["errors"]), flush=True)

# ---------------- CLOB books for focus + cheap candidates ----------------
events = json.loads((OUT / "events-slim.json").read_text())

def parse_token_ids(m):
    raw = m.get("clobTokenIds")
    if raw is None:
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return []
    return raw if isinstance(raw, list) else []

focus_slugs = set()
for e in events:
    t = (e.get("title") or "").lower()
    if e.get("closed"):
        continue
    ed = e.get("eventDate")
    if any(c in t for c in ["seoul","tokyo","hong kong"]) and "temperature" in t and ed in ("2026-12-03","2026-12-04","2026-12-05","2026-12-06","2026-12-07"):
        focus_slugs.add(e["slug"])
    elif "highest temperature" in t and ed in ("2026-12-04","2026-12-05","2026-12-06","2026-12-07"):
        # include if has a 1-12c bucket with a bid or last, or high volume
        try:
            v24 = float(e.get("volume24hr") or 0)
        except Exception:
            v24 = 0
        if v24 >= 1500:
            focus_slugs.add(e["slug"])

print("CLOB events", len(focus_slugs), flush=True)

def clob_book(token_id):
    url = "https://clob.polymarket.com/book?" + urllib.parse.urlencode({"token_id": token_id})
    res = http_get(url, timeout=25)
    return token_id, res

token_jobs = []
token_meta = {}
for e in events:
    if e.get("slug") not in focus_slugs:
        continue
    for m in e.get("markets") or []:
        toks = parse_token_ids(m)
        yes = toks[0] if toks else None
        if not yes:
            continue
        # skip obviously dead 0.001 no-bid no-last buckets? still fetch favorites and 1-20c
        try:
            ask = float(m["bestAsk"]) if m.get("bestAsk") is not None else None
        except Exception:
            ask = None
        try:
            bid = float(m["bestBid"]) if m.get("bestBid") is not None else None
        except Exception:
            bid = None
        interesting = False
        if ask is not None and 0.008 <= ask <= 0.20:
            interesting = True
        if ask is not None and ask >= 0.20:
            interesting = True  # favorites too, for context
        if bid is not None:
            interesting = True
        if interesting:
            token_jobs.append(yes)
            token_meta[yes] = {
                "event": e.get("title"),
                "slug": e.get("slug"),
                "bucket": m.get("groupItemTitle"),
                "question": m.get("question"),
                "gamma_bid": m.get("bestBid"),
                "gamma_ask": m.get("bestAsk"),
                "gamma_last": m.get("lastTradePrice"),
                "gamma_liq": m.get("liquidityNum") or m.get("liquidity"),
                "accepting": m.get("acceptingOrders"),
                "outcomes": m.get("outcomes"),
            }

print(f"  fetching {len(token_jobs)} CLOB books", flush=True)
books = {"fetched_at": NOW.isoformat(timespec="seconds"), "books": {}, "errors": []}
with ThreadPoolExecutor(max_workers=6) as ex:
    futs = [ex.submit(clob_book, tid) for tid in token_jobs]
    done = 0
    for fut in as_completed(futs):
        tid, res = fut.result()
        done += 1
        if done % 25 == 0:
            print(f"  clob {done}/{len(token_jobs)}", flush=True)
        if not res.get("ok") or "json" not in res:
            books["errors"].append({"token": tid, "error": res.get("error") or "no json", "meta": token_meta.get(tid)})
            continue
        data = res["json"]
        # slim depth: top 8 levels each side
        # CLOB returns bids ascending / asks descending; sort so best levels come first
        def _p(x):
            try: return float(x.get("price") if isinstance(x, dict) else x[0])
            except Exception: return 0.0
        bids = sorted(data.get("bids") or [], key=_p, reverse=True)[:10]
        asks = sorted(data.get("asks") or [], key=_p)[:10]
        def lvl(xs):
            out=[]
            for x in xs:
                if isinstance(x, dict):
                    out.append({"price": x.get("price"), "size": x.get("size")})
                else:
                    out.append(x)
            return out
        books["books"][tid] = {
            "meta": token_meta.get(tid),
            "market": data.get("market"),
            "asset_id": data.get("asset_id") or data.get("assetId"),
            "timestamp": data.get("timestamp"),
            "bids": lvl(bids),
            "asks": lvl(asks),
            "tick_size": data.get("tick_size") or data.get("tickSize"),
            "min_order_size": data.get("min_order_size") or data.get("minOrderSize"),
            "hash": data.get("hash"),
        }
        time.sleep(0.02)

save_json(WX / "clob-books.json", books)
print("CLOB done", len(books["books"]), "errors", len(books["errors"]), flush=True)

# ---------------- also try HKO daily extract alternative URLs if first failed ----
# already saved official raw
print("ALL FETCH COMPLETE", NOW.isoformat(), "now", datetime.now(CST).isoformat(timespec="seconds"))
