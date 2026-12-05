#!/usr/bin/env python3
"""Extra official obs: HKO 1-min AWS, JMA AMeDAS Haneda 44166, MGM Ankara, per-station 72h METAR."""
from __future__ import annotations
import json, time, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path("/workspace/polymarket-weather/scans/2026-12-05-am")
RAW = OUT / "wx" / "official-raw"
RAW.mkdir(parents=True, exist_ok=True)
CST = timezone(timedelta(hours=8))
NOW = datetime.now(CST)
UA = {
    "User-Agent": "Mozilla/5.0 (compatible; weather-research-scan/1.0)",
    "Accept": "*/*",
}

def get(url, timeout=30, extra_headers=None):
    headers = dict(UA)
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            status = r.status
            ctype = r.headers.get("Content-Type", "")
        text = raw.decode("utf-8", errors="replace")
        js = None
        if "json" in ctype or text[:1] in "{[":
            try:
                js = json.loads(text)
            except Exception:
                js = None
        return {"ok": True, "url": url, "status": status, "bytes": len(raw), "text": text, "json": js}
    except Exception as ex:
        return {"ok": False, "url": url, "error": str(ex)}

meta = {"fetched_at": NOW.isoformat(timespec="seconds"), "items": {}}

# ----- HKO 1-minute AWS temperatures -----
hko_candidates = [
    "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=LTMP&rformat=csv",
    "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=TEMP&rformat=csv",
    "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=AWS&rformat=csv",
    "https://www.hko.gov.hk/wxinfo/ts/text/hko.htm",
    "https://www.hko.gov.hk/cis/aws/hko_1min.csv",
    "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=RHRREAD&rformat=csv",
    "https://www.hko.gov.hk/wxinfo/ts/text/obs1.txt",
    "https://ogciopsp.atosccloud1.intra.gov.hk/",  # junk, skip later
]
# better known open data for latest 10-min / 1-min AWS:
hko_candidates = [
    "https://data.weather.gov.hk/weatherAPI/hko_data/regional-weather/latest_1min_temperature.csv",
    "https://data.weather.gov.hk/weatherAPI/hko_data/regional-weather/latest_10min_temperature.csv",
    "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=LTMP&lang=en&rformat=csv",
    "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=1MINTEMP&rformat=csv",
    "https://data.weather.gov.hk/weatherAPI/opendata/opendata.php?dataType=AWS1MIN&rformat=csv",
    "https://www.hko.gov.hk/wxinfo/ts/text/hkoregion.htm",
    "https://www.hko.gov.hk/cis/aws/hkoaws.htm",
    "https://www.hko.gov.hk/wxinfo/ts/index.htm",
]
print("HKO AWS candidates...", flush=True)
hko_ok = None
for url in hko_candidates:
    res = get(url, timeout=20)
    preview = (res.get("text") or res.get("error") or "")[:180].replace("\n", " | ")
    print(f"  {res.get('ok')} {res.get('status')} {res.get('bytes')} {url} :: {preview}", flush=True)
    text = res.get("text") or ""
    if res.get("ok") and ("Automatic Weather Station" in text or "HK Observatory" in text or "Air Temperature" in text) and "," in text[:400]:
        hko_ok = res
        break
    time.sleep(0.2)
if hko_ok:
    (RAW / "hko_aws_1min.txt").write_text(hko_ok["text"])
    meta["items"]["hko_aws_1min"] = {"ok": True, "url": hko_ok["url"], "bytes": hko_ok["bytes"]}
    print("saved hko_aws_1min from", hko_ok["url"], flush=True)
else:
    meta["items"]["hko_aws_1min"] = {"ok": False, "tried": hko_candidates}

# ----- JMA AMeDAS Haneda 44166, today's 3-hour blocks in JST -----
jst = datetime.now(ZoneInfo("Asia/Tokyo"))
# also yesterday overnight blocks in case of completeness
days = [jst.date(), (jst - timedelta(days=1)).date()]
hours = [0, 3, 6, 9, 12, 15, 18, 21]
print("AMeDAS 44166...", flush=True)
for d in days:
    for hh in hours:
        # skip future blocks
        block = datetime(d.year, d.month, d.day, hh, tzinfo=ZoneInfo("Asia/Tokyo"))
        if block > jst + timedelta(minutes=10):
            continue
        stamp = f"{d.strftime('%Y%m%d')}_{hh:02d}"
        url = f"https://www.jma.go.jp/bosai/amedas/data/point/44166/{stamp}.json"
        res = get(url, timeout=20)
        name = f"amedas_44166_{stamp}"
        print(f"  {res.get('ok')} {res.get('status')} {res.get('bytes') or res.get('error')} {stamp}", flush=True)
        if res.get("ok") and res.get("json") is not None:
            (RAW / f"{name}.json").write_text(json.dumps(res["json"], ensure_ascii=False, indent=2))
            meta["items"][name] = {"ok": True, "url": url, "bytes": res["bytes"], "n_keys": len(res["json"]) if isinstance(res["json"], dict) else None}
        else:
            meta["items"][name] = {"ok": False, "url": url, "error": res.get("error") or f"status={res.get('status')}"}
        time.sleep(0.15)

