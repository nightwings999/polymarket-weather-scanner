#!/usr/bin/env python3
import json, re
from pathlib import Path

events = json.loads(Path("/workspace/polymarket-weather/scans/2026-12-05-am/events-slim.json").read_text())
want = [
    "shenzhen", "busan", "shanghai", "taipei", "ankara", "wellington",
    "istanbul", "paris", "chengdu", "moscow", "helsinki", "london",
    "qingdao", "beijing", "amsterdam", "munich",
]
print("======= ICAO FROM OPEN NOV25/26 HIGHEST =======")
for e in events:
    t = (e.get("title") or "").lower()
    ed = e.get("eventDate") or ""
    if e.get("closed") or "highest temperature" not in t:
        continue
    if ed not in ("2026-12-04", "2026-12-05", "2026-12-06", "2026-12-07"):
        continue
    desc = e.get("description") or ""
    res = e.get("resolutionSource") or ""
    icaos = set(re.findall(r"\bids=([A-Z]{4})\b", res))
    icaos |= set(re.findall(r"\(([A-Z]{4})\)", desc))
    names = re.findall(r"reported at ([^\n]+?) on ", desc)
    airport = re.findall(r"Airport \(([A-Z]{4})\)|Observatory|Intl Airport \(([A-Z]{4})\)", desc)
    # station sentence
    m = re.search(r"highest temperature (?:recorded by|reported at) ([^.\n]+)", desc, re.I)
    print(f"{ed} | {e['title']}")
    print("  icao:", sorted(icaos), "src:", res[:120])
    if m:
        print("  station phrase:", m.group(1)[:160])
    # rounding unit
    if "Hong Kong Observatory" in desc:
        print("  HKO daily extract / 0.1C, no half-up sentence")
    elif "tenths of a degree" in desc.lower():
        print("  METAR T-group tenths, half-up implied? check later")
