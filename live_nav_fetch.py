"""
live_nav_fetch.py
==================
Day 1 — Live NAV Fetch from mfapi.in (https://www.mfapi.in)

Covers:
  4. Fetch live NAV for HDFC Top 100 Direct (scheme code 125497), parse the
     JSON response, save as a raw CSV.
  5. Fetch live NAV for 5 additional key schemes:
        SBI Bluechip        -> 119551
        ICICI Bluechip      -> 120503
        Nippon Large Cap    -> 118632
        Axis Bluechip       -> 119092
        Kotak Bluechip      -> 120841

Each scheme's full NAV history (as returned by the API) is parsed into a
tidy CSV with columns: scheme_code, scheme_name, fund_house, date, nav.

IMPORTANT — read before trusting the labels below:
AMFI scheme codes are the *only* reliable identifier. Fund names supplied by
a human (including the ones in this docstring) can be stale or simply wrong.
This script never assumes the code matches the expected name — for every
scheme it fetches, it compares the API's `meta.scheme_name` /
`meta.fund_house` against the `expected_name` given in SCHEMES below, and
prints + logs a warning whenever they don't line up. Treat the API response
as ground truth, not the label in this file.

Usage:
    python live_nav_fetch.py

Output:
    data/raw/live_nav_<scheme_code>.csv   (one file per scheme)
    data/raw/live_nav_combined.csv        (all schemes, tidy/long format)
    reports/live_nav_fetch_log.md         (fetch log + name-mismatch warnings)
"""

import os
import time
import csv
import requests
import pandas as pd

API_BASE = "https://api.mfapi.in/mf"
RAW_DIR = os.path.join("data", "raw")
REPORTS_DIR = "reports"

os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)

# Scheme code -> the name we were told to expect (task brief).
# These are labels for our own bookkeeping ONLY — see warning above.
SCHEMES = {
    125497: "HDFC Top 100 Direct",
    119551: "SBI Bluechip",
    120503: "ICICI Bluechip",
    118632: "Nippon Large Cap",
    119092: "Axis Bluechip",
    120841: "Kotak Bluechip",
}

REQUEST_TIMEOUT = 15
RETRY_COUNT = 3
RETRY_BACKOFF_SEC = 2


def fetch_scheme(scheme_code: int) -> dict:
    """GET https://api.mfapi.in/mf/{scheme_code} with simple retry logic."""
    url = f"{API_BASE}/{scheme_code}"
    last_err = None
    for attempt in range(1, RETRY_COUNT + 1):
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            payload = resp.json()
            if "meta" not in payload or "data" not in payload:
                raise ValueError(f"Unexpected JSON shape from {url}")
            return payload
        except (requests.RequestException, ValueError) as e:
            last_err = e
            print(f"  [retry {attempt}/{RETRY_COUNT}] {scheme_code}: {e}")
            time.sleep(RETRY_BACKOFF_SEC * attempt)
    raise RuntimeError(f"Failed to fetch scheme {scheme_code} after {RETRY_COUNT} attempts: {last_err}")


def parse_to_dataframe(scheme_code: int, payload: dict) -> pd.DataFrame:
    """Parse the mfapi.in JSON payload into a tidy DataFrame."""
    meta = payload["meta"]
    records = payload["data"]

    df = pd.DataFrame(records)  # columns: date, nav  (date as DD-MM-YYYY string)
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df = df.sort_values("date").reset_index(drop=True)

    df.insert(0, "scheme_code", scheme_code)
    df.insert(1, "scheme_name", meta.get("scheme_name"))
    df.insert(2, "fund_house", meta.get("fund_house"))
    df.insert(3, "scheme_category", meta.get("scheme_category"))

    return df


