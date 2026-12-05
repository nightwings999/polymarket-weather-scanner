#!/usr/bin/env python3
import json
from pathlib import Path

inv = json.loads(Path("/workspace/polymarket-weather/scans/2026-12-05-am/inventory.json").read_text())
print("fetched_at", inv["fetched_at_asia_shanghai"], "n", inv["n_weatherish"], "unique_raw", inv["n_unique_events_raw"])

keys = ["seoul", "tokyo", "hong kong"]
print("\n======= FOCUS INVENTORY =======")
for e in inv["inventory"]:
    t = (e.get("title") or "").lower()
    ed = e.get("eventDate") or ""
    if not any(k in t for k in keys):
        continue
    if "temperature" not in t:
        continue
    if e.get("closed") and ed < "2026-11-28":
        continue
    print(f"\n{e['title']} closed={e['closed']} date={ed} vol24={e['volume24hr']} liq={e['liquidity']}")
    print(" ", e["url"])
    print("  res:", (e.get("res") or "")[:180])
    for m in e["markets"]:
        try:
            ask = float(m["ask"]) if m["ask"] is not None else None
        except Exception:
            ask = None
        try:
            bid = float(m["bid"]) if m["bid"] is not None else None
        except Exception:
            bid = None
        last = m.get("last")
        if (ask is not None and ask >= 0.008) or (bid is not None and bid >= 0.005) or (last not in (None, "0", 0, "0.001")):
            flag = " <<" if ask is not None and 0.01 <= ask <= 0.12 else ""
            print(f"  {m['title']}: bid={m['bid']} ask={m['ask']} last={m['last']} spr={m['spread']} liq={m['liq']} acc={m['acc']}{flag}")

print("\n======= OPEN HIGHEST TEMP NOV 25-26 (vol24>=3000 or cheap) =======")
for e in inv["inventory"]:
    t = (e.get("title") or "").lower()
    ed = e.get("eventDate") or ""
    if e.get("closed") or "highest temperature" not in t:
        continue
    if ed not in ("2026-12-04", "2026-12-05", "2026-12-06", "2026-12-07"):
        continue
    if any(k in t for k in keys):
        continue
    v24 = float(e["volume24hr"] or 0)
    cheap = [m for m in e["markets"] if m["ask"] is not None and 0.01 <= float(m["ask"]) <= 0.12 and m.get("acc")]
    if v24 < 3000 and not cheap:
        continue
    print(f"{ed} vol24={v24:.0f} liq={e['liquidity']} cheap={len(cheap)} | {e['title']}")

events = json.loads(Path("/workspace/polymarket-weather/scans/2026-12-05-am/events-slim.json").read_text())
by_slug = {e["slug"]: e for e in events}
need = [
    "highest-temperature-in-shenzhen-on-november-25-2026",
    "highest-temperature-in-busan-on-november-25-2026",
    "highest-temperature-in-shanghai-on-november-25-2026",
    "highest-temperature-in-taipei-on-november-25-2026",
    "highest-temperature-in-ankara-on-november-25-2026",
    "highest-temperature-in-wellington-on-november-25-2026",
    "highest-temperature-in-istanbul-on-november-25-2026",
    "highest-temperature-in-paris-on-november-25-2026",
    "highest-temperature-in-chengdu-on-november-25-2026",
    "highest-temperature-in-moscow-on-november-25-2026",
    "highest-temperature-in-helsinki-on-november-25-2026",
    "highest-temperature-in-london-on-november-25-2026",
    "highest-temperature-in-seoul-on-november-25-2026",
    "highest-temperature-in-tokyo-on-november-25-2026",
    "highest-temperature-in-hong-kong-on-november-25-2026",
    "highest-temperature-in-hong-kong-on-november-24-2026",
]
print("\n======= SETTLEMENT SNIPPETS =======")
for slug in need:
    e = by_slug.get(slug)
    if not e:
        print(f"MISSING {slug}")
        continue
    desc = e.get("description") or ""
    res = e.get("resolutionSource") or ""
    print(f"\n--- {e['title']} ---")
    print("res:", res)
    print(desc[:1000])
    print("-----")
