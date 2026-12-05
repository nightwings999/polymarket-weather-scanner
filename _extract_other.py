#!/usr/bin/env python3
import json, re
from pathlib import Path
OUT = Path("/workspace/polymarket-weather/scans/2026-12-05-am")
text = (OUT / "analysis-print.txt").read_text()

# Split by "Highest temperature in"
parts = re.split(r"(?=^Highest temperature in )", text, flags=re.M)
print("sections", len(parts))
# Print compact header + first lines of each other-city section, and Wellington/Paris/London/Shenzhen/Beijing/Qingdao/Moscow/Chengdu/Helsinki/Amsterdam/NYC fully if not too long
keep = [
    "wellington", "paris", "london", "shenzhen", "beijing", "qingdao",
    "moscow", "chengdu", "helsinki", "amsterdam", "nyc", "munich",
    "istanbul", "lucknow", "guangzhou",
]
for p in parts:
    low = p[:80].lower()
    if any(k in low for k in keep):
        # trim model dumps a bit? keep all up to 80 lines
        lines = p.strip().splitlines()
        print("\n" + "=" * 80)
        print("\n".join(lines[:70]))
        if len(lines) > 70:
            print(f"... [{len(lines)-70} more lines]")

# HK leftover markets from inventory
inv = json.loads((OUT / "inventory.json").read_text())
print("\n======= HK 21-23 and leftover open =======")
for e in inv["inventory"]:
    t = (e.get("title") or "").lower()
    if "hong kong" in t and "temperature" in t:
        print(e["title"], "closed", e["closed"], "date", e["eventDate"], "vol24", e["volume24hr"])
        if not e.get("closed"):
            for m in e["markets"]:
                ask = m.get("ask")
                try:
                    af = float(ask) if ask is not None else None
                except Exception:
                    af = None
                if af is not None and af >= 0.008:
                    print(" ", m["title"], "bid", m["bid"], "ask", m["ask"], "last", m["last"], "liq", m["liq"], "acc", m["acc"])

# Tokyo Nov 26 / Seoul Nov 26 / HK Nov 26 already in focus; print Tokyo 25 full books
print("\n======= FOCUS NOV26 residual books =======")
for e in inv["inventory"]:
    t = (e.get("title") or "").lower()
    if e.get("slug") in (
        "highest-temperature-in-tokyo-on-november-26-2026",
        "lowest-temperature-in-seoul-on-november-25-2026",
        "lowest-temperature-in-seoul-on-november-26-2026",
        "lowest-temperature-in-hong-kong-on-november-25-2026",
        "lowest-temperature-in-tokyo-on-november-26-2026",
    ):
        print(e["title"], "closed", e["closed"], "vol24", e["volume24hr"], "liq", e["liquidity"])
        for m in e["markets"]:
            ask = m.get("ask")
            try:
                af = float(ask) if ask is not None else None
            except Exception:
                af = None
            bid = m.get("bid")
            try:
                bf = float(bid) if bid is not None else None
            except Exception:
                bf = None
            if (af is not None and af >= 0.008) or (bf is not None and bf >= 0.01):
                print(" ", m["title"], "bid", m["bid"], "ask", m["ask"], "last", m["last"], "spr", m["spread"], "liq", m["liq"])
