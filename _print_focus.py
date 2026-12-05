#!/usr/bin/env python3
import json
from pathlib import Path

inv = json.loads(Path("/workspace/polymarket-weather/scans/2026-12-05-am/inventory.json").read_text())
out = Path("/workspace/polymarket-weather/scans/2026-12-05-am/focus-print.txt")

def fnum(x):
    try:
        return float(x)
    except Exception:
        return None

lines = []
lines.append(f"fetched_at {inv['fetched_at_asia_shanghai']}")
lines.append("======= FOCUS CITY TEMP (open or recent) =======")
for e in inv["inventory"]:
    t = (e["title"] or "").lower()
    if not (any(c in t for c in ["seoul", "tokyo", "hong kong"]) and "temperature" in t):
        continue
    ed = e.get("eventDate") or ""
    if ed and ed < "2026-11-25":
        continue
    lines.append(f"date={e['eventDate']} closed={e['closed']} vol24={e['volume24hr']} liq={e['liquidity']}")
    lines.append(f"  {e['title']}")
    lines.append(f"  {e['url']}")
    lines.append(f"  res={e.get('res')}")
    for m in e["markets"]:
        ask = fnum(m["ask"])
        flag = ""
        if ask is not None and 0.01 <= ask <= 0.12:
            flag = "  <<CHEAP ASK"
        lines.append(
            f"    {m['title']}: bid={m['bid']} ask={m['ask']} last={m['last']} "
            f"spr={m['spread']} liq={m['liq']} acc={m['acc']} closed={m['closed']}{flag}"
        )
    lines.append("")

events = json.loads(Path("/workspace/polymarket-weather/scans/2026-12-05-am/events-slim.json").read_text())
lines.append("======= SETTLEMENT DESCRIPTIONS (focus open) =======")
for e in events:
    t = (e.get("title") or "").lower()
    ed = e.get("eventDate") or ""
    if not (any(c in t for c in ["seoul", "tokyo", "hong kong"]) and "temperature" in t):
        continue
    if ed and ed < "2026-11-27":
        continue
    if e.get("closed"):
        continue
    lines.append(f"TITLE: {e.get('title')}")
    lines.append(f"slug: {e.get('slug')} eventDate={ed}")
    lines.append(f"event.resolutionSource: {e.get('resolutionSource')}")
    desc = (e.get("description") or "")[:3000]
    lines.append("EVENT DESC:")
    lines.append(desc)
    mkts = e.get("markets") or []
    if mkts:
        md = (mkts[0].get("description") or "")[:3000]
        if md and md != desc:
            lines.append("MARKET0 DESC:")
            lines.append(md)
        lines.append(f"market0 resolutionSource: {mkts[0].get('resolutionSource')}")
    lines.append("=" * 60)

out.write_text("\n".join(lines))
print("wrote", out, "lines", len(lines), "chars", out.stat().st_size)
