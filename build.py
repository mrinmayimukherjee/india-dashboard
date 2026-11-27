"""Build site/index.html (Plotly dashboard + scorecard) and verification.md from data/."""
import html
import json
import os
from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go

import scorecard as sc
from series import SERIES

DATA = "data"
SITE = "site"
START = pd.Timestamp("2013-01-01")
QUESTION = ("Is the Indian rupee under pressure, and does India have the external buffers "
            "and monetary policy room to handle it?")

# Palette (validated default from the dataviz reference palette, light mode)
C_IN, C_US, C_3 = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
STATUS = {"green": "#0ca30c", "amber": "#fab219", "red": "#d03b3b"}
ICON = {"green": "●", "amber": "▲", "red": "■"}
STATUS_WORD = {"green": "Green", "amber": "Amber", "red": "Red"}


# ---------------------------------------------------------------- data helpers
def load(key):
    path = os.path.join(DATA, f"{key}.csv")
    if not os.path.exists(path):
        return pd.Series(dtype=float)
    df = pd.read_csv(path, parse_dates=["date"])
    return df.set_index("date")["value"].astype(float).sort_index()


def at_or_before(s, d):
    s2 = s[s.index <= d]
    return s2.iloc[-1] if len(s2) else float("nan")


def pct_change_over(s, months):
    """Change vs the last observation on/before the same date `months` earlier, in %."""
    base = pd.Series([at_or_before(s, d - pd.DateOffset(months=months)) for d in s.index], index=s.index)
    return (s / base - 1) * 100


def fmt_date(d, freq):
    d = pd.Timestamp(d)
    if freq.startswith("Annual"):
        return f"{d.year}"
    if freq.startswith("Monthly"):
        return d.strftime("%b %Y")
    return d.strftime("%d %b %Y")


# ---------------------------------------------------------------- compute
def compute():
    S = {k: load(k) for k in SERIES}
    out = {"S": S}

    # 1 INR/USD 3-month change and its historical percentiles
    fx = S["inr_usd"]
    fx3 = pct_change_over(fx, 3)
    hist = fx3[fx3.index >= START + pd.DateOffset(months=3)].dropna()
    out["fx3"] = fx3
    out["inr_3m"] = dict(value=fx3.iloc[-1], p75=hist.quantile(0.75), p90=hist.quantile(0.90),
                         date=fx.index[-1], level=fx.iloc[-1])

    # 2 REER gap vs trailing 60-month average
    reer = S["reer"]
    avg5 = reer.rolling(60).mean()
    out["reer_avg5"] = avg5
    out["reer_gap"] = dict(value=(reer.iloc[-1] / avg5.iloc[-1] - 1) * 100, date=reer.index[-1],
                           level=reer.iloc[-1], avg=avg5.iloc[-1])

    # 3 Reserves (USD bn) 3-month change
    res = S["reserves"] / 1000
    out["res_bn"] = res
    base = at_or_before(res, res.index[-1] - pd.DateOffset(months=3))
    out["reserves_3m"] = dict(value=(res.iloc[-1] / base - 1) * 100, date=res.index[-1],
                              level=res.iloc[-1], base=base,
                              base_date=res.index[-1] - pd.DateOffset(months=3))

    # 4 Import cover = reserves / 3-month average goods imports
    imp_bn = S["imports"] / 1e9
    imp3 = imp_bn.rolling(3).mean()
    cover = (res / imp3).dropna()
    out["cover"] = cover
    out["imp_bn"] = imp_bn
    out["import_cover"] = dict(value=cover.iloc[-1], date=cover.index[-1],
                               imp3=imp3.loc[cover.index[-1]], res=res.loc[cover.index[-1]])

    # 5 CPI YoY computed from the index (unit 628) — exact same month a year earlier
    idx = S["cpi_index"]
    prev = idx.reindex(idx.index - pd.DateOffset(years=1))
    prev.index = idx.index
    cpi = ((idx / prev - 1) * 100).dropna()
    out["cpi"] = cpi
    out["cpi_yoy"] = dict(value=cpi.iloc[-1], date=cpi.index[-1])

    # 6 Real repo rate: monthly (month-end repo − that month's CPI), headline = latest repo − latest CPI
    pin, pus = S["policy_in"], S["policy_us"]
    pin_m = pin.resample("MS").last()
    real_m = (pin_m - cpi).dropna()
    out["real_m"] = real_m
    out["real_repo"] = dict(value=pin.iloc[-1] - cpi.iloc[-1], repo=pin.iloc[-1], repo_date=pin.index[-1],
                            cpi=cpi.iloc[-1], cpi_date=cpi.index[-1], date=cpi.index[-1])
    out["policy_diff"] = dict(value=pin.iloc[-1] - pus.iloc[-1], us=pus.iloc[-1], us_date=pus.index[-1])

    # 7 10-year spread (India monthly − US monthly average), gap vs trailing 60-month average
    yin = S["y10_in"]
    yus_m = S["y10_us"].resample("MS").mean()
    spread = (yin - yus_m).dropna()
    sp_avg5 = spread.rolling(60).mean()
    out["yus_m"], out["spread"], out["spread_avg5"] = yus_m, spread, sp_avg5
    out["spread_gap"] = dict(value=spread.iloc[-1] - sp_avg5.iloc[-1], spread=spread.iloc[-1],
                             avg=sp_avg5.iloc[-1], date=spread.index[-1])

    # 8 Current account % GDP — current calendar year (an IMF projection), else latest
    ca = S["ca_gdp"]
    yr = datetime.now(timezone.utc).year
    cur = pd.Timestamp(f"{yr}-01-01")
    d = cur if cur in ca.index else ca.index[-1]
    out["ca_gdp"] = dict(value=ca.loc[d], date=d, projection=d.year >= yr)
    out["ca_year"] = yr

    # Signals
    sig = {
        "inr_3m": sc.rate_inr_3m(out["inr_3m"]["value"], out["inr_3m"]["p75"], out["inr_3m"]["p90"]),
        "reer_gap": sc.rate_reer_gap(out["reer_gap"]["value"]),
        "spread_gap": sc.rate_spread_gap(out["spread_gap"]["value"]),
        "reserves_3m": sc.rate_reserves_3m(out["reserves_3m"]["value"]),
        "import_cover": sc.rate_import_cover(out["import_cover"]["value"]),
        "ca_gdp": sc.rate_ca(out["ca_gdp"]["value"]),
        "cpi_yoy": sc.rate_cpi(out["cpi_yoy"]["value"]),
        "real_repo": sc.rate_real_repo(out["real_repo"]["value"]),
    }
    pillars, avgs, verdict, vcolor = sc.score(sig)
    out.update(signals=sig, pillars=pillars, avgs=avgs, verdict=verdict, vcolor=vcolor)
    return out


