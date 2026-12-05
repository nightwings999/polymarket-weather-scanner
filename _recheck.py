#!/usr/bin/env python3
"""Final fresh re-check (Gamma event + CLOB book) for candidate/flagged markets, plus latest LTAC/LFPB METAR."""
import json, urllib.request, urllib.parse
from datetime import datetime, timezone, timedelta
from pathlib import Path
CST=timezone(timedelta(hours=8)); OUT=Path("/workspace/polymarket-weather/scans/2026-12-05-am")
def g(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=30) as r: return r.read().decode()
slugs={"highest-temperature-in-manila-on-december-2-2026":["29°C","30°C","31°C","32°C","33°C"],
       "highest-temperature-in-seoul-on-december-2-2026":["12°C","13°C","14°C","15°C"],
       "highest-temperature-in-tokyo-on-december-2-2026":["16°C","17°C","18°C","19°C"],
       "highest-temperature-in-hong-kong-on-december-2-2026":["24°C","25°C","26°C","27°C"]}
res={"rechecked_at":datetime.now(CST).isoformat(timespec="seconds"),"events":{}}
for s,want in slugs.items():
    e=json.loads(g("https://gamma-api.polymarket.com/events?slug="+s))[0]
    rows=[]
    for m in e["markets"]:
        b=m.get("groupItemTitle")
        if want and b not in want: continue
        tok=json.loads(m["clobTokenIds"])[0]
        bk=json.loads(g("https://clob.polymarket.com/book?token_id="+tok))
        asks=sorted(bk.get("asks") or [],key=lambda x:float(x["price"]))[:6]; bids=sorted(bk.get("bids") or [],key=lambda x:-float(x["price"]))[:6]
        ts=datetime.fromtimestamp(int(bk["timestamp"])/1000,CST).isoformat(timespec="seconds")
        r=dict(bucket=b,acc=m.get("acceptingOrders"),closed=m.get("closed"),gamma_bid=m.get("bestBid"),gamma_ask=m.get("bestAsk"),last=m.get("lastTradePrice"),
               book_ts_cst=ts,asks=asks,bids=bids,ask_depth_le_best_plus_0p005=sum(float(a["size"]) for a in asks if float(a["price"])<=float(asks[0]["price"])+0.005) if asks else 0)
        rows.append(r); print(s,b,r["gamma_bid"],r["gamma_ask"],r["last"],"| book",ts,"ask",asks[:3],"bid",bids[:2])
    res["events"][s]=rows
for icao in ["RPLL","RKSI","RJTT"]:
    res["metar_"+icao]=g(f"https://aviationweather.gov/api/data/metar?ids={icao}&format=raw&hours=4"); print(res["metar_"+icao])
(OUT/"recheck.json").write_text(json.dumps(res,indent=1,ensure_ascii=False)); print("at",res["rechecked_at"])
