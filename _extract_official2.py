#!/usr/bin/env python3
import json, re
from pathlib import Path
OUT = Path("/workspace/polymarket-weather/scans/2026-12-05-am")
comp = json.loads((OUT / "comparisons.json").read_text())

print("=== HKO/VHHH/TOKYO_CITY models from comparisons ===")
for sid in ["HKO", "VHHH", "TOKYO_CITY"]:
    print(f"\n## {sid}")
    days = (comp.get("models_focus") or {}).get(sid) or {}
    for d, rows in days.items():
        print(f"  {d}:")
        for r in rows:
            print(
                f"    {r['model']}: hourly_max {r['hourly_max']} at {r['hourly_max_time']} -> {r['hourly_max_rounded']}; daily {r['daily_max']}->{r['daily_max_rounded']}; grid {r['lat']},{r['lon']}"
            )

rhr = json.loads((OUT / "wx/official-raw/hko_rhrread.json").read_text())
print("\n=== rhrread keys ===", list(rhr.keys()))
for k, v in rhr.items():
    if k != "temperature":
        print(k, ":", json.dumps(v, ensure_ascii=False)[:500])

today = (OUT / "wx/official-raw/hko_today.html").read_text()
text = re.sub(r"<script[\s\S]*?</script>", " ", today, flags=re.I)
text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.I)
text = re.sub(r"<[^>]+>", " ", text)
text = re.sub(r"\s+", " ", text)
for m in re.finditer(r".{0,90}(maximum|minimum|highest|lowest|23 degrees|21 degrees|22 degrees|°C).{0,90}", text, re.I):
    s = m.group(0).strip()
    if len(s) > 20:
        print("TODAY:", s)

print("\n=== fnd first day ===")
fnd = json.loads((OUT / "wx/official-raw/hko_fnd.json").read_text())
print("update", fnd.get("updateTime"))
print("generalSituation", fnd.get("generalSituation"))
if fnd.get("weatherForecast"):
    print(json.dumps(fnd["weatherForecast"][0], ensure_ascii=False, indent=2))