# ---------------------------------------------------------------- charts
def base_layout(fig, ytitle, height=340):
    fig.update_layout(
        height=height, margin=dict(l=60, r=20, t=44, b=40), autosize=True,
        paper_bgcolor="#fcfcfb", plot_bgcolor="#fcfcfb",
        font=dict(family="Inter, system-ui, -apple-system, Segoe UI, sans-serif", size=12, color=INK2),
        hovermode="x unified", showlegend=True,
        legend=dict(orientation="h", y=1.12, x=0, yanchor="bottom", font=dict(size=12, color=INK2)),
        xaxis=dict(showgrid=False, linecolor=AXIS, tickcolor=AXIS, ticks="outside",
                   rangeselector=dict(buttons=[dict(count=1, label="1Y", step="year", stepmode="backward"),
                                               dict(count=3, label="3Y", step="year", stepmode="backward"),
                                               dict(count=5, label="5Y", step="year", stepmode="backward"),
                                               dict(label="All", step="all")],
                                      bgcolor="#f0efec", activecolor="#cde2fb", y=1.12, x=1, xanchor="right", yanchor="bottom",
                                      font=dict(size=11))),
        yaxis=dict(title=dict(text=ytitle, font=dict(size=12, color=MUTED)), gridcolor=GRID,
                   zerolinecolor=AXIS),
    )
    return fig


def line(x, y, name, color, dash=None, width=2, hover="%{y:.2f}"):
    return go.Scatter(x=x, y=y, name=name, mode="lines",
                      line=dict(color=color, width=width, dash=dash), hovertemplate=hover)


def since(s):
    return s[s.index >= START]


def charts(o):
    S, figs = o["S"], {}

    f = go.Figure()
    fx = since(S["inr_usd"])
    f.add_trace(line(fx.index, fx.values, "INR per USD", C_IN, hover="%{y:.2f} INR/USD"))
    figs["inr_usd"] = base_layout(f, "INR per USD (↑ = weaker rupee)")
    figs["inr_usd"].update_layout(showlegend=False)

    f = go.Figure()
    r, a = since(S["reer"]), since(o["reer_avg5"])
    f.add_trace(line(r.index, r.values, "REER (broad)", C_IN))
    f.add_trace(line(a.index, a.values, "Trailing 5-year average", MUTED, dash="dot", width=1.5))
    figs["reer"] = base_layout(f, "Index (↑ = stronger rupee)")

    f = go.Figure()
    rb = since(o["res_bn"])
    f.add_trace(line(rb.index, rb.values, "Reserves excl. gold", C_IN, hover="$%{y:.1f} bn"))
    figs["reserves"] = base_layout(f, "USD billions")
    figs["reserves"].update_layout(showlegend=False)

    f = go.Figure()
    cv = since(o["cover"])
    f.add_trace(line(cv.index, cv.values, "Import cover", C_IN, hover="%{y:.1f} months"))
    for yv, lab in [(6, "6 months (green threshold)"), (3, "3 months (IMF rule of thumb)")]:
        f.add_hline(y=yv, line=dict(color=MUTED, width=1, dash="dot"),
                    annotation_text=lab, annotation_position="bottom left",
                    annotation_font=dict(size=11, color=MUTED))
    figs["import_cover"] = base_layout(f, "Months of goods imports")
    figs["import_cover"].update_layout(showlegend=False)

    f = go.Figure()
    cpi, pub = since(o["cpi"]), since(S["cpi_yoy_pub"])
    f.add_hrect(y0=2, y1=6, fillcolor="#e1e0d9", opacity=0.45, line_width=0,
                annotation_text="RBI tolerance band 2–6%", annotation_position="top left",
                annotation_font=dict(size=11, color=MUTED))
    f.add_hline(y=4, line=dict(color=MUTED, width=1, dash="dot"))
    f.add_trace(line(cpi.index, cpi.values, "Computed from index (used in scorecard)", C_IN, hover="%{y:.2f}%"))
    f.add_trace(line(pub.index, pub.values, "BIS published YoY (cross-check)", C_US, dash="dot", width=1.5,
                     hover="%{y:.2f}%"))
    figs["cpi"] = base_layout(f, "% year on year")

    f = go.Figure()
    pin, pus, rr = since(S["policy_in"]), since(S["policy_us"]), since(o["real_m"])
    f.add_trace(go.Scatter(x=pin.index, y=pin.values, name="RBI repo rate", mode="lines",
                           line=dict(color=C_IN, width=2, shape="hv"), hovertemplate="%{y:.2f}%"))
    f.add_trace(go.Scatter(x=pus.index, y=pus.values, name="US Fed (target midpoint)", mode="lines",
                           line=dict(color=C_US, width=2, shape="hv"), hovertemplate="%{y:.3f}%"))
    f.add_trace(line(rr.index, rr.values, "India real repo (repo − CPI YoY)", C_3, hover="%{y:.2f}%"))
    f.add_hline(y=1.4, line=dict(color=MUTED, width=1, dash="dot"),
                annotation_text="RBI neutral real-rate estimate, lower bound 1.4%",
                annotation_position="top left", annotation_font=dict(size=11, color=MUTED))
    f.add_hline(y=0, line=dict(color=AXIS, width=1))
    figs["policy"] = base_layout(f, "% per year")

    f = go.Figure()
    yin, yus, sp = since(S["y10_in"]), since(o["yus_m"]), since(o["spread"])
    f.add_trace(line(yin.index, yin.values, "India 10Y", C_IN, hover="%{y:.2f}%"))
    f.add_trace(line(yus.index, yus.values, "US 10Y (monthly avg)", C_US, hover="%{y:.2f}%"))
    f.add_trace(line(sp.index, sp.values, "Spread India − US", C_3, hover="%{y:.2f} pp"))
    figs["yields"] = base_layout(f, "% per year / percentage points")

    f = go.Figure()
    ca = S["ca_gdp"]
    ca = ca[ca.index.year >= 2005]
    yr = o["ca_year"]
    act, proj = ca[ca.index.year < yr], ca[ca.index.year >= yr]
    f.add_trace(go.Bar(x=act.index.year, y=act.values, name="Actual / IMF estimate", marker_color=C_IN,
                       hovertemplate="%{x}: %{y:.1f}% of GDP"))
    f.add_trace(go.Bar(x=proj.index.year, y=proj.values, name="IMF projection", marker_color="#86b6ef",
                       marker_pattern_shape="/", marker_pattern_fgcolor=C_IN,
                       hovertemplate="%{x} (projection): %{y:.1f}% of GDP"))
    f.add_hline(y=-2.5, line=dict(color=MUTED, width=1, dash="dot"),
                annotation_text="−2.5% (RBI sustainable-CAD range starts)", annotation_position="bottom left",
                annotation_font=dict(size=11, color=MUTED))
    base_layout(f, "% of GDP")
    f.update_layout(bargap=0.25, hovermode="closest", xaxis=dict(rangeselector=None, type="linear", dtick=2))
    figs["ca"] = f
    return figs


