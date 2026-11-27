# India macro dashboard: is the rupee under pressure?

**Question:** Is the Indian rupee under pressure, and does India have the external buffers and monetary policy room to handle it?

Live dashboard: see the GitHub Pages link in the repo's *About* box. It refreshes daily at 03:17 UTC and on demand (Actions → *Refresh dashboard* → *Run workflow*).

| File | What it does |
|---|---|
| `series.py` | The 12 series: source, API URL, units, frequency |
| `fetch.py` | Downloads every series; if one fails it keeps the last good data and marks it stale; appends to `refresh_log.csv` |
| `scorecard.py` | Thresholds, pillar scoring and verdict rules (all boundaries explicit) |
| `build.py` | Computes metrics, draws the Plotly charts, writes `site/index.html` and `verification.md` |
| `manual_checks.json` | Values read by hand from each source on 2026-11-23, compared automatically in `verification.md` |
| `.github/workflows/refresh.yml` | Daily + manual schedule: fetch → build → commit data → publish to Pages |
| `PROMPT.md` | The instructions used to produce this dashboard with an AI coding agent |

Sources: BIS (exchange rates, REER, CPI, policy rates), IMF (reserves via FRED; WEO current account), OECD (imports, India 10Y via FRED), Federal Reserve (US 10Y, H.10 cross-check). No API keys required.
