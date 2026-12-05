#!/usr/bin/env python3
"""Fetch open Polymarket weather events inventory for 2026-12-01 AM scan."""
import json, time, urllib.parse, urllib.request
from pathlib import Path
from datetime import datetime, timezone, timedelta

OUT = Path("/workspace/polymarket-weather/scans/2026-12-05-am")
OUT.mkdir(parents=True, exist_ok=True)

CST = timezone(timedelta(hours=8))
NOW = datetime.now(CST)

UA = {"User-Agent": "Mozilla/5.0 (research-scan; weather-market-monitor)"}

def get_json(url, timeout=40):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        return json.loads(raw), dict(r.headers), r.status, len(raw)

def slim_market(m):
    keep = [
        "id","question","slug","groupItemTitle","description","resolutionSource",
        "outcomes","outcomePrices","clobTokenIds","conditionId",
        "bestBid","bestAsk","lastTradePrice","spread",
        "liquidity","liquidityNum","volume","volumeNum","volume24hr",
        "active","closed","archived","acceptingOrders","enableOrderBook",
        "orderMinSize","orderPriceMinTickSize","endDate","endDateIso",
        "umaResolutionStatuses","feeSchedule","feeType","takerBaseFee",
        "tradingEligible",
    ]
    return {k: m.get(k) for k in keep}

def slim_event(e):
    tags = [{"id": t.get("id"), "label": t.get("label"), "slug": t.get("slug")} for t in (e.get("tags") or [])]
    return {
        "id": e.get("id"),
        "title": e.get("title"),
        "slug": e.get("slug"),
        "description": e.get("description"),
        "resolutionSource": e.get("resolutionSource"),
        "startDate": e.get("startDate"),
        "endDate": e.get("endDate"),
        "eventDate": e.get("eventDate"),
        "active": e.get("active"),
        "closed": e.get("closed"),
        "archived": e.get("archived"),
        "volume": e.get("volume"),
        "volume24hr": e.get("volume24hr"),
        "liquidity": e.get("liquidity") or e.get("liquidityNum"),
        "commentCount": e.get("commentCount"),
        "tags": tags,
        "markets": [slim_market(m) for m in (e.get("markets") or [])],
    }

def fetch_events(params):
    all_e = []
    offset = 0
    limit = 50
    pages = 0
    while True:
        q = dict(params)
        q["limit"] = str(limit)
        q["offset"] = str(offset)
        url = "https://gamma-api.polymarket.com/events?" + urllib.parse.urlencode(q)
        print(f"GET {url}", flush=True)
        try:
            data, headers, status, n = get_json(url)
        except Exception as ex:
            print(f"ERROR {ex}", flush=True)
            time.sleep(2)
            data, headers, status, n = get_json(url)
        if not isinstance(data, list):
            print("unexpected", type(data), str(data)[:300])
            break
        print(f"  got {len(data)} bytes={n} pages={pages}", flush=True)
        if not data:
            break
        all_e.extend(data)
        pages += 1
        if len(data) < limit:
            break
        offset += limit
        if offset >= 2000 or pages >= 40:
            print("stop safety")
            break
        time.sleep(0.25)
    return all_e

raw = []
for params in [
    {"tag_slug": "weather", "closed": "false", "order": "volume24hr", "ascending": "false"},
    {"tag_slug": "highest-temperature", "closed": "false", "order": "volume24hr", "ascending": "false"},
    {"tag_slug": "daily-temperature", "closed": "false", "order": "volume24hr", "ascending": "false"},
]:
    raw.extend(fetch_events(params))

for q in [
    "highest temperature Seoul November",
    "highest temperature Tokyo November",
    "highest temperature Hong Kong November",
    "highest temperature Seoul December",
    "highest temperature Tokyo December",
    "highest temperature Hong Kong December",
    "lowest temperature Seoul November",
    "lowest temperature Tokyo November",
    "lowest temperature Hong Kong November",
    "lowest temperature Seoul December",
    "lowest temperature Tokyo December",
    "lowest temperature Hong Kong December",
]:
    url = "https://gamma-api.polymarket.com/public-search?" + urllib.parse.urlencode({"q": q, "limit": 50})
    print("SEARCH", q, flush=True)
    try:
        data, _, _, _ = get_json(url)
        evs = data.get("events") or []
        print("  events", len(evs), "pag", data.get("pagination"))
        raw.extend(evs)
    except Exception as ex:
        print("search error", ex)

by_id = {}
for e in raw:
    eid = str(e.get("id"))
    if eid not in by_id:
        by_id[eid] = e
    else:
        if len(e.get("markets") or []) > len(by_id[eid].get("markets") or []):
            by_id[eid] = e

events = [slim_event(e) for e in by_id.values()]

def is_weathery(e):
    title = (e.get("title") or "").lower()
    tags = " ".join(t.get("label","") for t in e.get("tags") or []).lower()
    keys = ["temperature", "weather", "rain", "snow", "precip", "hurricane", "typhoon", "storm", "wind"]
    return any(k in title or k in tags for k in keys)

weather = [e for e in events if is_weathery(e)]

inv = []
for e in weather:
    asks = []
    for m in e.get("markets") or []:
        asks.append({
            "title": m.get("groupItemTitle") or m.get("question"),
            "ask": m.get("bestAsk"),
            "bid": m.get("bestBid"),
            "last": m.get("lastTradePrice"),
            "spread": m.get("spread"),
            "liq": m.get("liquidityNum") or m.get("liquidity"),
            "vol": m.get("volumeNum") or m.get("volume"),
            "vol24": m.get("volume24hr"),
            "acc": m.get("acceptingOrders"),
            "closed": m.get("closed"),
        })
    inv.append({
        "id": e["id"],
        "title": e["title"],
        "slug": e["slug"],
        "eventDate": e.get("eventDate"),
        "endDate": e.get("endDate"),
        "closed": e.get("closed"),
        "active": e.get("active"),
        "volume": e.get("volume"),
        "volume24hr": e.get("volume24hr"),
        "liquidity": e.get("liquidity"),
        "n_markets": len(e.get("markets") or []),
        "tags": [t.get("label") for t in e.get("tags") or []],
        "markets": asks,
        "url": f"https://polymarket.com/event/{e['slug']}",
        "res": e.get("resolutionSource"),
    })

inv.sort(key=lambda x: (-(float(x["volume24hr"] or 0)), x["title"] or ""))

payload = {
    "fetched_at_asia_shanghai": NOW.isoformat(timespec="seconds"),
    "n_unique_events_raw": len(by_id),
    "n_weatherish": len(weather),
    "inventory": inv,
}
(OUT / "inventory.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False))
(OUT / "events-slim.json").write_text(json.dumps(weather, indent=2, ensure_ascii=False))

print("\n==== INVENTORY", len(inv), "====")
for e in inv:
    cheap = [m for m in e["markets"] if m["ask"] is not None and 0.01 <= float(m["ask"]) <= 0.12]
    print(f"{e['eventDate']} closed={e['closed']} vol24={e['volume24hr']} liq={e['liquidity']} | {e['title']} | cheap={len(cheap)} | {e['slug']}")

print("saved", OUT / "inventory.json")
