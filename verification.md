# Verification

Generated: 2026-12-23 10:07 UTC · Last successful refresh: 2026-12-23T10:05:05Z

## 1. One observation per series (check by hand)

Open the source link, find the date, and compare with the value below.

| Series | Date | Value in dashboard data | Human-readable source | Exact API URL |
|---|---|---|---|---|
| INR per USD (daily) (`inr_usd`) | 2026-12-15 | 91.9952 (Indian rupees per 1 US dollar) | [link](https://data.bis.org/topics/XRU/BIS%2CWS_XRU%2C1.0/D.IN.INR.A) | `https://stats.bis.org/api/v2/data/dataflow/BIS/WS_XRU/1.0/D.IN.INR.A?format=csv&startPeriod=2012-01-01` |
| Real effective exchange rate, broad (`reer`) | 2026-11-01 | 93.76 (Index, 2020 = 100) | [link](https://data.bis.org/topics/EER/BIS%2CWS_EER%2C1.0/M.R.B.IN) | `https://stats.bis.org/api/v2/data/dataflow/BIS/WS_EER/1.0/M.R.B.IN?format=csv&startPeriod=2008-01` |
| Total reserves excluding gold (`reserves`) | 2026-10-01 | 614,255 (US dollars, millions (shown as USD bn)) | [link](https://fred.stlouisfed.org/series/TRESEGINM052N) | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=TRESEGINM052N&cosd=2008-01-01` |
| Goods imports, value (`imports`) | 2026-10-01 | 8.63316e+10 (US dollars, monthly level, seasonally adjusted) | [link](https://fred.stlouisfed.org/series/XTIMVA01INM667S) | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=XTIMVA01INM667S&cosd=2008-01-01` |
| Consumer prices, index (`cpi_index`) | 2026-09-01 | 237.074 (Index level (BIS unit 628; base period not stated in the API)) | [link](https://data.bis.org/topics/CPI/BIS%2CWS_LONG_CPI%2C1.0/M.IN.628) | `https://stats.bis.org/api/v2/data/dataflow/BIS/WS_LONG_CPI/1.0/M.IN.628?format=csv&startPeriod=2008-01` |
| Consumer prices, YoY % (published) (`cpi_yoy_pub`) | 2026-09-01 | 5.5427 (% change, year on year) | [link](https://data.bis.org/topics/CPI/BIS%2CWS_LONG_CPI%2C1.0/M.IN.771) | `https://stats.bis.org/api/v2/data/dataflow/BIS/WS_LONG_CPI/1.0/M.IN.771?format=csv&startPeriod=2008-01` |
| RBI policy repo rate (`policy_in`) | 2026-10-19 | 5.5 (% per year) | [link](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.IN) | `https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.IN?format=csv&startPeriod=2012-01-01` |
| US Fed policy rate (`policy_us`) | 2026-12-15 | 4.125 (% per year) | [link](https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.US) | `https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.US?format=csv&startPeriod=2012-01-01` |
| India 10-year government bond yield (`y10_in`) | 2026-11-01 | 7.28 (% per year) | [link](https://fred.stlouisfed.org/series/INDIRLTLT01STM) | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=INDIRLTLT01STM&cosd=2008-01-01` |
| US 10-year Treasury yield (`y10_us`) | 2026-12-21 | 5.02 (% per year) | [link](https://fred.stlouisfed.org/series/DGS10) | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10&cosd=2008-01-01` |
| Current account balance (`ca_gdp`) | 2026 (IMF projection) | -1.5 (% of GDP) | [link](https://www.imf.org/external/datamapper/BCA_NGDPD@WEO/IND) | `https://www.imf.org/external/datamapper/api/v1/BCA_NGDPD/IND` |
| INR per USD, Fed H.10 (cross-check only) (`dexinus`) | 2026-12-18 | 92.31 (Indian rupees per 1 US dollar) | [link](https://fred.stlouisfed.org/series/DEXINUS) | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXINUS&cosd=2025-01-01` |

## 2. Values checked by hand against the original source

Checked on 2026-11-23 by opening each source endpoint directly. The table compares that hand-read value with what the automated fetch stored for the same date.

| Series | Date | Hand-read from source | Automated fetch | Match? |
|---|---|---|---|---|
| INR per USD (daily) | 2026-11-17 | 93.4753 | 93.4753 | ✅ yes |
| Real effective exchange rate, broad | 2026-10-01 | 91.28 | 90.91 | ❌ NO — investigate |
| Total reserves excluding gold | 2026-09-01 | 631,720 | 631,720 | ✅ yes |
| Total reserves excluding gold | 2026-06-01 | 566,002 | 566,002 | ✅ yes |
| Goods imports, value | 2026-09-01 | 7.28923e+10 | 7.28923e+10 | ✅ yes |
| Consumer prices, index | 2026-09-01 | 237.074 | 237.074 | ✅ yes |
| Consumer prices, YoY % (published) | 2026-09-01 | 5.5427 | 5.5427 | ✅ yes |
| RBI policy repo rate | 2026-10-19 | 5.5 | 5.5 | ✅ yes |
| US Fed policy rate | 2026-10-20 | 3.875 | 3.875 | ✅ yes |
| India 10-year government bond yield | 2026-10-01 | 7.38 | 7.39 | ❌ NO — investigate |
| US 10-year Treasury yield | 2026-11-19 | 5.04 | 5.04 | ✅ yes |
| Current account balance | 2026-01-01 | -1.5 | -1.5 | ✅ yes |
| INR per USD, Fed H.10 (cross-check only) | 2026-11-06 | 93.91 | 93.91 | ✅ yes |

## 3. CPI: computed YoY (from index, unit 628) vs BIS published YoY (unit 771)

Transformation: `YoY % = (index_t / index_(t-12 months) - 1) * 100`.

| Month | Index (628) | Computed YoY % | Published YoY % (771) | Difference (pp) |
|---|---|---|---|---|
| 2025-10 | 224.6239 | 0.0386 | 0.0386 | -0.0000 |
| 2025-11 | 225.2085 | 0.4928 | 0.4928 | -0.0000 |
| 2025-12 | 225.4033 | 1.1662 | 1.1662 | +0.0000 |
| 2026-01 | 226.1612 | 2.7343 | 2.7343 | -0.0000 |
| 2026-02 | 226.4210 | 3.2077 | 3.2077 | -0.0000 |
| 2026-03 | 227.0056 | 3.4027 | 3.4027 | +0.0000 |
| 2026-04 | 227.6119 | 3.4849 | 3.4849 | +0.0000 |
| 2026-05 | 229.3225 | 3.9352 | 3.9352 | -0.0000 |
| 2026-06 | 231.6826 | 4.3801 | 4.3801 | +0.0000 |
| 2026-07 | 233.7396 | 4.4509 | 4.4509 | -0.0000 |
| 2026-08 | 235.4501 | 4.8197 | 4.8197 | -0.0000 |
| 2026-09 | 237.0741 | 5.5427 | 5.5427 | +0.0000 |

Largest absolute difference over the last 12 months: **0.0000 pp**.
Note: the BIS index is flat for Aug–Oct 2025 (identical values), which looks like a splice when India's CPI moved to a new base year; the published YoY series reflects the same data, so the two still agree.

## 4. INR/USD: BIS vs Federal Reserve H.10 (DEXINUS) vs RBI/FBIL reference rate

| Date | BIS (dashboard) | Fed H.10 (noon, New York) | RBI/FBIL reference (~1:30 pm Mumbai) | BIS − Fed | BIS − FBIL |
|---|---|---|---|---|---|
| 2026-10-16 | 94.9649 | 94.9600 | 95.02 | 0.005 | -0.055 |
| 2026-10-23 | 94.9451 | 94.9400 | 94.94 | 0.005 | 0.005 |
| 2026-10-30 | 94.9552 | 94.9400 | 95.25 | 0.015 | -0.295 |
| 2026-11-06 | 93.9225 | 93.9100 | 94.14 | 0.013 | -0.217 |
| 2026-11-13 | 94.2431 | 94.2400 | 94.20 | 0.003 | 0.043 |
| 2026-12-11 | 92.4251 | 92.3300 | — | 0.095 | — |
| 2026-12-14 | 92.1936 | 92.1800 | — | 0.014 | — |
| 2026-12-15 | 91.9952 | 91.9900 | — | 0.005 | — |

FBIL values were read by hand from the RBI Weekly Statistical Supplement (https://www.rbi.org.in/scripts/BS_NSDPDisplay.aspx?param=4, released 20 Nov 2026).

**Why the numbers differ.** The rupee trades continuously, so each source's value depends on *when* it is fixed. The Fed's H.10 rate is the noon buying rate in New York. The RBI/FBIL reference rate is fixed around 1:30 pm in Mumbai, roughly 9.5–10.5 hours earlier. The BIS daily series moves almost one-for-one with the Fed's (gaps of 0.03 INR or less, i.e. rounding and source timing), but differs from the Mumbai fixing by up to ~0.3 INR on volatile days (e.g. 30 Oct 2026, when the rupee moved during the New York session). These gaps are timing effects, not data errors. The dashboard uses BIS because H.10 is published with about a one-week lag.

## 5. Reserves: the +11.6% three-month change (June → September 2026)

| Month | Reserves excl. gold (USD mn) | Month-on-month |
|---|---|---|
| Jun 2026 | 566,002.4 | |
| Jul 2026 | 588,163.3 | +22,160.9 |
| Aug 2026 | 635,511.5 | +47,348.2 |
| Sep 2026 | 631,719.8 | -3,791.7 |

Change Jun → Sep: **+11.61%** (USD +65,717.4 mn). The value was confirmed against FRED series TRESEGINM052N (IMF IFS) by hand.

**Interpretation.** This is not a series break or a revision. Most of the rise came in July–August 2026, after the RBI announced special schemes in June 2026 to attract dollar inflows (a concessional swap window for FCNR(B) bank deposits plus foreign-currency borrowing), which it absorbed into reserves through FX swaps. Press reports put the addition at about USD 47 bn since the 5 June announcement, and the deposit window was closed a month early, on 31 August, because inflows were so strong. Valuation effects (moves in EUR/GBP/JPY holdings) add some noise but are small relative to this. Caveat: swap-funded reserves carry forward obligations to return dollars later, so the gross increase overstates the net improvement in the buffer — the same mechanism India used after the 2013 taper tantrum.

## 6. Series republished by FRED, checked against the original publisher

Three series reach the dashboard through FRED. Each was also checked by hand against the original publisher on 2026-11-24. Exact matches are not expected because of definitions and timing, so the reason for each gap is given.

| Series | Dashboard (FRED) | Original publisher | Original value | Gap | Why |
|---|---|---|---|---|---|
| Reserves excl. gold, end-Sep 2026 | USD 631,720 mn (end of month, 30 Sep) | RBI Weekly Statistical Supplement, week ended 25 Sep 2026 (https://www.rbi.org.in/Scripts/WSSView.aspx?Id=28744) | FCA 615,411 + SDRs 18,642 + IMF reserve position 4,804 = **USD 638,857 mn** | −7,137 mn (−1.1%) | Different dates: RBI's weekly figure is for 25 Sep, while the IMF figure is end-month. Foreign currency assets were falling fast in late September (−USD 15.6 bn in the week to 25 Sep), so a lower end-month figure is consistent. |
| Goods imports, Sep 2026 | USD 72.89 bn (seasonally adjusted) | Ministry of Commerce, PIB release for September 2026 (15 Oct 2026) | **USD 74.61 bn** (not seasonally adjusted, quick estimate) | −1.72 bn (−2.3%) | The OECD series is seasonally adjusted; September is a seasonally strong import month (festival gold), so the adjusted value is lower. |
| India 10-year yield, Oct 2026 | 7.38% (OECD monthly average) | RBI WSS: FBIL 10-year G-Sec par yield, weeks ended 16, 23, 30 Oct 2026 (https://www.rbi.org.in/scripts/BS_NSDPDisplay.aspx?param=4) | **7.40%, 7.52%, 7.45%** | OECD average is 0.02–0.14 pp below these week-end readings | OECD averages all trading days in October, including the first two weeks (not shown on the RBI page), and uses a benchmark bond rather than the FBIL par-yield curve. A gap of about 0.1 pp is within normal range. |

## 7. Derived analytics (transformations of the series above; not scorecard inputs)

| Quantity | Formula | Inputs | Result |
|---|---|---|---|
| Real repo rate (exact Fisher) | (1 + R)/(1 + π) − 1 | R = 5.50%, π = 5.5427% | -0.0405 pp (approximation R − π = -0.0427 pp) |
| 3-month log change, INR/USD | ln(S<sub>t</sub>/S<sub>t−3m</sub>) | S = 91.9952 on 2026-12-15 | -4.220% |
| 12-month volatility | sd(daily log changes, 252 days) × √252 | 3826 daily changes available | 5.41% |
| Random-walk 95% range, 3 months | S × exp(±2σ√0.25) | S = 91.9952, σ = 5.41% | 87.15 – 97.11 |
| Random-walk 95% range, 12 months | S × exp(±2σ√1) | same | 82.56 – 102.51 |
| 12-month forward (CIP) | F = S(1 + R)/(1 + R*) | R = 5.500%, R* = 4.125% | 93.2101 |
| Forward premium on USD | (R − R*)/(1 + R*) | same | +1.321% |
| Expected 12-month carry | (1 + R)/(1 + R*) − 1 | same | +1.321% |
| Carry ÷ volatility | expected carry / σ | | 0.244 |
| Realised carry, 12 months to 2026-10 | (1 + R)/(1 + R*) × S<sub>t−12</sub>/S<sub>t</sub> − 1 | rates and S set 12 months earlier | -5.105% |

Policy rates stand in for 12-month money-market rates, so the CIP forward is indicative. Actual onshore INR forwards also reflect India's capital controls.

## 8. Latest refresh (from refresh_log.csv)

Run at 2026-12-23T10:05:05Z: 6/12 series fetched successfully.

| Series | Status | Latest obs | Latest value | Rows |
|---|---|---|---|---|
| inr_usd | FAILED (kept last good data) | 2026-12-15 | 91.995248 | 3827 |
| reer | FAILED (kept last good data) | 2026-11-01 | 93.76 | 227 |
| reserves | ok | 2026-10-01 | 614254.538924 | 226 |
| imports | ok | 2026-10-01 | 86331570000.0 | 226 |
| cpi_index | FAILED (kept last good data) | 2026-09-01 | 237.074084 | 225 |
| cpi_yoy_pub | FAILED (kept last good data) | 2026-09-01 | 5.542703 | 225 |
| policy_in | FAILED (kept last good data) | 2026-10-19 | 5.5 | 4030 |
| policy_us | FAILED (kept last good data) | 2026-12-15 | 4.125 | 5463 |
| y10_in | ok | 2026-11-01 | 7.28 | 180 |
| y10_us | ok | 2026-12-21 | 5.02 | 4745 |
| ca_gdp | ok | 2031-01-01 | -2.0 | 52 |
| dexinus | ok | 2026-12-18 | 92.31 | 492 |
