#!/usr/bin/env python3
"""Print CLOB book top/depth for focus events and screen-flagged events (2026-12-03 AM)."""
import json, re
from pathlib import Path
from datetime import datetime, timezone, timedelta
OUT=Path("/workspace/polymarket-weather/scans/2026-12-05-am")
CST=timezone(timedelta(hours=8))
b=json.loads((OUT/"wx/clob-books.json").read_text())["books"]
scr=json.loads((OUT/"screen.json").read_text())
flag_slugs={r["slug"] for r in scr if r["flags"]}
focus=[s for s in {v["meta"]["slug"] for v in b.values()} if re.search(r"(seoul|tokyo|hong-kong)",s)]
by=dict()
for tid,v in b.items(): by.setdefault(v["meta"]["slug"],[]).append(v)
def num(s):
    m=re.findall(r"-?\d+",s or ""); return int(m[0]) if m else 0
lines=[]
for slug in sorted(set(focus)|flag_slugs):
    rows=sorted(by.get(slug,[]),key=lambda v:(("below" in v["meta"]["bucket"])*-1000+num(v["meta"]["bucket"])+("higher" in v["meta"]["bucket"])*1000))
    if not rows: continue
    lines.append(f"\n## {rows[0]['meta']['event']}  https://polymarket.com/event/{slug}")
    for v in rows:
        bids=[(float(x["price"]),float(x["size"])) for x in v["bids"]]; asks=[(float(x["price"]),float(x["size"])) for x in v["asks"]]
        ts=datetime.fromtimestamp(int(v["timestamp"])/1000,CST).strftime("%H:%M:%S") if v.get("timestamp") else "?"
        bb=bids[0] if bids else None; ba=asks[0] if asks else None
        d05=sum(s for p,s in asks if ba and p<=ba[0]+0.005+1e-9); d2=sum(s for p,s in asks if ba and p<=ba[0]+0.02+1e-9)
        m=v["meta"]
        lines.append(f"  {m['bucket']:>14}: bid={bb} ask={ba} ask_depth0.5c={d05:.0f} 2c={d2:.0f} | gamma {m['gamma_bid']}/{m['gamma_ask']} last={m['gamma_last']} ts={ts}")
(OUT/"books-print.txt").write_text("\n".join(lines)); print("\n".join(lines))