# ---------------------------------------------------------------- html
def esc(x):
    return html.escape(str(x))


def badge(status, text=None):
    text = text or STATUS_WORD[status]
    fg = "#0b0b0b" if status == "amber" else "#ffffff"
    return (f'<span class="badge" style="background:{STATUS[status]};color:{fg}">'
            f'{ICON[status]} {esc(text)}</span>')


def chart_card(num, title, fig, meta, status_info, note=None):
    stale = ""
    if status_info.get("status") == "stale":
        stale = (f'<div class="stale">⚠ STALE — the latest fetch failed ({esc(status_info.get("message", ""))[:160]}). '
                 f'Showing last good data, fetched {esc(status_info.get("last_success_utc", "never"))}.</div>')
    rows = "".join(f"<tr><th>{esc(k)}</th><td>{v}</td></tr>" for k, v in meta)
    note_html = f'<p class="note">{note}</p>' if note else ""
    plot = fig.to_html(full_html=False, include_plotlyjs=False,
                       config={"displayModeBar": False, "responsive": True})
    return f"""
<section class="card" id="chart{num}">
  <h3><span class="num">{num}</span>{esc(title)}</h3>
  {stale}
  {plot}
  <table class="meta">{rows}</table>
  {note_html}
</section>"""


def src_link(key):
    s = SERIES[key]
    return (f'<a href="{esc(s["page_url"])}" target="_blank" rel="noopener">{esc(s["source"])}</a> '
            f'· <a href="{esc(s["api_url"])}" target="_blank" rel="noopener">API</a>')


def latest_txt(key, value_fmt, transform=lambda v: v):
    s = load(key)
    sp = SERIES[key]
    return f"{fmt_date(s.index[-1], sp['freq'])}: <b>{value_fmt.format(transform(s.iloc[-1]))}</b>"