def check_name_mismatch(scheme_code: int, expected_name: str, meta: dict) -> str | None:
    """Return a warning string if the API's actual fund/scheme name looks
    unrelated to what we expected, else None.

    The expected_name's FIRST word is treated as the AMC/fund-house token
    (e.g. 'SBI', 'ICICI', 'Axis', 'Nippon', 'Kotak', 'HDFC'). This is checked
    specifically against the actual fund_house, since generic fund-category
    words like 'Bluechip' or 'Large Cap' are shared across many AMCs and are
    not a reliable signal on their own (e.g. both Axis and Kotak run a
    'Bluechip' fund, so word-overlap alone would miss an Axis/Kotak mixup).
    """
    actual_scheme = (meta.get("scheme_name") or "").lower()
    actual_house = (meta.get("fund_house") or "").lower()

    house_token = expected_name.split()[0].lower()  # e.g. "sbi", "icici", "axis"
    house_match = house_token in actual_house or house_token in actual_scheme

    if not house_match:
        return (
            f"Scheme code {scheme_code} was expected to be '{expected_name}' (AMC: "
            f"'{house_token.upper()}') but mfapi.in returns scheme_name="
            f"'{meta.get('scheme_name')}', fund_house='{meta.get('fund_house')}'. "
            f"The code/name mapping in the task brief appears to be WRONG — "
            f"trust the API response, not the label."
        )
    return None


def main():
    print("\n" + "#" * 90)
    print("# LIVE NAV FETCH — mfapi.in")
    print("#" * 90 + "\n")

    all_frames = []
    log_lines = ["# Live NAV Fetch Log\n"]
    warnings = []

    for scheme_code, expected_name in SCHEMES.items():
        print(f"Fetching scheme {scheme_code} (expected: '{expected_name}') ...")
        try:
            payload = fetch_scheme(scheme_code)
        except RuntimeError as e:
            print(f"  [ERROR] {e}\n")
            log_lines.append(f"- ❌ **{scheme_code}** ({expected_name}): FAILED — {e}")
            continue

        meta = payload["meta"]
        df = parse_to_dataframe(scheme_code, payload)

        out_path = os.path.join(RAW_DIR, f"live_nav_{scheme_code}.csv")
        df.to_csv(out_path, index=False)
        all_frames.append(df)

        print(f"  -> fund_house     : {meta.get('fund_house')}")
        print(f"  -> scheme_name    : {meta.get('scheme_name')}")
        print(f"  -> scheme_category: {meta.get('scheme_category')}")
        print(f"  -> NAV records    : {len(df):,} (latest: {df['date'].max().date()} = {df['nav'].iloc[-1]})")
        print(f"  -> saved to       : {out_path}")

        mismatch = check_name_mismatch(scheme_code, expected_name, meta)
        log_entry = (
            f"- ✅ **{scheme_code}** expected '{expected_name}' -> "
            f"actual: '{meta.get('scheme_name')}' ({meta.get('fund_house')}), "
            f"{len(df):,} NAV records saved to `{out_path}`"
        )
        if mismatch:
            print(f"  [!] WARNING: {mismatch}")
            warnings.append(mismatch)
            log_entry += "  \n  ⚠ **NAME MISMATCH — see warning below**"
        log_lines.append(log_entry)
        print()

        time.sleep(0.3)  # be polite to the free public API

    if all_frames:
        combined = pd.concat(all_frames, ignore_index=True)
        combined_path = os.path.join(RAW_DIR, "live_nav_combined.csv")
        combined.to_csv(combined_path, index=False)
        print(f"Combined dataset written -> {combined_path} ({len(combined):,} rows)\n")
        log_lines.append(f"\nCombined file: `{combined_path}` ({len(combined):,} rows total)\n")

    if warnings:
        log_lines.append("\n## ⚠ Scheme Code / Name Mismatches\n")
        log_lines.append(
            "The following codes were supplied with an incorrect expected fund name. "
            "All data was still fetched and saved correctly under the TRUE name returned "
            "by the API — only the label assumption in the task brief was wrong.\n"
        )
        for w in warnings:
            log_lines.append(f"- {w}")

    log_path = os.path.join(REPORTS_DIR, "live_nav_fetch_log.md")
    with open(log_path, "w") as f:
        f.write("\n".join(log_lines))
    print(f"Fetch log written -> {log_path}")

    if warnings:
        print(f"\n[!] {len(warnings)} scheme name mismatch(es) detected — see {log_path} for details.")


if __name__ == "__main__":
    main()