# ----- MGM Ankara district forecasts -----
mgm_h = {
    "Origin": "https://www.mgm.gov.tr",
    "Referer": "https://www.mgm.gov.tr/",
    "Accept": "application/json, text/plain, */*",
}
mgm_urls = {
    "mgm_merkez_ankara_il": "https://servis.mgm.gov.tr/web/merkezler?il=Ankara",
    "mgm_merkez_ankara": "https://servis.mgm.gov.tr/web/merkezler?il=Ankara&ilce=Ke%C3%A7i%C3%B6ren",
    "mgm_merkez_Pursaklar": "https://servis.mgm.gov.tr/web/merkezler?il=Ankara&ilce=Pursaklar",
    "mgm_merkez_Cubuk": "https://servis.mgm.gov.tr/web/merkezler?il=Ankara&ilce=%C3%87ubuk",
    "mgm_gunluk_17128": "https://servis.mgm.gov.tr/web/tahminler/gunluk?istno=17128",
    "mgm_gunluk_90601": "https://servis.mgm.gov.tr/web/tahminler/gunluk?istno=90601",
    "mgm_gunluk_90608": "https://servis.mgm.gov.tr/web/tahminler/gunluk?istno=90608",
    "mgm_gunluk_90615": "https://servis.mgm.gov.tr/web/tahminler/gunluk?istno=90615",
    "mgm_saatlik_17128": "https://servis.mgm.gov.tr/web/tahminler/saatlik?istno=17128",
    "mgm_saatlik_17130": "https://servis.mgm.gov.tr/web/tahminler/saatlik?istno=17130",
    "mgm_sondurum_17128": "https://servis.mgm.gov.tr/web/sondurumlar?istno=17128",
    "mgm_sondurum_17130": "https://servis.mgm.gov.tr/web/sondurumlar?istno=17130",
}
print("MGM...", flush=True)
for name, url in mgm_urls.items():
    res = get(url, timeout=25, extra_headers=mgm_h)
    print(f"  {name} ok={res.get('ok')} status={res.get('status')} bytes={res.get('bytes')} err={res.get('error')}", flush=True)
    if res.get("ok") and res.get("json") is not None:
        (RAW / f"{name}.json").write_text(json.dumps(res["json"], ensure_ascii=False, indent=2))
        n = len(res["json"]) if isinstance(res["json"], list) else "obj"
        meta["items"][name] = {"ok": True, "url": url, "bytes": res["bytes"], "n": n}
    elif res.get("ok"):
        (RAW / f"{name}.txt").write_text(res.get("text") or "")
        meta["items"][name] = {"ok": True, "url": url, "bytes": res["bytes"], "kind": "text"}
    else:
        meta["items"][name] = {"ok": False, "url": url, "error": res.get("error")}
    time.sleep(0.2)

# ----- per-station 72h METAR (batch API often truncates older hours) -----
single = OUT / "wx" / "metar-single"
single.mkdir(parents=True, exist_ok=True)
icaos = ["ZBAA","LFPB","SAEZ","LTAC","RJTT","RKSI","VHHH","ZSPD","ZGGG","RKPK","ZSQD","ZGSZ","RCSS","WSSS","RPLL"]
icaos = list(dict.fromkeys(icaos))
print("METAR 72h singles...", flush=True)
for icao in icaos:
    url = f"https://aviationweather.gov/api/data/metar?ids={icao}&format=raw&hours=72"
    res = get(url, timeout=45)
    print(f"  {icao} ok={res.get('ok')} bytes={res.get('bytes') or res.get('error')}", flush=True)
    if res.get("ok") and res.get("text"):
        (single / f"{icao}.txt").write_text(res["text"])
        nlines = len([ln for ln in res["text"].splitlines() if ln.strip()])
        meta["items"][f"metar72_{icao}"] = {"ok": True, "url": url, "bytes": res["bytes"], "nlines": nlines}
    else:
        meta["items"][f"metar72_{icao}"] = {"ok": False, "url": url, "error": res.get("error")}
    time.sleep(0.25)

(OUT / "wx" / "official-extra-meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
print("EXTRA FETCH COMPLETE", datetime.now(CST).isoformat(timespec="seconds"), flush=True)
