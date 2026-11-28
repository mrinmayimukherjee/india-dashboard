"""Build site/index.html (Plotly dashboard + scorecard) and verification.md from data/."""
import html
import json
import os
from datetime import datetime, timezone

import numpy as np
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
C_IN, C_US, C_3 = "#2563eb", "#ea580c", "#0d9488"
INK, INK2, MUTED, GRID, AXIS = "#0f172a", "#475569", "#94a3b8", "#eef2f7", "#cbd5e1"
STATUS = {"green": "#16a34a", "amber": "#f59e0b", "red": "#dc2626"}
TINT = {"green": ("#dcfce7", "#166534", "#bbf7d0"), "amber": ("#fef3c7", "#92400e", "#fde68a"), "red": ("#fee2e2", "#991b1b", "#fecaca")}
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

    # 6 Real repo rate, exact Fisher equation: 1 + R = (1 + r)(1 + pi)  =>  r = (1 + R)/(1 + pi) - 1
    def fisher(R_, pi_):
        return ((1 + R_ / 100) / (1 + pi_ / 100) - 1) * 100
    pin, pus = S["policy_in"], S["policy_us"]
    pin_m = pin.resample("MS").last()
    real_m = fisher(pin_m, cpi).dropna()
    out["real_m"] = real_m
    out["real_repo"] = dict(value=fisher(pin.iloc[-1], cpi.iloc[-1]), approx=pin.iloc[-1] - cpi.iloc[-1], repo=pin.iloc[-1], repo_date=pin.index[-1],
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

    # ---- Course analytics (transformations of existing series; not scorecard inputs)
    # A. Volatility of daily log changes, annualised (sqrt(252)); random-walk 95% range = S * exp(+/- 2 sigma sqrt(T))
    lr = np.log(fx).diff().dropna()
    vol3 = lr.rolling(63).std() * np.sqrt(252) * 100
    vol12 = lr.rolling(252).std() * np.sqrt(252) * 100
    sig = vol12.iloc[-1] / 100
    s0, d0 = fx.iloc[-1], fx.index[-1]
    cone_d = [d0 + pd.DateOffset(months=m) for m in range(13)]
    cone_T = [m / 12 for m in range(13)]
    cone_hi = [s0 * np.exp(2 * sig * np.sqrt(T)) for T in cone_T]
    cone_lo = [s0 * np.exp(-2 * sig * np.sqrt(T)) for T in cone_T]
    base3 = at_or_before(fx, d0 - pd.DateOffset(months=3))
    out["vol"] = dict(vol3=vol3, vol12=vol12, v3=vol3.iloc[-1], v12=vol12.iloc[-1], lr_n=len(lr),
                      cone=(cone_d, cone_lo, cone_hi), s0=s0, d0=d0,
                      r3=(cone_lo[3], cone_hi[3]), r12=(cone_lo[12], cone_hi[12]),
                      log3=np.log(s0 / base3) * 100, avg_v12=vol12[vol12.index >= START].mean())

    # B. Covered interest parity and carry (policy rates as proxies for 12-month money-market rates)
    Rin, Rus = pin.iloc[-1] / 100, pus.iloc[-1] / 100
    fwd_prem = (Rin - Rus) / (1 + Rus) * 100            # (F - S)/S = (R - R*)/(1 + R*)
    F12 = s0 * (1 + Rin) / (1 + Rus)                     # F = S (1 + R)/(1 + R*)
    exp_carry = ((1 + Rin) / (1 + Rus) - 1) * 100        # expected 12m return, long INR / short USD, random walk
    pin_mm, pus_mm = pin.resample("MS").last(), pus.resample("MS").last()
    fx_m = fx.resample("MS").last()
    exp_m = (((1 + pin_mm / 100) / (1 + pus_mm / 100)) - 1) * 100
    # realised over the 12 months ending t: interest gap locked in at t-12, minus INR depreciation S(t-12)->S(t)
    real_carry = (((1 + pin_mm.shift(12) / 100) / (1 + pus_mm.shift(12) / 100)) * fx_m.shift(12) / fx_m - 1) * 100
    rc = real_carry[real_carry.index >= START].dropna()
    em = exp_m[exp_m.index >= START].dropna()
    out["carry"] = dict(exp_m=exp_m, real_m=real_carry, fwd_prem=fwd_prem, F12=F12, exp=exp_carry,
                        ratio=exp_carry / vol12.iloc[-1], last_real=rc.iloc[-1], last_real_date=rc.index[-1],
                        avg_real=rc.mean(), avg_exp=em.mean(), Rin=Rin * 100, Rus=Rus * 100,
                        hit=(rc > 0).mean() * 100)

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
def base_layout(fig, ytitle, height=270):
    fig.update_layout(
        height=height, margin=dict(l=46, r=12, t=26, b=30), autosize=True,
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        font=dict(family="Inter, system-ui, -apple-system, Segoe UI, sans-serif", size=11, color=INK2),
        hovermode="x unified", showlegend=True,
        legend=dict(orientation="h", y=1.0, x=0, yanchor="bottom", font=dict(size=11, color=INK2), bgcolor="rgba(0,0,0,0)"),
        xaxis=dict(showgrid=False, linecolor=AXIS, tickcolor=AXIS, ticks="outside"),
        yaxis=dict(title=dict(text=ytitle, font=dict(size=11, color=MUTED)), gridcolor=GRID, zerolinecolor=AXIS),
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
    cd, lo, hi = o["vol"]["cone"]
    f.add_trace(go.Scatter(x=cd, y=lo, mode="lines", line=dict(color=C_IN, width=1, dash="dot"),
                           name="Random-walk 95% range", showlegend=False, hovertemplate="low %{y:.2f}"))
    f.add_trace(go.Scatter(x=cd, y=hi, mode="lines", line=dict(color=C_IN, width=1, dash="dot"), fill="tonexty",
                           fillcolor="rgba(37,99,235,0.12)", name="Random-walk 95% range, next 12 months",
                           hovertemplate="high %{y:.2f}"))
    figs["inr_usd"] = base_layout(f, "INR per USD (↑ = weaker rupee)")

    f = go.Figure()
    em, rm = since(o["carry"]["exp_m"].dropna()), since(o["carry"]["real_m"].dropna())
    f.add_trace(line(em.index, em.values, "Expected (interest gap, random walk)", C_IN, hover="%{y:.2f}%"))
    f.add_trace(line(rm.index, rm.values, "Realised over past 12 months", C_3, hover="%{y:.2f}%"))
    f.add_hline(y=0, line=dict(color=AXIS, width=1))
    figs["carry"] = base_layout(f, "% return over 12 months")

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
                    annotation_text=lab, annotation_position="top right",
                    annotation_font=dict(size=11, color=MUTED))
    figs["import_cover"] = base_layout(f, "Months of goods imports")
    figs["import_cover"].update_layout(showlegend=False)

    f = go.Figure()
    cpi, pub = since(o["cpi"]), since(S["cpi_yoy_pub"])
    f.add_hrect(y0=2, y1=6, fillcolor="#e0f2fe", opacity=0.6, line_width=0,
                annotation_text="RBI band 2–6%", annotation_position="top left",
                annotation_font=dict(size=11, color=MUTED))
    f.add_hline(y=4, line=dict(color=MUTED, width=1, dash="dot"))
    f.add_trace(line(cpi.index, cpi.values, "Computed from index (used in scorecard)", C_IN, hover="%{y:.2f}%"))
    f.add_trace(line(pub.index, pub.values, "BIS published YoY (cross-check)", C_US, dash="dot", width=1.5,
                     hover="%{y:.2f}%"))
    figs["cpi"] = base_layout(f, "% year on year")

    f = go.Figure()
    pin, pus, rr = since(S["policy_in"]), since(S["policy_us"]), since(o["real_m"])
    f.add_trace(go.Scatter(x=pin.index, y=pin.values, name="RBI repo", mode="lines",
                           line=dict(color=C_IN, width=2, shape="hv"), hovertemplate="%{y:.2f}%"))
    f.add_trace(go.Scatter(x=pus.index, y=pus.values, name="US Fed", mode="lines",
                           line=dict(color=C_US, width=2, shape="hv"), hovertemplate="%{y:.3f}%"))
    f.add_trace(line(rr.index, rr.values, "India real repo", C_3, hover="%{y:.2f}%"))
    f.add_hline(y=1.4, line=dict(color=MUTED, width=1, dash="dot"),
                annotation_text="Neutral ≥1.4%",
                annotation_position="top right", annotation_font=dict(size=11, color=MUTED))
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
    f.add_trace(go.Bar(x=proj.index.year, y=proj.values, name="IMF projection", marker_color="#bfdbfe",
                       marker_pattern_shape="/", marker_pattern_fgcolor=C_IN,
                       hovertemplate="%{x} (projection): %{y:.1f}% of GDP"))
    f.add_hline(y=-2.5, line=dict(color=MUTED, width=1, dash="dot"),
                annotation_text="−2.5% threshold", annotation_position="bottom right",
                annotation_font=dict(size=11, color=MUTED))
    base_layout(f, "% of GDP")
    f.update_layout(bargap=0.25, hovermode="closest", xaxis=dict(rangeselector=None, type="linear", tick0=2006, dtick=2, tickformat="d"))
    figs["ca"] = f
    # End-of-line value labels on each chart's headline series
    ends = {"inr_usd": (0, "{:.2f}"), "reer": (0, "{:.1f}"), "reserves": (0, "${:.0f}bn"), "import_cover": (0, "{:.1f} mo"),
            "cpi": (0, "{:.2f}%"), "policy": (2, "{:+.2f}"), "yields": (2, "{:.2f}"), "carry": (0, "{:+.2f}%")}
    for key, (idx, fmt) in ends.items():
        t = figs[key].data[idx]
        pts = [(x, y) for x, y in zip(list(t.x), list(t.y)) if y is not None and np.isfinite(y)]
        if not pts:
            continue
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        col = t.line.color
        figs[key].add_trace(go.Scatter(x=[xs[-1]], y=[ys[-1]], mode="markers+text", text=[fmt.format(ys[-1])],
                                       textposition="top left", textfont=dict(size=11, color=col, family="Inter"),
                                       marker=dict(size=8, color=col, line=dict(color="#fff", width=2)),
                                       showlegend=False, hoverinfo="skip"))
    return figs


# ---------------------------------------------------------------- html
def esc(x):
    return html.escape(str(x))


def badge(status, text=None, size=""):
    text = text or STATUS_WORD[status]
    bg, fg, _ = TINT[status]
    return (f'<span class="badge {size}" style="background:{bg};color:{fg}">'
            f'<span class="bi" aria-hidden="true" style="color:{STATUS[status]}">{ICON[status]}</span>{esc(text)}</span>')


def src_link(key, short=None):
    s = SERIES[key]
    return (f'<a href="{esc(s["page_url"])}" target="_blank" rel="noopener">{esc(short or s["source"])}</a>'
            f' (<a href="{esc(s["api_url"])}" target="_blank" rel="noopener">API</a>)')


def latest_txt(key, value_fmt, transform=lambda v: v):
    s = load(key)
    sp = SERIES[key]
    return f"{fmt_date(s.index[-1], sp['freq'])}: <b>{value_fmt.format(transform(s.iloc[-1]))}</b>"


def sparkline(s, color, n=36, w=132, h=34):
    """Tiny inline SVG trend of the last n points."""
    s = s.dropna().tail(n)
    if len(s) < 2:
        return ""
    lo, hi = float(s.min()), float(s.max())
    rng = (hi - lo) or 1.0
    xs = [i * (w - 4) / (len(s) - 1) + 2 for i in range(len(s))]
    ys = [h - 3 - (float(v) - lo) / rng * (h - 6) for v in s.values]
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    gid = "g" + color.strip("#")
    area = f"{xs[0]:.1f},{h} " + pts + f" {xs[-1]:.1f},{h}"
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" width="{w}" height="{h}" aria-hidden="true">'
            f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{color}" stop-opacity=".22"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient></defs>'
            f'<polygon points="{area}" fill="url(#{gid})"/>'
            f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linejoin="round"/>'
            f'<circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="2.6" fill="{color}"/></svg>')


