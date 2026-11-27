"""Fetch every series from its primary source and save it to data/<key>.csv.

If a source fails, the previous CSV is kept untouched and the series is marked
stale in data/status.json. Every attempt is appended to refresh_log.csv.
"""
import csv
import io
import json
import os
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests

from series import SERIES

DATA_DIR = "data"
STATUS_FILE = os.path.join(DATA_DIR, "status.json")
LOG_FILE = "refresh_log.csv"
UA = {"User-Agent": "Mozilla/5.0 (india-rupee-dashboard; GitHub Actions)"}
TIMEOUT = 60


def get(url, tries=3):
    """GET with up to 3 attempts (waits 5s, then 15s) to ride out brief source outages."""
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=TIMEOUT)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if i == tries - 1:
                raise
            time.sleep(5 if i == 0 else 15)


def parse_bis(text):
    df = pd.read_csv(io.StringIO(text))
    df = df[["TIME_PERIOD", "OBS_VALUE"]].rename(columns={"TIME_PERIOD": "date", "OBS_VALUE": "value"})
    # Monthly periods come as YYYY-MM -> first day of month
    df["date"] = pd.to_datetime(df["date"].astype(str), format="mixed")
    return df


def parse_fred(text, sid):
    df = pd.read_csv(io.StringIO(text))
    datecol = "observation_date" if "observation_date" in df.columns else "DATE"
    df = df[[datecol, sid]].rename(columns={datecol: "date", sid: "value"})
    df["date"] = pd.to_datetime(df["date"])
    return df


def parse_imf(js, indicator, country):
    vals = js["values"][indicator][country]
    df = pd.DataFrame({"date": [f"{y}-01-01" for y in vals], "value": list(vals.values())})
    df["date"] = pd.to_datetime(df["date"])
    return df


def fetch_one(spec):
    kind = spec["kind"]
    if kind == "bis":
        df = parse_bis(get(spec["api_url"]).text)
    elif kind == "fred":
        df = parse_fred(get(spec["api_url"]).text, spec["id"])
    elif kind == "imf":
        df = parse_imf(get(spec["api_url"]).json(), spec["indicator"], spec["country"])
    else:
        raise ValueError(kind)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna().sort_values("date").drop_duplicates("date")
    if df.empty:
        raise ValueError("source returned no observations")
    return df


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    status = {}
    if os.path.exists(STATUS_FILE):
        with open(STATUS_FILE) as f:
            status = json.load(f)
    status.setdefault("series", {})

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    new_log = not os.path.exists(LOG_FILE)
    ok_count = 0
    with open(LOG_FILE, "a", newline="") as logf:
        w = csv.writer(logf)
        if new_log:
            w.writerow(["timestamp_utc", "series", "status", "latest_obs_date", "latest_value", "rows", "message"])
        for key, spec in SERIES.items():
            st = status["series"].setdefault(key, {})
            st["last_attempt_utc"] = now
            path = os.path.join(DATA_DIR, f"{key}.csv")
            try:
                df = fetch_one(spec)
                df.to_csv(path, index=False, date_format="%Y-%m-%d")
                last = df.iloc[-1]
                st.update(status="ok", last_success_utc=now, message="")
                ok_count += 1
                w.writerow([now, key, "ok", last["date"].strftime("%Y-%m-%d"), round(float(last["value"]), 6), len(df), ""])
                print(f"OK    {key:14s} {last['date']:%Y-%m-%d} {last['value']:.4f} ({len(df)} rows)")
            except Exception as e:  # keep last good data
                msg = f"{type(e).__name__}: {e}"[:300]
                st.update(status="stale", message=msg)
                latest, val, rows = "", "", 0
                if os.path.exists(path):
                    old = pd.read_csv(path)
                    if len(old):
                        latest, val, rows = old.iloc[-1]["date"], old.iloc[-1]["value"], len(old)
                w.writerow([now, key, "FAILED (kept last good data)", latest, val, rows, msg])
                print(f"FAIL  {key:14s} {msg}", file=sys.stderr)

    status["last_run_utc"] = now
    if ok_count > 0:
        status["last_successful_refresh_utc"] = now
    with open(STATUS_FILE, "w") as f:
        json.dump(status, f, indent=2)
    print(f"{ok_count}/{len(SERIES)} series refreshed")


if __name__ == "__main__":
    main()
