# polymarket-weather-scanner

In-progress research scripts that scan Polymarket highest-temperature (and some lowest-temperature) weather markets.

This snapshot is the 16 Python scripts used in the 2026-12-05 AM scan (about 07:42 Asia/Shanghai). The scripts change almost every day; this is not a packaged app.

## What is included

Source only:

- `_fetch_inventory.py` — fetch open Polymarket weather-event inventory
- `_fetch_wx.py` — fetch official weather, models, and CLOB books
- `_fetch_official_extra.py` — extra official-source fetches
- `_fetch_closed.py` — fetch closed or missing settlement events (added 2026-12-05)
- `_screen.py` — compare cheap (1–10¢) buckets against Open-Meteo, TAF TX, and METAR
- `_analyze.py` — compare METAR/TAF, official sources, and models versus books
- helpers: `_bias_check.py`, `_books_print.py`, `_extract_icao.py`, `_extract_official2.py`, `_extract_other.py`, `_metar_single.py`, `_print_focus.py`, `_print_focus_ext.py`, `_recheck.py`, `_retry_om.py`

Scan outputs, book and inventory dumps, and any personal trading records are intentionally omitted.

## Notes

- Research and screening only. These scripts do not place orders and do not use private keys.
- Many scripts currently hard-code an output path such as `/workspace/polymarket-weather/scans/2026-12-05-am`. Change `OUT` before running them elsewhere.
- They use only the Python standard library.
- Public data sources include Polymarket Gamma/CLOB, Open-Meteo, METAR, TAF, and official meteorological pages.
