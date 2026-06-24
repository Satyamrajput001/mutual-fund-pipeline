# Mutual Fund Analytics Pipeline — Day 1

Data ingestion pipeline for an Indian mutual fund analytics project, built around
AMFI scheme master data and live NAV data from [mfapi.in](https://www.mfapi.in).

## ⚠ Read this first

1. **The 10 "provided" CSVs were never actually shared in chat or upload.**
   `data/raw/` currently contains **synthetic mock data** (realistic AMFI-style
   schema, with deliberately injected anomalies — nulls, duplicates, negative
   AUM, missing scheme codes, zero/negative NAVs) so that `data_ingestion.py`
   could be built and tested end-to-end. **Replace these 10 files with your
   real datasets** (keep the same filenames or update `RAW_DIR` glob logic)
   before treating any output as real analysis.

2. **`live_nav_fetch.py` could not be executed from this environment** — the
   sandbox used to build this project has no route to `api.mfapi.in`. The
   script is fully written, tested offline against mocked API responses, and
   verified against 2 of the 6 real endpoints via a separate tool with live
   internet access. **Run it yourself** with `python live_nav_fetch.py` on a
   machine with normal internet access; it needs nothing but `requests`.

3. **Two of the six scheme codes in the original task brief are mismatched
   with their stated fund names** — confirmed against the live mfapi.in API:

   | Code | Brief says | mfapi.in actually returns |
   |---|---|---|
   | 119551 | SBI Bluechip | Aditya Birla Sun Life Banking & PSU Debt Fund – Direct – IDCW |
   | 120503 | ICICI Bluechip | Axis Bluechip Fund – Direct Plan – Growth |

   `live_nav_fetch.py` detects and flags this automatically (see
   `check_name_mismatch()`), so the saved data is always labeled with the
   **true** name from the API, never the assumed one. The other four codes
   (HDFC Top 100 = 125497, Nippon Large Cap = 118632, Axis Bluechip = 119092,
   Kotak Bluechip = 120841) were spot-checked and are correct.

4. **GitHub push was not performed.** This sandbox has no GitHub credentials
   and no general internet access from its command line. A local git repo
   has been initialized and the Day 1 work committed — see "Pushing to
   GitHub" below to finish that step yourself.

## Project structure

```
.
├── data/
│   ├── raw/            # 10 source CSVs + live_nav_*.csv outputs go here
│   └── processed/       # cleaned outputs (e.g. fund_master_clean.csv)
├── notebooks/           # for exploratory analysis (Day 2+)
├── sql/                 # SQL scripts (Day 2+)
├── dashboard/           # dashboard app (later)
├── reports/             # data_quality_summary.md, live_nav_fetch_log.md
├── data_ingestion.py    # Tasks 3, 6, 7
├── live_nav_fetch.py    # Tasks 4, 5
├── requirements.txt
└── README.md
```

## Setup

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Running

```bash
# 1. Put your real 10 CSVs in data/raw/, replacing the mock files.
python data_ingestion.py        # Tasks 3, 6, 7 -> reports/data_quality_summary.md

python live_nav_fetch.py        # Tasks 4, 5    -> data/raw/live_nav_*.csv
                                 #                  reports/live_nav_fetch_log.md
```

## Pushing to GitHub

```bash
git remote add origin <your-repo-url>
git branch -M main
git push -u origin main
```

## Day 1 commit

```
Day 1: Data ingestion complete
```