def chart_card(num, pillar, title, takeaway, kpi, kpi_sub, fig, meta, status_info, signal=None, ts=True, note=None):
    stale = ""
    if status_info.get("status") == "stale":
        stale = (f'<div class="stale">⚠ Stale: latest fetch failed; showing last good data '
                 f'(fetched {esc(status_info.get("last_success_utc", "never"))}).</div>')
    chip_keys = ("Units", "Frequency", "Source", "Latest obs.")
    chips = "".join(f'<span class="chip"><span class="ck">{esc(k)}</span>{v}</span>' for k, v in meta if k in chip_keys)
    rows = "".join(f"<dt>{esc(k)}</dt><dd>{v}</dd>"
                   for k, v in meta if k not in chip_keys)
    note_html = f'<p class="note">{note}</p>' if note else ""
    plot = fig.to_html(full_html=False, include_plotlyjs=False, default_width="100%",
                       config={"displayModeBar": False, "responsive": True})
    return f"""
<article class="panel chart {'ts' if ts else ''}" id="chart{num}" data-pillar="{esc(pillar)}">
  <div class="ph">
    <div class="ph-l">
      <div class="ph-title"><span class="cnum">{num}</span>{esc(title)}</div>
      <div class="ph-sub">{esc(takeaway)}</div>
    </div>
    <div class="ph-r"><div class="ph-kpi">{esc(kpi)}</div><div class="ph-kpisub">{esc(kpi_sub)}</div>{badge(signal[0], signal[1], "sm") if signal else '<span class="ctx">context · not scored</span>'}</div>
  </div>
  {stale}
  <div class="plot">{plot}</div>
  <div class="chips">{chips}</div>
  <details class="more"><summary>Method, conventions &amp; notes</summary><dl class="meta">{rows}</dl>{note_html}</details>
</article>"""


