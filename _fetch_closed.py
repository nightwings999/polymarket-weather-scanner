#!/usr/bin/env python3
"""Fetch closed / missing settlement events by slug from Gamma."""
import json, time, urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

OUT = Path("/workspace/polymarket-weather/scans/2026-12-05-am/wx/extra")
OUT.mkdir(parents=True, exist_ok=True)
CST = timezone(timedelta(hours=8))
UA = {"User-Agent": "Mozilla/5.0 (research-scan; weather-market-monitor)"}

cities = [
    "seoul", "tokyo", "hong-kong", "manila", "guangzhou", "beijing",
    "shanghai", "taipei", "singapore", "shenzhen", "busan", "qingdao",
    "paris", "wuhan",
]
kinds = ["highest-temperature", "lowest-temperature"]
days = [2, 3, 4]  # Dec 2-4 for settlement review; focus lows only for HK/Seoul/Tokyo if present

slugs = []
for kind in kinds:
    for city in cities:
        # lowest only needed for focus + HK
        if kind.startswith("lowest") and city not in ("hong-kong", "seoul", "tokyo"):
            continue
        for d in days:
            slugs.append(f"{kind}-in-{city}-on-december-{d}-2026")

# unique
slugs = list(dict.fromkeys(slugs))

def get_json(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

meta = {"fetched_at": datetime.now(CST).isoformat(timespec="seconds"), "events": {}, "errors": []}
for slug in slugs:
    url = f"https://gamma-api.polymarket.com/events?slug={slug}"
    print("GET", slug, flush=True)
    try:
        data = get_json(url)
        if isinstance(data, list) and data:
            e = data[0]
        elif isinstance(data, dict) and data.get("slug"):
            e = data
        else:
            print("  empty", flush=True)
            meta["events"][slug] = {"missing": True}
            time.sleep(0.15)
            continue
        winners = []
        slim_mkts = []
        for m in e.get("markets") or []:
            title = m.get("groupItemTitle") or m.get("question")
            closed = m.get("closed")
            prices = m.get("outcomePrices")
            if isinstance(prices, str):
                try:
                    prices = json.loads(prices)
                except Exception:
                    prices = None
            winner = False
            if prices and isinstance(prices, list):
                try:
                    if float(prices[0]) >= 0.99:
                        winner = True
                except Exception:
                    pass
            if winner:
                winners.append(title)
            slim_mkts.append({
                "title": title,
                "closed": closed,
                "outcomePrices": prices,
                "bestBid": m.get("bestBid"),
                "bestAsk": m.get("bestAsk"),
                "lastTradePrice": m.get("lastTradePrice"),
                "volume24hr": m.get("volume24hr"),
            })
        payload = {
            "id": e.get("id"),
            "title": e.get("title"),
            "slug": e.get("slug"),
            "closed": e.get("closed"),
            "eventDate": e.get("eventDate"),
            "volume24hr": e.get("volume24hr"),
            "description": e.get("description"),
            "resolutionSource": e.get("resolutionSource"),
            "markets": slim_mkts,
            "winners": winners,
        }
        (OUT / f"{slug}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False))
        meta["events"][slug] = {
            "title": e.get("title"),
            "closed": e.get("closed"),
            "eventDate": e.get("eventDate"),
            "volume24hr": e.get("volume24hr"),
            "winners": winners,
        }
        print(f"  closed={e.get('closed')} winners={winners} date={e.get('eventDate')}", flush=True)
    except Exception as ex:
        print("  ERR", ex, flush=True)
        meta["errors"].append({"slug": slug, "error": str(ex)})
    time.sleep(0.2)

(OUT / "closed-events-meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
print("DONE", datetime.now(CST).isoformat(timespec="seconds"))
