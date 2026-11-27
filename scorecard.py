"""Scorecard: one headline metric per indicator, traffic-light thresholds, pillar
scores and the overall verdict. Every boundary is written out explicitly.

Convention: lower bounds are INCLUSIVE, upper bounds EXCLUSIVE, unless a rule
says otherwise (the only exception is CPI, where 6.0% is still inside the RBI band).
"""
import pandas as pd

GREEN, AMBER, RED = "green", "amber", "red"
POINTS = {GREEN: 0, AMBER: 1, RED: 2}

PILLARS = {
    "Pressure": ["inr_3m", "reer_gap", "spread_gap"],
    "Buffers": ["reserves_3m", "import_cover", "ca_gdp"],
    "Policy room": ["cpi_yoy", "real_repo"],
}
PILLAR_WORDS = {
    "Pressure": {GREEN: "low pressure", AMBER: "moderate pressure", RED: "high pressure"},
    "Buffers": {GREEN: "strong", AMBER: "adequate", RED: "thin"},
    "Policy room": {GREEN: "room to ease", AMBER: "limited room", RED: "constrained"},
}

# Human-readable rules, shown in the footnote. Keep in sync with the functions below.
RULES = {
    "inr_3m": ("INR/USD % change over 3 months (+ = rupee depreciation)",
               "Green: change < P75 · Amber: P75 ≤ change < P90 · Red: change ≥ P90, "
               "where P75/P90 are percentiles of all 3-month changes since Jan 2013 (recomputed each refresh)",
               "India's own history (no official benchmark)"),
    "reer_gap": ("REER % gap from trailing 5-year (60-month) average",
                 "Green: |gap| < 5% · Amber: 5% ≤ |gap| < 10% · Red: |gap| ≥ 10% (either direction)",
                 "India's own history (no official benchmark)"),
    "spread_gap": ("India − US 10-year spread vs its trailing 5-year average (pp)",
                   "Green: gap ≥ −0.5 · Amber: −1.0 ≤ gap < −0.5 · Red: gap < −1.0",
                   "India's own history (no official benchmark)"),
    "reserves_3m": ("Reserves (excl. gold) % change over 3 months",
                    "Green: change ≥ 0% · Amber: −5% ≤ change < 0% · Red: change < −5%",
                    "India's own history (e.g. the 2022 drawdown)"),
    "import_cover": ("Import cover, months (goods imports only, reserves excl. gold)",
                     "Green: ≥ 6 · Amber: 3 ≤ cover < 6 · Red: < 3",
                     "IMF 3-months-of-imports rule of thumb; ~6 months = EM median (IMF, 2011)"),
    "ca_gdp": ("Current account balance, % of GDP (IMF WEO, current year)",
               "Green: ≥ −2.5% · Amber: −3.0% ≤ CA < −2.5% · Red: < −3.0%",
               "RBI: sustainable CAD ≈ 2.4–2.8% of GDP (WP 16/2012); 2.5–3.0% (Dy. Gov. Patra, 2022)"),
    "cpi_yoy": ("CPI inflation, % year on year (computed from BIS index)",
                "Green: 2.0% ≤ CPI < 5.0% · Amber: 5.0% ≤ CPI ≤ 6.0% · Red: CPI < 2.0% or CPI > 6.0% "
                "(6.0% itself is amber because it is inside the RBI band)",
                "RBI mandate: 4% target, 2–6% tolerance band"),
    "real_repo": ("Real repo rate = repo − latest CPI YoY (pp)",
                  "Green: ≥ 1.4 · Amber: 0 ≤ real repo < 1.4 · Red: < 0",
                  "RBI estimate of India's neutral real rate: 1.4–1.9% (RBI Bulletin, Jul 2024)"),
}


def rate_inr_3m(chg, p75, p90):
    if chg >= p90:
        return RED
    if chg >= p75:
        return AMBER
    return GREEN


def rate_reer_gap(gap):
    a = abs(gap)
    if a >= 10:
        return RED
    if a >= 5:
        return AMBER
    return GREEN


def rate_spread_gap(gap):
    if gap >= -0.5:
        return GREEN
    if gap >= -1.0:
        return AMBER
    return RED


def rate_reserves_3m(chg):
    if chg >= 0:
        return GREEN
    if chg >= -5:
        return AMBER
    return RED


def rate_import_cover(m):
    if m >= 6:
        return GREEN
    if m >= 3:
        return AMBER
    return RED


def rate_ca(ca):
    if ca >= -2.5:
        return GREEN
    if ca >= -3.0:
        return AMBER
    return RED


def rate_cpi(c):
    if c < 2.0 or c > 6.0:
        return RED
    if c >= 5.0:
        return AMBER
    return GREEN


def rate_real_repo(r):
    if r >= 1.4:
        return GREEN
    if r >= 0:
        return AMBER
    return RED


def pillar_status(avg):
    """Average points: Green [0, 0.5) · Amber [0.5, 1.0] inclusive · Red (1.0, 2.0]."""
    if avg < 0.5:
        return GREEN
    if avg <= 1.0:
        return AMBER
    return RED


def overall(signals, pillars):
    reds = sum(1 for s in signals.values() if s == RED)
    ambers = sum(1 for s in signals.values() if s == AMBER)
    if (pillars["Pressure"] == RED and pillars["Buffers"] == RED) or reds >= 3:
        return "VULNERABLE", RED
    if reds == 0 and ambers <= 2:
        return "STABLE", GREEN
    return "WATCH", AMBER


def score(signals):
    """signals: dict metric_key -> status. Returns pillar statuses/averages and verdict."""
    pillars, avgs = {}, {}
    for p, keys in PILLARS.items():
        pts = [POINTS[signals[k]] for k in keys if k in signals]
        avgs[p] = sum(pts) / len(pts)
        pillars[p] = pillar_status(avgs[p])
    verdict, vcolor = overall(signals, pillars)
    return pillars, avgs, verdict, vcolor