def build_html(o, figs, status):
    sig, pil = o["signals"], o["pillars"]
    st = status.get("series", {})
    refreshed = status.get("last_successful_refresh_utc", "n/a")

    i3, rg, sg = o["inr_3m"], o["reer_gap"], o["spread_gap"]
    r3, ic, ca = o["reserves_3m"], o["import_cover"], o["ca_gdp"]
    cp, rr = o["cpi_yoy"], o["real_repo"]

    def stale_mark(*keys):
        return " ⚠ stale" if any(st.get(k, {}).get("status") == "stale" for k in keys) else ""

    rows = [
        ("Pressure", "inr_3m", "INR/USD, 3-month change", f"{i3['value']:+.2f}%",
         f"to {i3['level']:.2f} on {fmt_date(i3['date'], 'Daily')}; P75 = {i3['p75']:+.2f}%, P90 = {i3['p90']:+.2f}%",
         stale_mark("inr_usd")),
        ("Pressure", "reer_gap", "REER vs 5-year average", f"{rg['value']:+.1f}%",
         f"{rg['level']:.2f} vs avg {rg['avg']:.2f} ({fmt_date(rg['date'], 'Monthly')})", stale_mark("reer")),
        ("Pressure", "spread_gap", "10Y spread vs 5-year average", f"{sg['value']:+.2f} pp",
         f"spread {sg['spread']:.2f} pp vs avg {sg['avg']:.2f} pp ({fmt_date(sg['date'], 'Monthly')})",
         stale_mark("y10_in", "y10_us")),
        ("Buffers", "reserves_3m", "Reserves, 3-month change", f"{r3['value']:+.1f}%",
         f"${r3['base']:.1f} bn → ${r3['level']:.1f} bn ({fmt_date(r3['base_date'], 'Monthly')} → {fmt_date(r3['date'], 'Monthly')})",
         stale_mark("reserves")),
        ("Buffers", "import_cover", "Import cover", f"{ic['value']:.1f} months",
         f"${ic['res']:.1f} bn ÷ ${ic['imp3']:.1f} bn avg monthly goods imports ({fmt_date(ic['date'], 'Monthly')})",
         stale_mark("reserves", "imports")),
        ("Buffers", "ca_gdp", "Current account", f"{ca['value']:+.1f}% of GDP",
         f"{ca['date'].year}{' (IMF projection)' if ca['projection'] else ''}", stale_mark("ca_gdp")),
        ("Policy room", "cpi_yoy", "CPI inflation", f"{cp['value']:.2f}%",
         f"{fmt_date(cp['date'], 'Monthly')}; RBI band 2–6%", stale_mark("cpi_index")),
        ("Policy room", "real_repo", "Real repo rate", f"{rr['value']:+.2f} pp",
         f"repo {rr['repo']:.2f}% ({fmt_date(rr['repo_date'], 'Daily')}) − CPI {rr['cpi']:.2f}% ({fmt_date(rr['cpi_date'], 'Monthly')})",
         stale_mark("policy_in", "cpi_index")),
    ]
    trs = []
    prev = None
    for pillar, key, name, val, detail, stl in rows:
        word = sc.PILLAR_WORDS[pillar][sig[key]] if pillar == "Policy room" else STATUS_WORD[sig[key]]
        pcell = ""
        if pillar != prev:
            n = sum(1 for r in rows if r[0] == pillar)
            pcell = (f'<td rowspan="{n}" class="pillar"><b>{pillar}</b><br>'
                     f'{badge(pil[pillar], sc.PILLAR_WORDS[pillar][pil[pillar]])}'
                     f'<div class="avg">avg score {o["avgs"][pillar]:.2f}</div></td>')
            prev = pillar
        trs.append(f"<tr>{pcell}<td>{esc(name)}</td><td class='val'>{esc(val)}</td>"
                   f"<td>{badge(sig[key], word)}</td><td class='detail'>{esc(detail)}{esc(stl)}</td></tr>")

    verdict_line = (f"{o['verdict']} — rupee under {sc.PILLAR_WORDS['Pressure'][pil['Pressure']]}; "
                    f"buffers {sc.PILLAR_WORDS['Buffers'][pil['Buffers']]}; "
                    f"policy room: {sc.PILLAR_WORDS['Policy room'][pil['Policy room']]} "
                    f"(real repo {rr['value']:+.2f} pp, CPI {cp['value']:.2f}%).")

    summary = [
        f"<b>Rupee:</b> {i3['level']:.2f} per USD, {'weaker' if i3['value'] > 0 else 'stronger'} by "
        f"{abs(i3['value']):.1f}% over 3 months; the real effective rate is {abs(rg['value']):.1f}% "
        f"{'below' if rg['value'] < 0 else 'above'} its 5-year average.",
        f"<b>Buffers:</b> reserves ex-gold ${r3['level']:.0f} bn ({r3['value']:+.1f}% in 3 months), "
        f"≈{ic['value']:.1f} months of goods imports; IMF sees the current account at {ca['value']:+.1f}% of GDP in {ca['date'].year}.",
        f"<b>Policy room:</b> CPI {cp['value']:.2f}% vs repo {rr['repo']:.2f}% → real repo {rr['value']:+.2f} pp; "
        f"repo is {o['policy_diff']['value']:+.2f} pp over the US policy rate and the 10Y spread is "
        f"{sg['spread']:.2f} pp ({sg['value']:+.2f} pp vs its 5-year average).",
    ]

    # ---- per-chart metadata
    def m(key, transform, extra=None, value_fmt="{:.2f}", tf=lambda v: v):
        sp = SERIES[key]
        meta = [("Units", esc(sp["units"])), ("Frequency", esc(sp["freq"])), ("Source", src_link(key)),
                ("Latest observation", latest_txt(key, value_fmt, tf)), ("Transformation", transform)]
        return meta + (extra or [])

    cards = []
    cards.append(chart_card(1, "Rupee vs US dollar (INR per USD)", figs["inr_usd"],
        m("inr_usd", "None for the chart. Scorecard uses the % change vs the last observation on/before the date 3 months earlier.",
          [("Quotation", "<b>INR per 1 USD — a rise means the rupee is depreciating.</b> "
                         "BIS daily values track the Fed's New York rate within about 0.03 INR; the RBI/FBIL Mumbai reference rate can differ by up to ~0.3 INR on volatile days (see verification.md).")]),
        st.get("inr_usd", {})))
    cards.append(chart_card(2, "Real effective exchange rate (broad, 64 economies)", figs["reer"],
        m("reer", "None. Dotted line = trailing 60-month average; scorecard uses % gap of latest value from it.",
          [("Quotation", "<b>Index of the rupee's value — a rise means the rupee is appreciating</b> (opposite direction to chart 1). "
                         "Real = adjusted for relative consumer prices.")]),
        st.get("reer", {})))
    cards.append(chart_card(3, "Foreign exchange reserves, excluding gold", figs["reserves"],
        m("reserves", "Divided by 1,000 (USD mn → USD bn).", value_fmt="${:,.1f} bn", tf=lambda v: v / 1000),
        st.get("reserves", {}),
        note="Valued in US dollars, so changes include valuation effects on non-USD assets as well as RBI purchases/sales. "
             "Note (2026): the Jun–Sep 2026 jump largely reflects inflows from the RBI's June 2026 deposit/borrowing swap schemes; "
             "swap-funded reserves come with forward obligations, so gross reserves overstate the net buffer. See verification.md."))
    cards.append(chart_card(4, "Import cover (goods imports only, reserves excl. gold; understates the RBI's published figure)",
        figs["import_cover"],
        [("Units", "Months"), ("Frequency", "Monthly"),
         ("Source", f"Computed: chart 3 ÷ {src_link('imports')}"),
         ("Latest observation", f"{fmt_date(ic['date'], 'Monthly')}: <b>{ic['value']:.1f} months</b>"),
         ("Imports latest", latest_txt("imports", "${:,.1f} bn", lambda v: v / 1e9)),
         ("Transformation", "Reserves (USD bn) ÷ 3-month average of monthly goods imports (USD bn). "
                            "Goods only (no services) and reserves exclude gold, so this differs from the RBI's own import-cover figure.")],
        {"status": "stale", **st.get("imports", {})} if st.get("imports", {}).get("status") == "stale"
        else st.get("reserves", {})))
    cards.append(chart_card(5, "CPI inflation", figs["cpi"],
        m("cpi_index", "<b>YoY % = (index this month ÷ index same month a year earlier − 1) × 100</b>, computed from BIS unit 628. "
                       "Cross-checked against BIS's published YoY series (unit 771, dotted).",
          [("Computed YoY latest", f"{fmt_date(cp['date'], 'Monthly')}: <b>{cp['value']:.2f}%</b>"),
           ("Published YoY latest", latest_txt("cpi_yoy_pub", "{:.2f}%"))]),
        st.get("cpi_index", {})))
    cards.append(chart_card(6, "Policy rates: RBI vs Fed, and India's real repo rate", figs["policy"],
        [("Units", "% per year"), ("Frequency", "Daily (policy rates); monthly (real rate)"),
         ("Source", f"{src_link('policy_in')}<br>{src_link('policy_us')}"),
         ("Latest observation", f"RBI {latest_txt('policy_in', '{:.2f}%')} · US {latest_txt('policy_us', '{:.3f}%')}"),
         ("Transformation", "Real repo = month-end repo − that month's CPI YoY (chart 5). US = midpoint of the fed funds target range. "
                            f"Repo − US policy rate differential now {o['policy_diff']['value']:+.2f} pp.")],
        st.get("policy_in", {})))
    cards.append(chart_card(7, "10-year government bond yields and spread", figs["yields"],
        [("Units", "% per year; spread in percentage points"), ("Frequency", "Monthly (US daily series averaged to months)"),
         ("Source", f"{src_link('y10_in')}<br>{src_link('y10_us')}"),
         ("Latest observation", f"India {latest_txt('y10_in', '{:.2f}%')} · US {latest_txt('y10_us', '{:.2f}%')}"),
         ("Transformation", "US daily yields averaged by calendar month; spread = India − US for months where both exist. "
                            f"Latest spread {sg['spread']:.2f} pp ({fmt_date(sg['date'], 'Monthly')}).")],
        st.get("y10_in", {}) if st.get("y10_in", {}).get("status") == "stale" else st.get("y10_us", {})))
    cards.append(chart_card(8, "Current account balance", figs["ca"],
        m("ca_gdp", f"None. <b>{o['ca_year']} onward are IMF projections</b> (hatched); the most recent actual year may itself be an IMF estimate. "
                    "IMF figures for India are on a fiscal-year basis (e.g. 2025 = Apr 2025–Mar 2026).",
          value_fmt="{:+.1f}% of GDP"),
        st.get("ca_gdp", {})))

    rules = "".join(f"<li><b>{esc(t)}</b>: {esc(r)}. <i>Basis: {esc(b)}.</i></li>" for t, r, b in sc.RULES.values())

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>India: is the rupee under pressure? — Macro dashboard</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js" charset="utf-8"></script>
<style>
:root{{--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;--grid:#e1e0d9;--surface:#fcfcfb;--plane:#f9f9f7}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--plane);color:var(--ink);
font:15px/1.5 Inter,system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:1180px;margin:0 auto;padding:28px 20px 60px}}
h1{{font-size:26px;margin:0 0 4px}} h2{{font-size:19px;margin:32px 0 10px}} h3{{font-size:16px;margin:0 0 6px}}
.q{{font-size:17px;color:var(--ink2);margin:0 0 14px}}
.stamps{{display:flex;flex-wrap:wrap;gap:8px 22px;font-size:13px;color:var(--ink2)}}
.stamps b{{color:var(--ink)}}
.verdict{{margin:18px 0 8px;padding:14px 18px;border-radius:10px;background:var(--surface);border-left:6px solid {STATUS[o['vcolor']]};font-size:17px}}
.summary{{margin:6px 0 0;padding-left:20px;color:var(--ink2)}}
.card{{background:var(--surface);border:1px solid var(--grid);border-radius:12px;padding:16px 18px;margin:0 0 18px}}
.grid{{display:grid;grid-template-columns:1fr;gap:18px}}
.grid .card{{margin:0}}
.num{{display:inline-block;min-width:22px;height:22px;border-radius:11px;background:#f0efec;text-align:center;font-size:12px;line-height:22px;margin-right:8px;color:var(--ink2)}}
table{{border-collapse:collapse;width:100%}}
.score td,.score th{{border-bottom:1px solid var(--grid);padding:8px 10px;text-align:left;vertical-align:top;font-size:14px}}
.score th{{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.03em}}
.score .val{{font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap}}
.score .detail{{color:var(--ink2);font-size:13px}} .pillar{{background:#f5f5f2;width:150px}}
.avg{{font-size:12px;color:var(--muted);margin-top:4px}}
.badge{{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap}}
.meta th{{width:150px;text-align:left;font-weight:600;color:var(--ink2);padding:3px 8px 3px 0;vertical-align:top;font-size:13px}}
.meta td{{padding:3px 0;font-size:13px;color:var(--ink2)}}
.note{{font-size:12.5px;color:var(--ink2);background:#f5f5f2;padding:8px 10px;border-radius:8px;margin:8px 0 0}}
.stale{{background:#fff3d6;border:1px solid #fab219;padding:6px 10px;border-radius:8px;font-size:13px;margin-bottom:6px}}
.foot{{font-size:13px;color:var(--ink2)}} .foot li{{margin-bottom:4px}}
a{{color:#1c5cab}}
@media(max-width:600px){{.grid{{grid-template-columns:1fr}}.pillar{{width:auto}}}}
</style></head><body><main>
<h1>India macro dashboard: the rupee, buffers and policy room</h1>
<p class="q"><b>Question:</b> {esc(QUESTION)}</p>
<div class="stamps">
  <span>Last successful refresh: <b>{esc(refreshed)}</b> (UTC)</span>
  <span>Observation dates differ by series — see each row and chart.</span>
  <span>Updates daily via GitHub Actions</span>
</div>
<p class="foot" style="margin:8px 0 0"><b>Sample period:</b> charts start in January 2013 (current account: 2005, with IMF projections to 2031). That window includes the 2013 "taper tantrum" (the benchmark episode of rupee stress), the 2016 move to inflation targeting, the 2022 Fed hiking cycle and the 2026 reserve build-up, so today's readings can be compared with real stress and calm periods. Use the 1Y/3Y/5Y buttons to zoom in.</p>

<div class="verdict">{badge(o['vcolor'], o['verdict'])}&nbsp; {esc(verdict_line)}</div>
<ul class="summary">{''.join(f'<li>{s}</li>' for s in summary)}</ul>

<h2>Scorecard</h2>
<section class="card">
<table class="score">
<tr><th>Pillar</th><th>Headline metric</th><th>Reading</th><th>Signal</th><th>Detail (observation date)</th></tr>
{''.join(trs)}
</table>
<p class="foot">Thresholds, scoring and caveats are in the <a href="#footnote">footnote</a>. Signals are recomputed from the data at every refresh.</p>
</section>

<h2>Is the rupee under pressure?</h2>
<div class="grid">{cards[0]}{cards[1]}</div>
<div class="grid" style="margin-top:18px">{cards[6]}</div>
<h2>Does India have the external buffers?</h2>
<div class="grid">{cards[2]}{cards[3]}</div>
<div class="grid" style="margin-top:18px">{cards[7]}</div>
<h2>Does the RBI have monetary policy room?</h2>
<div class="grid">{cards[4]}{cards[5]}</div>

<h2 id="footnote">Footnote: how the scorecard works</h2>
<section class="card foot">
<p><b>Boundary convention:</b> lower bounds are inclusive and upper bounds exclusive, so a reading exactly on a boundary belongs to the band that starts there (e.g. import cover of exactly 6.0 months is Green; reserves change of exactly −5.0% is Amber). The one exception is CPI, where 6.0% is Amber because it is inside the RBI band. Every rule below spells out its boundaries.</p>
<ol>{rules}</ol>
<p><b>Pillar score:</b> Green = 0, Amber = 1, Red = 2 points; average within each pillar. Green if average &lt; 0.5; Amber if 0.5 ≤ average ≤ 1.0 (both ends inclusive); Red if average &gt; 1.0.
Pillar labels: Pressure = low / moderate / high pressure; Buffers = strong / adequate / thin; Policy room = <b>room to ease / limited room / constrained</b> (red here means the RBI has little room to cut, not a crisis).</p>
<p><b>Overall verdict:</b> <b>VULNERABLE</b> if Pressure and Buffers are both Red, or if 3 or more indicators are Red. Otherwise <b>STABLE</b> if no indicator is Red and at most 2 are Amber. Otherwise <b>WATCH</b>.</p>
<p><b>Caveats.</b>
(1) CPI inflation and the real repo rate both draw on the same inflation reading, so inflation is effectively <b>weighted twice</b> in the Policy room pillar.
(2) The real repo rate here uses <i>past</i> (latest actual) inflation; the RBI judges its stance against <i>projected</i> inflation, so this measure can differ from the RBI's own view.
(3) Three thresholds (INR change, REER gap, 10Y spread gap) and the reserves-change threshold rest on India's own history, not an official benchmark.
(4) Import cover uses goods imports only and reserves excluding gold, so it understates the RBI's published import-cover figure.
(5) Reserves are measured in USD and include valuation effects; in 2026 they were boosted by swap-funded RBI schemes that carry forward obligations.
(6) Current-account readings for the current year onward are IMF projections.</p>
<p>Sources are primary: BIS, IMF, OECD and the Federal Reserve (FRED used only where it republishes IMF/OECD/Fed data). Benchmarks: IMF reserve-adequacy work; RBI Working Paper 16/2012 on sustainable CAD; RBI Bulletin July 2024 on the natural rate; RBI Act inflation-targeting mandate (4% ± 2%, renewed to March 2031).
Data checks: see <a href="https://github.com/{esc(os.environ.get('GITHUB_REPOSITORY', ''))}/blob/main/verification.md">verification.md</a> and
<a href="https://github.com/{esc(os.environ.get('GITHUB_REPOSITORY', ''))}/blob/main/refresh_log.csv">refresh_log.csv</a>.</p>
</section>
</main></body></html>"""


# ---------------------------------------------------------------- verification.md
def build_verification(o, status):
    S = o["S"]
    lines = ["# Verification", "",
             f"Generated: {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC · "
             f"Last successful refresh: {status.get('last_successful_refresh_utc', 'n/a')}", "",
             "## 1. One observation per series (check by hand)", "",
             "Open the source link, find the date, and compare with the value below.", "",
             "| Series | Date | Value in dashboard data | Human-readable source | Exact API URL |",
             "|---|---|---|---|---|"]
    for k, sp in SERIES.items():
        s = S[k]
        if s.empty:
            lines.append(f"| {sp['label']} | — | no data | {sp['page_url']} | {sp['api_url']} |")
            continue
        if k == "ca_gdp":  # show the current-year figure used in the scorecard, not the last projection year
            d = o["ca_gdp"]["date"]
            lines.append(f"| {sp['label']} (`{k}`) | {d.year} (IMF projection) | {s.loc[d]:,.6g} ({sp['units']}) | "
                         f"[link]({sp['page_url']}) | `{sp['api_url']}` |")
            continue
        lines.append(f"| {sp['label']} (`{k}`) | {s.index[-1]:%Y-%m-%d} | {s.iloc[-1]:,.6g} ({sp['units']}) | "
                     f"[link]({sp['page_url']}) | `{sp['api_url']}` |")

    # Manual checks recorded when the dashboard was built
    mpath = "manual_checks.json"
    if os.path.exists(mpath):
        mc = json.load(open(mpath))
        lines += ["", "## 2. Values checked by hand against the original source",
                  "", f"Checked on {mc['checked_on']} by opening each source endpoint directly. "
                  "The table compares that hand-read value with what the automated fetch stored for the same date.", "",
                  "| Series | Date | Hand-read from source | Automated fetch | Match? |", "|---|---|---|---|---|"]
        for c in mc["checks"]:
            s = S.get(c["series"], pd.Series(dtype=float))
            d = pd.Timestamp(c["date"])
            got = s.get(d, float("nan"))
            # tolerance = half a unit in the last decimal place of the hand-read value (display rounding)
            dec = len(repr(float(c["value"])).split(".")[1].rstrip("0")) if "." in repr(float(c["value"])) else 0
            tol = 0.5 * 10 ** (-dec) if dec else 0.5
            ok = abs(got - c["value"]) <= tol if pd.notna(got) else False
            lines.append(f"| {SERIES[c['series']]['label']} | {c['date']} | {c['value']:,.6g} | "
                         f"{'missing' if pd.isna(got) else f'{got:,.6g}'} | {'✅ yes' if ok else '❌ NO — investigate'} |")

    # CPI cross-check
    cpi, pub = o["cpi"], S["cpi_yoy_pub"]
    j = pd.concat([cpi.rename("computed"), pub.rename("published")], axis=1, sort=True).dropna().tail(12)
    lines += ["", "## 3. CPI: computed YoY (from index, unit 628) vs BIS published YoY (unit 771)", "",
              "Transformation: `YoY % = (index_t / index_(t-12 months) - 1) * 100`.", "",
              "| Month | Index (628) | Computed YoY % | Published YoY % (771) | Difference (pp) |", "|---|---|---|---|---|"]
    for d, r in j.iterrows():
        lines.append(f"| {d:%Y-%m} | {S['cpi_index'].get(d, float('nan')):.4f} | {r.computed:.4f} | "
                     f"{r.published:.4f} | {r.computed - r.published:+.4f} |")
    maxdiff = (j.computed - j.published).abs().max() if len(j) else float("nan")
    lines += ["", f"Largest absolute difference over the last 12 months: **{maxdiff:.4f} pp**.",
              "Note: the BIS index is flat for Aug–Oct 2025 (identical values), which looks like a splice when India's CPI "
              "moved to a new base year; the published YoY series reflects the same data, so the two still agree."]

    # FX cross-check: BIS vs Fed H.10, plus RBI/FBIL weekly reference rates read by hand
    bis, fed = S["inr_usd"], S["dexinus"]
    fbil = {"2026-10-16": 95.02, "2026-10-23": 94.94, "2026-10-30": 95.25, "2026-11-06": 94.14, "2026-11-13": 94.20}
    dates = sorted(set(pd.to_datetime(list(fbil))) | set(pd.concat([bis, fed], axis=1, sort=True).dropna().tail(3).index))
    lines += ["", "## 4. INR/USD: BIS vs Federal Reserve H.10 (DEXINUS) vs RBI/FBIL reference rate", "",
              "| Date | BIS (dashboard) | Fed H.10 (noon, New York) | RBI/FBIL reference (~1:30 pm Mumbai) | BIS − Fed | BIS − FBIL |",
              "|---|---|---|---|---|---|"]
    for d in dates:
        b_, f_ = bis.get(d, float("nan")), fed.get(d, float("nan"))
        r_ = fbil.get(d.strftime("%Y-%m-%d"), float("nan"))
        def fm(x, n=4):
            return "—" if pd.isna(x) else f"{x:.{n}f}"
        lines.append(f"| {d:%Y-%m-%d} | {fm(b_)} | {fm(f_)} | {fm(r_, 2)} | {fm(b_ - f_, 3)} | {fm(b_ - r_, 3)} |")
    lines += ["", "FBIL values were read by hand from the RBI Weekly Statistical Supplement "
              "(https://www.rbi.org.in/scripts/BS_NSDPDisplay.aspx?param=4, released 20 Nov 2026).", "",
              "**Why the numbers differ.** The rupee trades continuously, so each source's value depends on *when* it is fixed. "
              "The Fed's H.10 rate is the noon buying rate in New York. The RBI/FBIL reference rate is fixed around 1:30 pm in Mumbai, "
              "roughly 9.5–10.5 hours earlier. The BIS daily series moves almost one-for-one with the Fed's "
              "(gaps of 0.03 INR or less, i.e. rounding and source timing), but differs from the Mumbai fixing by up to ~0.3 INR "
              "on volatile days (e.g. 30 Oct 2026, when the rupee moved during the New York session). These gaps are timing effects, not data errors. "
              "The dashboard uses BIS because H.10 is published with about a one-week lag."]

    # Reserves check
    res = S["reserves"]
    def g(d):
        return res.get(pd.Timestamp(d), float("nan"))
    jun, jul, aug, sep = g("2026-06-01"), g("2026-07-01"), g("2026-08-01"), g("2026-09-01")
    lines += ["", "## 5. Reserves: the +11.6% three-month change (June → September 2026)", "",
              "| Month | Reserves excl. gold (USD mn) | Month-on-month |", "|---|---|---|",
              f"| Jun 2026 | {jun:,.1f} | |", f"| Jul 2026 | {jul:,.1f} | {jul - jun:+,.1f} |",
              f"| Aug 2026 | {aug:,.1f} | {aug - jul:+,.1f} |", f"| Sep 2026 | {sep:,.1f} | {sep - aug:+,.1f} |", "",
              f"Change Jun → Sep: **{(sep / jun - 1) * 100:+.2f}%** (USD {sep - jun:+,.1f} mn). The value was confirmed against FRED "
              "series TRESEGINM052N (IMF IFS) by hand.", "",
              "**Interpretation.** This is not a series break or a revision. Most of the rise came in July–August 2026, after the RBI "
              "announced special schemes in June 2026 to attract dollar inflows (a concessional swap window for FCNR(B) bank deposits plus "
              "foreign-currency borrowing), which it absorbed into reserves through FX swaps. Press reports put the addition at about "
              "USD 47 bn since the 5 June announcement, and the deposit window was closed a month early, on 31 August, because inflows "
              "were so strong. Valuation effects (moves in EUR/GBP/JPY holdings) add some noise but are small relative to this. "
              "Caveat: swap-funded reserves carry forward obligations to return dollars later, so the gross increase overstates the net "
              "improvement in the buffer — the same mechanism India used after the 2013 taper tantrum."]

    # Original-source checks for series that reach the dashboard via FRED
    lines += ["", "## 6. Series republished by FRED, checked against the original publisher", "",
              "Three series reach the dashboard through FRED. Each was also checked by hand against the original publisher on 2026-11-24. "
              "Exact matches are not expected because of definitions and timing, so the reason for each gap is given.", "",
              "| Series | Dashboard (FRED) | Original publisher | Original value | Gap | Why |", "|---|---|---|---|---|---|",
              "| Reserves excl. gold, end-Sep 2026 | USD 631,720 mn (end of month, 30 Sep) | RBI Weekly Statistical Supplement, week ended 25 Sep 2026 "
              "(https://www.rbi.org.in/Scripts/WSSView.aspx?Id=28744) | FCA 615,411 + SDRs 18,642 + IMF reserve position 4,804 = **USD 638,857 mn** | "
              "−7,137 mn (−1.1%) | Different dates: RBI's weekly figure is for 25 Sep, while the IMF figure is end-month. Foreign currency assets were falling "
              "fast in late September (−USD 15.6 bn in the week to 25 Sep), so a lower end-month figure is consistent. |",
              "| Goods imports, Sep 2026 | USD 72.89 bn (seasonally adjusted) | Ministry of Commerce, PIB release for September 2026 (15 Oct 2026) | "
              "**USD 74.61 bn** (not seasonally adjusted, quick estimate) | −1.72 bn (−2.3%) | The OECD series is seasonally adjusted; September is a "
              "seasonally strong import month (festival gold), so the adjusted value is lower. |",
              "| India 10-year yield, Oct 2026 | 7.38% (OECD monthly average) | RBI WSS: FBIL 10-year G-Sec par yield, weeks ended 16, 23, 30 Oct 2026 "
              "(https://www.rbi.org.in/scripts/BS_NSDPDisplay.aspx?param=4) | **7.40%, 7.52%, 7.45%** | OECD average is 0.02–0.14 pp below these "
              "week-end readings | OECD averages all trading days in October, including the first two weeks (not shown on the RBI page), "
              "and uses a benchmark bond rather than the FBIL par-yield curve. A gap of about 0.1 pp is within normal range. |"]

    # Refresh evidence
    if os.path.exists("refresh_log.csv"):
        log = pd.read_csv("refresh_log.csv")
        last_ts = log["timestamp_utc"].iloc[-1]
        tail = log[log["timestamp_utc"] == last_ts]
        lines += ["", "## 7. Latest refresh (from refresh_log.csv)", "",
                  f"Run at {last_ts}: {int((tail['status'] == 'ok').sum())}/{len(tail)} series fetched successfully.", "",
                  "| Series | Status | Latest obs | Latest value | Rows |", "|---|---|---|---|---|"]
        for _, r in tail.iterrows():
            lines.append(f"| {r['series']} | {r['status']} | {r['latest_obs_date']} | {r['latest_value']} | {r['rows']} |")
    return "\n".join(lines) + "\n"


def main():
    with open(os.path.join(DATA, "status.json")) as f:
        status = json.load(f)
    o = compute()
    figs = charts(o)
    os.makedirs(SITE, exist_ok=True)
    with open(os.path.join(SITE, "index.html"), "w") as f:
        f.write(build_html(o, figs, status))
    with open("verification.md", "w") as f:
        f.write(build_verification(o, status))
    with open(os.path.join(DATA, "scorecard.json"), "w") as f:
        json.dump({"signals": o["signals"], "pillars": o["pillars"], "averages": o["avgs"],
                   "verdict": o["verdict"], "built_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
                  f, indent=2)
    print("Verdict:", o["verdict"], o["pillars"], o["signals"])


if __name__ == "__main__":
    main()
