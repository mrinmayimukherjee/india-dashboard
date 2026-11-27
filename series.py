"""One place that defines every series: where it comes from and how to describe it."""

BIS = "https://stats.bis.org/api/v2/data/dataflow/BIS"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv"

SERIES = {
    "inr_usd": {
        "kind": "bis", "label": "INR per USD (daily)",
        "api_url": f"{BIS}/WS_XRU/1.0/D.IN.INR.A?format=csv&startPeriod=2012-01-01",
        "page_url": "https://data.bis.org/topics/XRU/BIS%2CWS_XRU%2C1.0/D.IN.INR.A",
        "source": "BIS bilateral exchange rates (WS_XRU), daily",
        "units": "Indian rupees per 1 US dollar", "freq": "Daily (business days)",
    },
    "reer": {
        "kind": "bis", "label": "Real effective exchange rate, broad",
        "api_url": f"{BIS}/WS_EER/1.0/M.R.B.IN?format=csv&startPeriod=2008-01",
        "page_url": "https://data.bis.org/topics/EER/BIS%2CWS_EER%2C1.0/M.R.B.IN",
        "source": "BIS effective exchange rates (WS_EER), broad basket of 64 economies",
        "units": "Index, 2020 = 100", "freq": "Monthly (average)",
    },
    "reserves": {
        "kind": "fred", "id": "TRESEGINM052N", "label": "Total reserves excluding gold",
        "api_url": f"{FRED}?id=TRESEGINM052N&cosd=2008-01-01",
        "page_url": "https://fred.stlouisfed.org/series/TRESEGINM052N",
        "source": "IMF International Financial Statistics, via FRED (St. Louis Fed)",
        "units": "US dollars, millions (shown as USD bn)", "freq": "Monthly (end of period)",
    },
    "imports": {
        "kind": "fred", "id": "XTIMVA01INM667S", "label": "Goods imports, value",
        "api_url": f"{FRED}?id=XTIMVA01INM667S&cosd=2008-01-01",
        "page_url": "https://fred.stlouisfed.org/series/XTIMVA01INM667S",
        "source": "OECD Main Economic Indicators (international merchandise trade), via FRED",
        "units": "US dollars, monthly level, seasonally adjusted", "freq": "Monthly",
    },
    "cpi_index": {
        "kind": "bis", "label": "Consumer prices, index",
        "api_url": f"{BIS}/WS_LONG_CPI/1.0/M.IN.628?format=csv&startPeriod=2008-01",
        "page_url": "https://data.bis.org/topics/CPI/BIS%2CWS_LONG_CPI%2C1.0/M.IN.628",
        "source": "BIS consumer prices (WS_LONG_CPI, unit 628 = price index level), compiled from MOSPI CPI",
        "units": "Index level (BIS unit 628; base period not stated in the API)", "freq": "Monthly",
    },
    "cpi_yoy_pub": {
        "kind": "bis", "label": "Consumer prices, YoY % (published)",
        "api_url": f"{BIS}/WS_LONG_CPI/1.0/M.IN.771?format=csv&startPeriod=2008-01",
        "page_url": "https://data.bis.org/topics/CPI/BIS%2CWS_LONG_CPI%2C1.0/M.IN.771",
        "source": "BIS consumer prices (WS_LONG_CPI, unit 771 = year-on-year % change)",
        "units": "% change, year on year", "freq": "Monthly",
    },
    "policy_in": {
        "kind": "bis", "label": "RBI policy repo rate",
        "api_url": f"{BIS}/WS_CBPOL/1.0/D.IN?format=csv&startPeriod=2012-01-01",
        "page_url": "https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.IN",
        "source": "BIS central bank policy rates (WS_CBPOL)",
        "units": "% per year", "freq": "Daily",
    },
    "policy_us": {
        "kind": "bis", "label": "US Fed policy rate",
        "api_url": f"{BIS}/WS_CBPOL/1.0/D.US?format=csv&startPeriod=2012-01-01",
        "page_url": "https://data.bis.org/topics/CBPOL/BIS%2CWS_CBPOL%2C1.0/D.US",
        "source": "BIS central bank policy rates (WS_CBPOL); for the US, midpoint of the fed funds target range",
        "units": "% per year", "freq": "Daily",
    },
    "y10_in": {
        "kind": "fred", "id": "INDIRLTLT01STM", "label": "India 10-year government bond yield",
        "api_url": f"{FRED}?id=INDIRLTLT01STM&cosd=2008-01-01",
        "page_url": "https://fred.stlouisfed.org/series/INDIRLTLT01STM",
        "source": "OECD Main Economic Indicators (long-term interest rates), via FRED",
        "units": "% per year", "freq": "Monthly",
    },
    "y10_us": {
        "kind": "fred", "id": "DGS10", "label": "US 10-year Treasury yield",
        "api_url": f"{FRED}?id=DGS10&cosd=2008-01-01",
        "page_url": "https://fred.stlouisfed.org/series/DGS10",
        "source": "Federal Reserve H.15, via FRED",
        "units": "% per year", "freq": "Daily",
    },
    "ca_gdp": {
        "kind": "imf", "indicator": "BCA_NGDPD", "country": "IND", "label": "Current account balance",
        "api_url": "https://www.imf.org/external/datamapper/api/v1/BCA_NGDPD/IND",
        "page_url": "https://www.imf.org/external/datamapper/BCA_NGDPD@WEO/IND",
        "source": "IMF World Economic Outlook (DataMapper API)",
        "units": "% of GDP", "freq": "Annual (IMF uses India's fiscal year, Apr-Mar)",
    },
    "dexinus": {
        "kind": "fred", "id": "DEXINUS", "label": "INR per USD, Fed H.10 (cross-check only)",
        "api_url": f"{FRED}?id=DEXINUS&cosd=2025-01-01",
        "page_url": "https://fred.stlouisfed.org/series/DEXINUS",
        "source": "Federal Reserve H.10 noon buying rates in New York, via FRED",
        "units": "Indian rupees per 1 US dollar", "freq": "Daily",
    },
}