def build_html(o, figs, status):
    S, sig, pil = o["S"], o["signals"], o["pillars"]
    st = status.get("series", {})
    refreshed = status.get("last_successful_refresh_utc", "")
    try:
        refreshed_h = pd.Timestamp(refreshed).strftime("%d %b %Y · %H:%M UTC")
    except Exception:
        refreshed_h = refreshed or "n/a"
    i3, rg, sg = o["inr_3m"], o["reer_gap"], o["spread_gap"]
    r3, ic, ca = o["reserves_3m"], o["import_cover"], o["ca_gdp"]
    cp, rr = o["cpi_yoy"], o["real_repo"]
    V, K = o["vol"], o["carry"]
    W = sc.PILLAR_WORDS

    def word(key, pillar):
        return W[pillar][sig[key]] if pillar == "Policy room" else STATUS_WORD[sig[key]]

    def is_stale(*keys):
        return any(st.get(k, {}).get("status") == "stale" for k in keys)

    def stat(*keys):
        for k in keys:
            if st.get(k, {}).get("status") == "stale":
                return st[k]
        return st.get(keys[0], {})

    ca_txt = (f"deficit of {abs(ca['value']):.1f}% of GDP" if ca["value"] < 0 else f"surplus of {ca['value']:.1f}% of GDP")

    # ---------- KPI tiles = the scorecard
    tiles = {
        "inr_3m": ("Pressure", "INR/USD · 3-month change", f"{i3['value']:+.1f}%",
                   f"{i3['level']:.2f} on {fmt_date(i3['date'], 'Daily')} · + = weaker rupee",
                   f"rise < {i3['p75']:+.1f}% (P75 since 2013)", S["inr_usd"].resample("W").last(), 1, ("inr_usd",)),
        "reer_gap": ("Pressure", "REER vs 5-yr average", f"{rg['value']:+.1f}%",
                     f"{rg['level']:.1f} vs {rg['avg']:.1f} · {fmt_date(rg['date'], 'Monthly')}",
                     "within ±5%", S["reer"], 2, ("reer",)),
        "spread_gap": ("Pressure", "10Y spread vs 5-yr average", f"{sg['value']:+.2f} pp",
                       f"spread {sg['spread']:.2f} pp vs {sg['avg']:.2f} · {fmt_date(sg['date'], 'Monthly')}",
                       "≥ average − 0.5 pp", o["spread"], 3, ("y10_in", "y10_us")),
        "reserves_3m": ("Buffers", "Reserves · 3-month change", f"{r3['value']:+.1f}%",
                        f"${r3['level']:.0f} bn · {fmt_date(r3['date'], 'Monthly')}",
                        "≥ 0%", o["res_bn"], 4, ("reserves",)),
        "import_cover": ("Buffers", "Import cover", f"{ic['value']:.1f} mo",
                         f"goods only, excl. gold · {fmt_date(ic['date'], 'Monthly')}",
                         "≥ 6 months", o["cover"], 5, ("reserves", "imports")),
        "ca_gdp": ("Buffers", "Current account", f"{ca['value']:+.1f}%",
                   f"% of GDP · {ca['date'].year}{' (IMF proj.)' if ca['projection'] else ''}",
                   "deficit ≤ 2.5% of GDP", S["ca_gdp"][S["ca_gdp"].index.year <= ca["date"].year], 6, ("ca_gdp",)),
        "cpi_yoy": ("Policy room", "CPI inflation", f"{cp['value']:.2f}%",
                    f"year on year · {fmt_date(cp['date'], 'Monthly')}",
                    "2.0% to < 5.0%", o["cpi"], 7, ("cpi_index",)),
        "real_repo": ("Policy room", "Real repo rate", f"{rr['value']:+.2f} pp",
                      f"(1+repo {rr['repo']:.2f}%)/(1+CPI {rr['cpi']:.2f}%) − 1",
                      "≥ 1.4 pp (RBI neutral)", o["real_m"], 8, ("policy_in", "cpi_index")),
    }
    tile_html = []
    for k, (p, name, val, sub, green, series, cnum, keys) in tiles.items():
        stl = '<span class="stale-tag">stale</span>' if is_stale(*keys) else ""
        tile_html.append(f"""
<a class="tile" href="#chart{cnum}" data-pillar="{esc(p)}" style="--sig:{STATUS[sig[k]]}">
  <div class="t-top"><span class="t-name">{esc(name)}</span>{stl}{badge(sig[k], word(k, p), "sm")}</div>
  <div class="t-mid"><span class="t-val">{esc(val)}</span>{sparkline(series, STATUS[sig[k]])}</div>
  <div class="t-sub">{esc(sub)}</div>
  <div class="t-green">Green when <b>{esc(green)}</b></div>
</a>""")

    # ---------- pillar summary tiles
    ptext = {
        "Pressure": (f"Rupee {abs(i3['value']):.1f}% {'stronger' if i3['value'] < 0 else 'weaker'} in 3 months, "
                     f"but {abs(rg['value']):.0f}% {'below' if rg['value'] < 0 else 'above'} its 5-yr real average; "
                     f"yield premium over US {'thinner' if sg['value'] < 0 else 'wider'} than usual. "
                     f"Volatility {V['v12']:.1f}% (avg {V['avg_v12']:.1f}%); expected carry {K['exp']:+.1f}%."),
        "Buffers": (f"${r3['level']:.0f} bn reserves = {ic['value']:.1f} months of goods imports; "
                    f"IMF sees a current-account {ca_txt} in {ca['date'].year}."),
        "Policy room": (f"CPI {cp['value']:.2f}% vs repo {rr['repo']:.2f}%: real rate {rr['value']:+.2f} pp, "
                        f"{'below' if rr['value'] < 1.4 else 'at or above'} the RBI's 1.4–1.9% neutral range."),
    }
    pq = {"Pressure": "Rupee pressure", "Buffers": "External buffers", "Policy room": "Policy room"}
    def gauge(avg, status):
        pos = max(0.0, min(avg / 2, 1.0)) * 100
        return (f'<div class="gauge"><span class="gz g1"></span><span class="gz g2"></span><span class="gz g3"></span>'
                f'<span class="gm" style="left:{pos:.1f}%;border-color:{STATUS[status]}"></span></div>'
                f'<div class="gl"><span>0</span><span>score {avg:.2f} / 2</span><span>2</span></div>')
    stat_rows = {k: v for k, v in tiles.items()}
    pill_html = "".join(f"""
<div class="htile">
  <div class="ht-q">{esc(pq[p])}</div>
  <div class="ht-word" style="color:{TINT[pil[p]][2]}">{ICON[pil[p]]} {esc(W[p][pil[p]].capitalize())}</div>
  {gauge(o['avgs'][p], pil[p])}
  <ul class="ht-list">{''.join(f'<li><span class="dot" style="background:{STATUS[sig[k]]}"></span><span class="hn">{esc(stat_rows[k][1])}</span><b>{esc(stat_rows[k][2])}</b></li>' for k in sc.PILLARS[p])}</ul>
</div>""" for p in sc.PILLARS)

    vt = {"STABLE": "No serious warning signs", "WATCH": "Some warning signs: monitor closely",
          "VULNERABLE": "Multiple serious warning signs"}[o["verdict"]]
    vcol = TINT[o["vcolor"]][1]

    # ---------- charts
    def meta(key, transform, extra=None, value_fmt="{:.2f}", tf=lambda v: v, short=None):
        sp = SERIES[key]
        return ([("Units", esc(sp["units"])), ("Frequency", esc(sp["freq"])), ("Source", src_link(key, short)),
                 ("Latest obs.", latest_txt(key, value_fmt, tf)), ("Transformation", transform)] + (extra or []))

    c = [
        chart_card(1, "Pressure", "Rupee vs US dollar (INR per USD)",
            f"{abs(i3['value']):.1f}% {'stronger' if i3['value'] < 0 else 'weaker'} than 3 months ago · volatility "
            f"{V['v12']:.1f}% ({'normal' if abs(V['v12'] - V['avg_v12']) < 1.5 else ('elevated' if V['v12'] > V['avg_v12'] else 'low')}; "
            f"avg {V['avg_v12']:.1f}%) · likely range in 12 months {V['r12'][0]:.0f}–{V['r12'][1]:.0f}",
            f"{i3['level']:.2f}", fmt_date(i3["date"], "Daily"), figs["inr_usd"],
            meta("inr_usd", f"None for the line. Scorecard: % change vs 3 months earlier ({i3['value']:+.2f}%; "
                            f"log change {V['log3']:+.2f}%). Shaded cone = random-walk 95% range: "
                            f"S × exp(±2σ√T), σ = 12-month volatility ({V['v12']:.1f}%), centred on today's rate.",
                 [("Quotation", "<b>INR per 1 USD; a rise = rupee depreciation.</b> Tracks the Fed's NY rate within ~0.03 INR; "
                                "RBI/FBIL Mumbai fixing can differ by ~0.3 INR (see verification.md).")]),
            stat("inr_usd"), (sig["inr_3m"], STATUS_WORD[sig["inr_3m"]])),
        chart_card(2, "Pressure", "Real effective exchange rate (broad)",
            f"{abs(rg['value']):.1f}% {'below' if rg['value'] < 0 else 'above'} its 5-year average",
            f"{rg['level']:.1f}", fmt_date(rg["date"], "Monthly"), figs["reer"],
            meta("reer", "None. Dotted = trailing 60-month average.", short="BIS effective exchange rates (64 economies)",
                 extra=[("Quotation", "<b>Index; a rise = rupee appreciation</b> (opposite to chart 1). Inflation-adjusted.")]),
            stat("reer"), (sig["reer_gap"], STATUS_WORD[sig["reer_gap"]])),
        chart_card(3, "Pressure", "10-year yields: India vs US",
            f"Spread {sg['spread']:.2f} pp, {abs(sg['value']):.2f} pp {'below' if sg['value'] < 0 else 'above'} 5-yr avg",
            f"{sg['spread']:.2f} pp", fmt_date(sg["date"], "Monthly"), figs["yields"],
            [("Units", "% per year; spread in pp"), ("Frequency", "Monthly (US daily averaged)"),
             ("Source", f"{src_link('y10_in', 'OECD via FRED')} · {src_link('y10_us', 'Fed H.15 via FRED')}"),
             ("Latest obs.", f"India {latest_txt('y10_in', '{:.2f}%')} · US {latest_txt('y10_us', '{:.2f}%')}"),
             ("Transformation", "US daily yields averaged by month; spread = India − US.")],
            stat("y10_in", "y10_us"), (sig["spread_gap"], STATUS_WORD[sig["spread_gap"]])),
        chart_card("3b", "Pressure", "Carry trade: long rupee, short dollar",
            f"Expected 12-month carry {K['exp']:+.2f}% vs realised {K['last_real']:+.2f}% "
            f"over the 12 months to {fmt_date(K['last_real_date'], 'Monthly')}",
            f"{K['exp']:+.2f}%", "expected, next 12 months", figs["carry"],
            [("Units", "% return over 12 months for a USD investor"), ("Frequency", "Monthly"),
             ("Source", f"Computed from {src_link('policy_in', 'BIS policy rates')} and chart 1"),
             ("Latest obs.", f"Expected <b>{K['exp']:+.2f}%</b> · realised <b>{K['last_real']:+.2f}%</b> "
                             f"({fmt_date(K['last_real_date'], 'Monthly')}) · carry ÷ volatility <b>{K['ratio']:.2f}</b>"),
             ("Transformation", "Expected (random walk, so no expected depreciation) = (1 + R<sub>INR</sub>)/(1 + R<sub>USD</sub>) − 1. "
                                "Realised over 12 months = (1 + R<sub>INR</sub>)/(1 + R<sub>USD</sub>) × S<sub>t−12</sub>/S<sub>t</sub> − 1, "
                                "using rates set 12 months earlier. Policy rates proxy 12-month money-market rates. "
                                f"Since 2013: average expected {K['avg_exp']:+.2f}%, average realised {K['avg_real']:+.2f}%; "
                                f"realised was positive in {K['hit']:.0f}% of months."),
             ("CIP check", f"Covered interest parity implies a 12-month forward of <b>{K['F12']:.2f}</b> INR/USD "
                           f"(forward premium on the dollar {K['fwd_prem']:+.2f}% = (R − R*)/(1 + R*)). Hedging the carry with that "
                           "forward removes the gain, which is why the carry trade is an unhedged bet that UIP fails.")],
            stat("policy_in", "policy_us")),
        chart_card(4, "Buffers", "FX reserves, excluding gold",
            f"{'Up' if r3['value'] >= 0 else 'Down'} {abs(r3['value']):.1f}% in 3 months",
            f"${r3['level']:.0f} bn", fmt_date(r3["date"], "Monthly"), figs["reserves"],
            meta("reserves", "USD mn ÷ 1,000 = USD bn.", value_fmt="${:,.1f} bn", tf=lambda v: v / 1000,
                 short="IMF IFS via FRED"),
            stat("reserves"), (sig["reserves_3m"], STATUS_WORD[sig["reserves_3m"]]),
            note="Includes valuation effects. The Jun–Sep 2026 jump mainly reflects the RBI's June 2026 swap-funded inflow schemes, "
                 "which carry forward obligations, so gross reserves overstate the net buffer."),
        chart_card(5, "Buffers", "Import cover (goods imports only, reserves excl. gold; understates the RBI's published figure)",
            f"Reserves pay for {ic['value']:.1f} months of goods imports",
            f"{ic['value']:.1f} mo", fmt_date(ic["date"], "Monthly"), figs["import_cover"],
            [("Units", "Months"), ("Frequency", "Monthly"),
             ("Source", f"Chart 4 ÷ {src_link('imports', 'OECD goods imports via FRED')}"),
             ("Latest obs.", f"{fmt_date(ic['date'], 'Monthly')}: <b>{ic['value']:.1f} months</b> "
                             f"(imports {latest_txt('imports', '${:,.1f} bn', lambda v: v / 1e9)})"),
             ("Transformation", "Reserves ÷ 3-month average of monthly goods imports.")],
            stat("reserves", "imports"), (sig["import_cover"], STATUS_WORD[sig["import_cover"]])),
        chart_card(6, "Buffers", "Current account balance",
            f"IMF projects a {ca_txt} in {ca['date'].year}",
            f"{ca['value']:+.1f}%", f"of GDP · {ca['date'].year}", figs["ca"],
            [("Units", "% of GDP"), ("Frequency", "Annual (India fiscal year, Apr–Mar)"),
             ("Source", src_link("ca_gdp", "IMF World Economic Outlook")),
             ("Latest obs.", f"{ca['date'].year}{' (IMF projection)' if ca['projection'] else ''}: <b>{ca['value']:+.1f}%</b> "
                             f"(used in scorecard); series runs to {S['ca_gdp'].index[-1].year}"),
             ("Transformation", f"None. <b>{o['ca_year']}+ are IMF projections</b> (hatched).")],
            stat("ca_gdp"), (sig["ca_gdp"], STATUS_WORD[sig["ca_gdp"]]), ts=False),
        chart_card(7, "Policy room", "CPI inflation",
            f"{'Inside' if 2 <= cp['value'] <= 6 else 'Outside'} the RBI's 2–6% band (target 4%)",
            f"{cp['value']:.2f}%", fmt_date(cp["date"], "Monthly"), figs["cpi"],
            meta("cpi_index", "<b>YoY % = (index ÷ index 12 months earlier − 1) × 100</b> from BIS unit 628; "
                              "dotted = BIS published YoY (unit 771) as a cross-check.",
                 short="BIS consumer prices (from MOSPI)",
                 extra=[("Published YoY", latest_txt("cpi_yoy_pub", "{:.2f}%"))]),
            stat("cpi_index"), (sig["cpi_yoy"], W["Policy room"][sig["cpi_yoy"]])),
        chart_card(8, "Policy room", "Policy rates and India's real repo rate",
            f"Latest {rr['value']:+.2f} pp ({fmt_date(rr['repo_date'], 'Monthly')} repo vs {fmt_date(rr['cpi_date'], 'Monthly')} CPI); "
            f"line ends {o['real_m'].iloc[-1]:+.2f} ({fmt_date(o['real_m'].index[-1], 'Monthly')} repo). RBI neutral 1.4–1.9%",
            f"{rr['value']:+.2f} pp", "real repo", figs["policy"],
            [("Units", "% per year"), ("Frequency", "Daily (policy rates); monthly (real rate)"),
             ("Source", f"{src_link('policy_in', 'BIS policy rates: RBI')} · {src_link('policy_us', 'BIS: Fed (target midpoint)')}"),
             ("Latest obs.", f"RBI {latest_txt('policy_in', '{:.2f}%')} · US {latest_txt('policy_us', '{:.3f}%')}"),
             ("Transformation", f"<b>Exact Fisher equation</b>: real repo = (1 + repo)/(1 + CPI YoY) − 1, month-end repo vs chart 7 "
                                f"({rr['value']:+.2f} pp; the approximation repo − CPI gives {rr['approx']:+.2f} pp). "
                                f"Repo − US rate: {o['policy_diff']['value']:+.2f} pp.")],
            stat("policy_in", "cpi_index"), (sig["real_repo"], W["Policy room"][sig["real_repo"]])),
    ]

    def marker(p):
        return 'data-pillar="' + p + '"'
    gtitle = {"Pressure": "Is the rupee under pressure?", "Buffers": "Are the external buffers big enough?",
              "Policy room": "Does the RBI have room to act?"}
    groups = "".join(
        f'<section class="pgroup" data-pillar="{esc(p)}"><div class="gh"><h3>{esc(gtitle[p])}</h3>'
        f'{badge(pil[p], W[p][pil[p]].capitalize(), "sm")}</div>'
        f'<div class="grid">{"".join(x for x in c if marker(p) in x)}</div></section>'
        for p in sc.PILLARS)
    rules = "".join(f"<li><b>{esc(t)}</b> — {esc(r)}. <i>Basis: {esc(b)}.</i></li>" for t, r, b in sc.RULES.values())
    repo = esc(os.environ.get("GITHUB_REPOSITORY", ""))

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>India Rupee Monitor — macro dashboard</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js" charset="utf-8"></script>
<style>
:root{{--ink:#0f172a;--ink2:#334155;--muted:#64748b;--line:#e2e8f0;--panel:#ffffff;--plane:#f1f5f9;--soft:#f8fafc;
  --navy:#0b1b36;--navy2:#132b52;--accent:#2563eb;
  --g:#16a34a;--g-bg:#dcfce7;--g-fg:#166534;--a:#f59e0b;--a-bg:#fef3c7;--a-fg:#92400e;--r:#dc2626;--r-bg:#fee2e2;--r-fg:#991b1b}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--plane);color:var(--ink);font:14px/1.5 Inter,system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}}
a{{color:var(--accent);text-decoration:none}} a:hover{{text-decoration:underline}}
.topbar{{position:sticky;top:0;z-index:10;background:linear-gradient(90deg,var(--navy),var(--navy2));color:#fff;box-shadow:0 1px 0 rgba(255,255,255,.06),0 4px 16px rgba(11,27,54,.18)}}
.tb-in{{max-width:1360px;margin:0 auto;padding:12px 20px;display:flex;align-items:center;gap:18px;flex-wrap:wrap}}
.brand{{font-weight:800;font-size:17px;letter-spacing:.01em;display:flex;align-items:center;gap:10px}}
.logo{{width:26px;height:26px;border-radius:7px;background:linear-gradient(135deg,#60a5fa,#2563eb);display:grid;place-items:center;font-size:15px;font-weight:900}}
.brand span{{color:#94a3b8;font-weight:500;font-size:13px}}
.tb-r{{margin-left:auto;display:flex;align-items:center;gap:16px;font-size:12.5px;color:#cbd5e1}}
.tb-r b{{color:#fff;font-weight:600}}
.vpill{{display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:999px;font-weight:800;font-size:12.5px;letter-spacing:.05em}}
.wrap{{max-width:1360px;margin:0 auto;padding:20px 20px 44px}}
.question{{font-size:15px;color:var(--ink2);margin:0 0 16px}} .question b{{color:var(--ink)}}
.badge{{display:inline-flex;align-items:center;gap:5px;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap;line-height:1.6}}
.badge.sm{{font-size:11px;padding:1px 8px}}
.badge .bi{{font-size:9px}}
/* row 1 */
.row1{{display:grid;grid-template-columns:1.1fr 1fr 1fr 1fr;gap:14px}}
.vtile,.ptile{{border-radius:14px;padding:16px 18px;position:relative;overflow:hidden;box-shadow:0 1px 2px rgba(15,23,42,.04)}}
.vtile{{background:var(--vbg);border:1px solid var(--vbd)}}
.v-lab{{font-size:11px;font-weight:700;color:var(--vfg);opacity:.8;text-transform:uppercase;letter-spacing:.08em}}
.v-big{{font-size:30px;font-weight:900;color:var(--vfg);line-height:1.15;margin:4px 0 6px;letter-spacing:.02em}}
.v-txt{{font-size:13px;color:var(--vfg)}}
.counts{{display:flex;gap:6px;margin-top:10px}}
.ptile{{background:var(--panel);border:1px solid var(--line)}}
.ptile::before{{content:"";position:absolute;left:0;top:0;right:0;height:3px;background:var(--sig)}}
.pt-head{{display:flex;justify-content:space-between;align-items:center;gap:8px}}
.pt-name{{font-size:11px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}}
.ptile p{{margin:10px 0 8px;font-size:13px;color:var(--ink2)}}
.pt-avg{{font-size:11.5px;color:var(--muted)}}
/* sections */
.sec{{display:flex;align-items:baseline;justify-content:space-between;margin:26px 0 12px;gap:12px;flex-wrap:wrap}}
.sec h2{{font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);margin:0}}
.sec .hint{{font-size:12px;color:var(--muted)}}
/* KPI tiles */
.tiles{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}}
.tile{{display:block;color:inherit;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px 16px;
  position:relative;overflow:hidden;box-shadow:0 1px 2px rgba(15,23,42,.04);transition:box-shadow .15s,transform .15s,border-color .15s}}
.tile::before{{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--sig)}}
.tile:hover{{text-decoration:none;box-shadow:0 8px 24px rgba(15,23,42,.08);transform:translateY(-2px);border-color:#cbd5e1}}
.t-top{{display:flex;align-items:center;gap:6px}} .t-name{{flex:1;font-size:12.5px;font-weight:600;color:var(--ink2)}}
.t-mid{{display:flex;align-items:flex-end;justify-content:space-between;gap:8px;margin:8px 0 2px}}
.t-val{{font-size:27px;font-weight:800;font-variant-numeric:tabular-nums;line-height:1.1;letter-spacing:-.01em}}
.spark{{flex:none}}
.t-sub{{font-size:11.5px;color:var(--muted)}}
.t-green{{font-size:11.5px;color:var(--muted);margin-top:8px;padding-top:8px;border-top:1px solid var(--line)}}
.t-green b{{color:var(--ink2);font-weight:600}}
.stale-tag{{font-size:10px;background:var(--a-bg);color:var(--a-fg);border-radius:5px;padding:0 6px;font-weight:700}}
/* toolbar */
.toolbar{{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin:26px 0 12px;
  position:sticky;top:51px;z-index:5;background:rgba(241,245,249,.92);backdrop-filter:blur(6px);padding:8px 0}}
.seg{{display:inline-flex;background:#fff;border:1px solid var(--line);border-radius:10px;padding:3px;gap:2px;box-shadow:0 1px 2px rgba(15,23,42,.04)}}
.seg button{{border:0;background:transparent;padding:6px 13px;border-radius:7px;font:inherit;font-size:13px;font-weight:600;color:var(--ink2);cursor:pointer}}
.seg button:hover{{background:var(--soft)}}
.seg button.on{{background:var(--navy);color:#fff}}
.seg-l{{font-size:12px;color:var(--muted);margin-right:8px}}
/* chart grid */
.grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px 18px;min-width:0;box-shadow:0 1px 2px rgba(15,23,42,.04)}}
.ph{{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}}
.ph-l{{min-width:0}}
.ph-title{{font-size:14px;font-weight:700;color:var(--ink)}}
.cnum{{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:6px;background:#e0e7ff;color:#3730a3;font-size:11px;font-weight:800;margin-right:8px;vertical-align:1px}}
.ph-sub{{font-size:12.5px;color:var(--muted);margin-top:2px}}
.ph-r{{text-align:right;flex:none}}
.ph-kpi{{font-size:22px;font-weight:800;line-height:1.1;font-variant-numeric:tabular-nums;letter-spacing:-.01em}}
.ph-kpisub{{font-size:11px;color:var(--muted);margin-bottom:4px}}
.ctx{{font-size:10.5px;color:#3730a3;background:#e0e7ff;border-radius:999px;padding:1px 8px;font-weight:600}}

.plot{{min-width:0;margin-top:6px}}
dl.meta{{display:grid;grid-template-columns:104px 1fr;gap:3px 10px;margin:10px 0 0;padding:10px 12px;background:var(--soft);border-radius:10px;font-size:11.5px;line-height:1.45}}
dl.meta dt{{color:var(--muted);font-weight:600}} dl.meta dd{{margin:0;color:var(--ink2)}}
.note{{font-size:11.5px;color:#1e3a8a;background:#eff6ff;border:1px solid #dbeafe;padding:7px 10px;border-radius:10px;margin:8px 0 0}}
.stale{{background:var(--a-bg);color:var(--a-fg);padding:6px 10px;border-radius:8px;font-size:12px;margin:6px 0}}
.hidden{{display:none}}
/* hero */
.topbar{{box-shadow:none}}
.hero{{background:radial-gradient(1200px 400px at 80% -10%,#1e3a8a 0%,transparent 60%),linear-gradient(180deg,var(--navy2),var(--navy));color:#fff}}
.hero-in{{max-width:1360px;margin:0 auto;padding:22px 20px 24px;display:grid;grid-template-columns:minmax(240px,.8fr) 2.4fr;gap:24px;align-items:center}}
.h-kicker{{font-size:11px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:#93c5fd}}
.hero h1{{font-size:25px;line-height:1.25;margin:8px 0 16px;font-weight:800;letter-spacing:-.01em}}
.h-verdict{{display:flex;align-items:center;gap:12px;flex-wrap:wrap}}
.hv-pill{{font-size:28px;font-weight:900;letter-spacing:.05em;padding:8px 20px;border-radius:14px;display:inline-block;margin-top:8px}}
.hv-txt{{font-size:14px;color:#cbd5e1}}
.h-asof{{font-size:12px;color:#94a3b8;margin-top:14px;line-height:1.5}}
.h-counts{{display:flex;gap:14px;margin-top:14px;font-size:13px;color:#e2e8f0;flex-wrap:wrap}}
.h-counts i{{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}}
.h-of{{color:#94a3b8}}
.h-right{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}}
.htile{{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);border-radius:14px;padding:14px 16px;backdrop-filter:blur(4px)}}
.ht-q{{font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#94a3b8}}
.ht-word{{font-size:19px;font-weight:800;margin:4px 0 10px}}
.gauge{{position:relative;display:flex;height:8px;border-radius:999px;overflow:visible;gap:2px}}
.gz{{display:block;height:100%}} .g1{{width:25%;background:#16a34a;border-radius:999px 0 0 999px}} .g2{{width:25%;background:#f59e0b}} .g3{{width:50%;background:#dc2626;border-radius:0 999px 999px 0}}
.gauge .gz{{opacity:.55}}
.gm{{position:absolute;top:50%;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;background:#fff;border:3px solid;box-shadow:0 2px 6px rgba(0,0,0,.35)}}
.gl{{display:flex;justify-content:space-between;font-size:10.5px;color:#94a3b8;margin-top:6px}}
.ht-list{{list-style:none;margin:10px 0 0;padding:10px 0 0;border-top:1px solid rgba(255,255,255,.12)}}
.ht-list li{{display:flex;align-items:center;gap:8px;font-size:12.5px;padding:2px 0;color:#cbd5e1}}
.ht-list .hn{{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}} .ht-list b{{color:#fff;font-variant-numeric:tabular-nums}}
.dot{{display:inline-block;width:8px;height:8px;border-radius:50%;flex:none}}
/* chart chips + details */
.chips{{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}}
.chip{{display:inline-block;font-size:11.5px;background:var(--soft);border:1px solid var(--line);border-radius:999px;padding:3px 10px;color:var(--ink2);max-width:100%}}
.chip .ck{{color:var(--muted);font-weight:600;margin-right:6px}}
details.more{{margin-top:8px}}
details.more summary{{font-size:12px;font-weight:600;color:var(--accent);cursor:pointer;list-style:none}}
details.more summary::before{{content:"▸ ";}} details.more[open] summary::before{{content:"▾ ";}}
details.more summary::-webkit-details-marker{{display:none}}
.pgroup{{margin-bottom:22px}}
.grid > .panel:last-child:nth-child(odd){{grid-column:1 / -1}}
.gh{{display:flex;align-items:center;gap:10px;margin:6px 0 10px}} .gh h3{{margin:0;font-size:16px;font-weight:800;color:var(--ink)}}
/* method */
.method{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}
.method .panel h4{{margin:0 0 6px;font-size:13px;color:var(--ink)}} .method .panel{{font-size:12.5px;color:var(--ink2)}}
.step{{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:50%;background:var(--navy);color:#fff;font-size:11px;margin-right:6px}}
details.panel{{margin-top:14px}} summary{{cursor:pointer;font-weight:700;font-size:13px;color:var(--accent)}}
.rules{{font-size:12.5px;color:var(--ink2);padding-left:18px}} .rules li{{margin-bottom:6px}}
.foot{{font-size:12px;color:var(--muted);margin-top:16px}}
@media (max-width:1100px){{.hero-in{{grid-template-columns:1fr}} .row1{{grid-template-columns:1fr 1fr}} .tiles{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media (max-width:760px){{.h-right,.row1,.tiles,.grid,.method{{grid-template-columns:1fr}} .toolbar{{position:static}}}}
@media print{{.hero{{background:var(--navy)}} .topbar,.toolbar{{position:static}} .toolbar{{display:none}} body{{background:#fff}} .panel,.tile,.ptile,.vtile{{break-inside:avoid;box-shadow:none}} .hidden{{display:block}}
  *{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
</style></head><body>
<header class="topbar"><div class="tb-in">
  <div class="brand"><span class="logo">₹</span>India Rupee Monitor<span>macro dashboard</span></div>
  <div class="tb-r">
    <span>Last successful refresh: <b>{esc(refreshed_h)}</b></span>
    <span>Auto-refresh: daily 03:17 UTC</span>
  </div>
</div></header>

<section class="hero"><div class="hero-in">
  <div class="h-left">
    <div class="h-kicker">Overall status</div>
    <div class="h-verdict">
      <span class="hv-pill" style="background:{TINT[o['vcolor']][0]};color:{TINT[o['vcolor']][1]}">{ICON[o['vcolor']]} {esc(o['verdict'])}</span>
    </div>
    <div class="h-counts">
      <span><i style="background:{STATUS['green']}"></i>{sum(1 for s in sig.values() if s == 'green')} green</span>
      <span><i style="background:{STATUS['amber']}"></i>{sum(1 for s in sig.values() if s == 'amber')} amber</span>
      <span><i style="background:{STATUS['red']}"></i>{sum(1 for s in sig.values() if s == 'red')} red</span>
      <span class="h-of">across 8 indicators</span>
    </div>
    <div class="h-asof">Latest data: FX {fmt_date(i3['date'], 'Daily')} · rates {fmt_date(rr['repo_date'], 'Daily')} · CPI {fmt_date(cp['date'], 'Monthly')} · reserves {fmt_date(r3['date'], 'Monthly')}</div>
  </div>
  <div class="h-right">{pill_html}</div>
</div></section>

<div class="wrap">

<div class="sec"><h2>Key indicators</h2><span class="hint">Click a tile for its chart</span></div>
<div class="tiles">{''.join(tile_html)}</div>

<div class="toolbar">
  <div class="seg" id="tabs" role="tablist">
    <button class="on" data-f="all">All charts</button><button data-f="Pressure">Pressure</button><button data-f="Buffers">Buffers</button><button data-f="Policy room">Policy room</button>
  </div>
  <div><span class="seg-l">Time range</span><div class="seg" id="range">
    <button data-y="1">1Y</button><button data-y="3">3Y</button><button data-y="5">5Y</button><button class="on" data-y="0">Since 2013</button>
  </div></div>
</div>
<div id="charts">{groups}</div>

<div class="sec" id="footnote"><h2>Methodology</h2><span class="hint">Lower bounds inclusive, upper bounds exclusive</span></div>
<div class="method">
  <div class="panel"><h4><span class="step">1</span>Rate each indicator</h4>Green / Amber / Red against a published benchmark or India's own history (thresholds on each tile). CPI of exactly 6.0% is Amber (inside the RBI band).</div>
  <div class="panel"><h4><span class="step">2</span>Score each pillar</h4>Green 0, Amber 1, Red 2 points, averaged. Avg &lt; 0.5 Green · 0.5–1.0 inclusive Amber · &gt; 1.0 Red. Policy room: room to ease / limited room / <b>constrained</b> (not crisis).</div>
  <div class="panel"><h4><span class="step">3</span>Overall verdict</h4><b>VULNERABLE</b> if Pressure and Buffers both Red, or 3+ indicators Red. <b>STABLE</b> if no Red and ≤ 2 Amber. Otherwise <b>WATCH</b>.</div>
</div>
<details class="panel">
  <summary>Full thresholds, benchmarks, caveats and sample period</summary>
  <ol class="rules">{rules}</ol>
  <p class="rules" style="padding:0"><b>Caveats.</b> (1) CPI and the real repo rate both use the same inflation reading, so inflation is <b>weighted twice</b> in Policy room.
  (2) Real repo uses past inflation; the RBI uses projected inflation. (3) Rupee-change, REER, yield-gap and reserves-change thresholds use India's own history, not an official benchmark.
  (4) Import cover uses goods imports only and reserves excl. gold, so it understates the RBI's published figure. (5) Reserves include valuation effects and 2026 swap-funded inflows.
  (6) Current-account values from {o['ca_year']} are IMF projections.</p>
  <p class="rules" style="padding:0"><b>Sample period.</b> Charts start January 2013 (current account: 2005, projections to 2031), covering the 2013 taper tantrum, the 2016 shift to inflation targeting, the 2022 Fed hikes and the 2026 reserve build-up.</p>
</details>
<p class="foot">Primary sources only: BIS, IMF, OECD, Federal Reserve (FRED only where it republishes them). Benchmarks: IMF reserve adequacy; RBI WP 16/2012 (sustainable CAD); RBI Bulletin Jul 2024 (neutral rate); RBI Act (4% ± 2%).
Data checks: <a href="https://github.com/{repo}/blob/main/verification.md">verification.md</a> · run log: <a href="https://github.com/{repo}/blob/main/refresh_log.csv">refresh_log.csv</a>.</p>
</div>

<script>
(function(){{
  const plots = () => Array.from(document.querySelectorAll('#charts .pgroup:not(.hidden) .js-plotly-plot'));
  const resizeAll = () => plots().forEach(p => Plotly.Plots.resize(p));
  // pillar filter
  document.querySelectorAll('#tabs button').forEach(b => b.onclick = () => {{
    document.querySelectorAll('#tabs button').forEach(x => x.classList.toggle('on', x === b));
    const f = b.dataset.f;
    document.querySelectorAll('#charts .pgroup').forEach(p => p.classList.toggle('hidden', f !== 'all' && p.dataset.pillar !== f));
    setTimeout(resizeAll, 30);
  }});
  // global time range (time-series charts only); y-axis rescales to the visible window
  function applyRange(years){{
    document.querySelectorAll('#charts .panel.ts .js-plotly-plot').forEach(gd => {{
      let xmax = null;
      (gd._fullData || gd.data).forEach(t => {{ const xs = Array.from(t.x || []); const l = xs[xs.length - 1]; if (l && (!xmax || new Date(l) > xmax)) xmax = new Date(l); }});
      if (!years) {{ Plotly.relayout(gd, {{'xaxis.autorange': true, 'yaxis.autorange': true}}); return; }}
      const xmin = new Date(xmax); xmin.setFullYear(xmin.getFullYear() - years);
      let lo = Infinity, hi = -Infinity;
      (gd._fullData || gd.data).forEach(t => {{ const ys = Array.from(t.y || []); Array.from(t.x || []).forEach((x, i) => {{ const d = new Date(x), y = ys[i];
        if (d >= xmin && d <= xmax && y != null && isFinite(y)) {{ lo = Math.min(lo, y); hi = Math.max(hi, y); }} }}); }});
      (gd.layout.shapes || []).forEach(s => {{ if (s.yref === 'y' && s.y0 === s.y1) {{ lo = Math.min(lo, s.y0); hi = Math.max(hi, s.y0); }} }});
      const pad = (hi - lo) * 0.08 || 0.5;
      Plotly.relayout(gd, {{'xaxis.range': [xmin.toISOString().slice(0,10), xmax.toISOString().slice(0,10)], 'yaxis.range': [lo - pad, hi + pad]}});
    }});
  }}
  document.querySelectorAll('#range button').forEach(b => b.onclick = () => {{
    document.querySelectorAll('#range button').forEach(x => x.classList.toggle('on', x === b));
    applyRange(+b.dataset.y);
  }});
  window.addEventListener('load', () => setTimeout(resizeAll, 50));
  window.addEventListener('beforeprint', () => {{ document.querySelectorAll('details').forEach(d => d.open = true);
    document.querySelectorAll('#charts .pgroup').forEach(p => p.classList.remove('hidden')); }});
}})();
</script>
</body></html>"""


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

    # Derived course analytics: show inputs so each number can be recomputed by hand
    V, K = o["vol"], o["carry"]
    lines += ["", "## 7. Derived analytics (transformations of the series above; not scorecard inputs)", "",
              "| Quantity | Formula | Inputs | Result |", "|---|---|---|---|",
              f"| Real repo rate (exact Fisher) | (1 + R)/(1 + π) − 1 | R = {o['real_repo']['repo']:.2f}%, π = {o['real_repo']['cpi']:.4f}% | "
              f"{o['real_repo']['value']:+.4f} pp (approximation R − π = {o['real_repo']['approx']:+.4f} pp) |",
              f"| 3-month log change, INR/USD | ln(S<sub>t</sub>/S<sub>t−3m</sub>) | S = {V['s0']:.4f} on {V['d0']:%Y-%m-%d} | {V['log3']:+.3f}% |",
              f"| 12-month volatility | sd(daily log changes, 252 days) × √252 | {V['lr_n']} daily changes available | {V['v12']:.2f}% |",
              f"| Random-walk 95% range, 3 months | S × exp(±2σ√0.25) | S = {V['s0']:.4f}, σ = {V['v12']:.2f}% | {V['r3'][0]:.2f} – {V['r3'][1]:.2f} |",
              f"| Random-walk 95% range, 12 months | S × exp(±2σ√1) | same | {V['r12'][0]:.2f} – {V['r12'][1]:.2f} |",
              f"| 12-month forward (CIP) | F = S(1 + R)/(1 + R*) | R = {K['Rin']:.3f}%, R* = {K['Rus']:.3f}% | {K['F12']:.4f} |",
              f"| Forward premium on USD | (R − R*)/(1 + R*) | same | {K['fwd_prem']:+.3f}% |",
              f"| Expected 12-month carry | (1 + R)/(1 + R*) − 1 | same | {K['exp']:+.3f}% |",
              f"| Carry ÷ volatility | expected carry / σ | | {K['ratio']:.3f} |",
              f"| Realised carry, 12 months to {K['last_real_date']:%Y-%m} | (1 + R)/(1 + R*) × S<sub>t−12</sub>/S<sub>t</sub> − 1 | rates and S set 12 months earlier | {K['last_real']:+.3f}% |",
              "", "Policy rates stand in for 12-month money-market rates, so the CIP forward is indicative. Actual onshore INR forwards "
              "also reflect India's capital controls."]

    # Refresh evidence
    if os.path.exists("refresh_log.csv"):
        log = pd.read_csv("refresh_log.csv")
        last_ts = log["timestamp_utc"].iloc[-1]
        tail = log[log["timestamp_utc"] == last_ts]
        lines += ["", "## 8. Latest refresh (from refresh_log.csv)", "",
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
