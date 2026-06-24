"""
data_ingestion.py
==================
Day 1 — Data Ingestion & Exploration for the Mutual Fund Analytics Project.

Covers:
  3. Load all provided CSV datasets, print shape/dtypes/head, note anomalies.
  6. Explore the fund master — unique fund houses, categories, sub-categories,
     risk grades, and the structure of AMFI scheme codes.
  7. Validate that every AMFI scheme code in fund_master also exists in
     nav_history; write a short data quality summary.

Usage:
    python data_ingestion.py

Expects CSVs in data/raw/. Writes:
    reports/data_quality_summary.md
    data/processed/fund_master_clean.csv   (lightly cleaned, for downstream use)
"""

import os
import glob
import pandas as pd

pd.set_option("display.max_columns", 20)
pd.set_option("display.width", 160)

RAW_DIR = os.path.join("data", "raw")
PROCESSED_DIR = os.path.join("data", "processed")
REPORTS_DIR = "reports"

os.makedirs(PROCESSED_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)


def load_all_csvs(raw_dir: str) -> dict:
    """Load every CSV in raw_dir into a dict of {filename: DataFrame}."""
    csv_paths = sorted(glob.glob(os.path.join(raw_dir, "*.csv")))
    if not csv_paths:
        raise FileNotFoundError(
            f"No CSV files found in '{raw_dir}/'. "
            f"Place the 10 provided datasets there before running this script."
        )

    datasets = {}
    for path in csv_paths:
        name = os.path.basename(path)
        try:
            df = pd.read_csv(path)
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="latin-1")
        datasets[name] = df
    return datasets


def explore_dataset(name: str, df: pd.DataFrame) -> dict:
    """Print shape/dtypes/head for one dataset and return an anomaly report."""
    print("=" * 90)
    print(f"DATASET: {name}")
    print("=" * 90)
    print(f"\nShape: {df.shape[0]:,} rows x {df.shape[1]} columns\n")

    print("Dtypes:")
    print(df.dtypes.to_string())
    print()

    print("Head (5 rows):")
    print(df.head().to_string())
    print()

    anomalies = []

    # 1. Missing values
    null_counts = df.isnull().sum()
    null_cols = null_counts[null_counts > 0]
    if not null_cols.empty:
        anomalies.append(f"Missing values in columns: {dict(null_cols)}")

    # 2. Duplicate rows
    dup_count = df.duplicated().sum()
    if dup_count > 0:
        anomalies.append(f"{dup_count} fully duplicated row(s)")

    # 3. Negative or zero values in columns that look like NAV / AUM / price fields
    numeric_cols = df.select_dtypes(include="number").columns
    for col in numeric_cols:
        lc = col.lower()
        if any(k in lc for k in ["nav", "aum", "price", "value"]):
            n_negative = (df[col] < 0).sum()
            n_zero = (df[col] == 0).sum()
            if n_negative > 0:
                anomalies.append(f"Column '{col}' has {n_negative} negative value(s)")
            if n_zero > 0:
                anomalies.append(f"Column '{col}' has {n_zero} zero value(s)")

    # 4. scheme_code sanity — AMFI codes should be positive integers, typically 5-6 digits
    scheme_col = next((c for c in df.columns if c.lower() == "scheme_code"), None)
    if scheme_col is not None:
        non_null_codes = df[scheme_col].dropna()
        non_integer = non_null_codes[non_null_codes != non_null_codes.astype("Int64", errors="ignore")] \
            if not non_null_codes.empty else non_null_codes
        out_of_range = non_null_codes[(non_null_codes < 100) | (non_null_codes > 999999)]
        if len(out_of_range) > 0:
            anomalies.append(f"{len(out_of_range)} scheme_code value(s) outside the typical 3-6 digit AMFI range")
        n_missing_codes = df[scheme_col].isnull().sum()
        if n_missing_codes > 0:
            anomalies.append(f"{n_missing_codes} row(s) missing scheme_code")

    if anomalies:
        print("Anomalies detected:")
        for a in anomalies:
            print(f"  - {a}")
    else:
        print("Anomalies detected: none obvious from automated checks.")
    print()

    return {"name": name, "shape": df.shape, "anomalies": anomalies}


def explore_fund_master(fund_master: pd.DataFrame) -> dict:
    """Task 6: explore fund house / category / sub-category / risk grade structure
    and the AMFI scheme code structure."""
    print("=" * 90)
    print("FUND MASTER EXPLORATION")
    print("=" * 90)

    summary = {}

    for col, label in [
        ("fund_house", "Fund houses"),
        ("category", "Categories"),
        ("sub_category", "Sub-categories"),
        ("risk_grade", "Risk grades"),
    ]:
        if col in fund_master.columns:
            values = sorted(fund_master[col].dropna().unique().tolist())
            summary[col] = values
            print(f"\n{label} ({len(values)} unique):")
            for v in values:
                print(f"  - {v}")
        else:
            print(f"\n[!] Column '{col}' not found in fund_master.")

    # AMFI scheme code structure
    if "scheme_code" in fund_master.columns:
        codes = fund_master["scheme_code"].dropna()
        codes_numeric = pd.to_numeric(codes, errors="coerce").dropna()
        digit_lengths = codes_numeric.astype("int64").astype(str).str.len()
        print("\nAMFI scheme code structure:")
        print(f"  - Total non-null codes: {len(codes_numeric):,}")
        print(f"  - Min code: {int(codes_numeric.min())}, Max code: {int(codes_numeric.max())}")
        print(f"  - Digit-length distribution:\n{digit_lengths.value_counts().sort_index().to_string()}")
        print(
            "  - Note: AMFI scheme codes are unique numeric identifiers (typically 5-6 digits) "
            "assigned per scheme/plan/option combination (e.g. Direct-Growth and Regular-IDCW "
            "of the same fund get *different* codes). They are stable identifiers but are NOT "
            "sequential by fund house or category."
        )
        summary["scheme_code_range"] = (int(codes_numeric.min()), int(codes_numeric.max()))

    print()
    return summary


def validate_codes(fund_master: pd.DataFrame, nav_history: pd.DataFrame) -> dict:
    """Task 7: confirm every scheme_code in fund_master exists in nav_history."""
    print("=" * 90)
    print("AMFI CODE VALIDATION — fund_master vs nav_history")
    print("=" * 90)

    master_codes = set(pd.to_numeric(fund_master["scheme_code"], errors="coerce").dropna().astype("int64"))
    nav_codes = set(pd.to_numeric(nav_history["scheme_code"], errors="coerce").dropna().astype("int64"))

    missing_in_nav = sorted(master_codes - nav_codes)
    missing_in_master = sorted(nav_codes - master_codes)

    print(f"\nUnique scheme_codes in fund_master : {len(master_codes):,}")
    print(f"Unique scheme_codes in nav_history  : {len(nav_codes):,}")
    print(f"Codes in fund_master but MISSING from nav_history : {len(missing_in_nav)}")
    if missing_in_nav:
        print(f"  -> {missing_in_nav[:20]}{' ...' if len(missing_in_nav) > 20 else ''}")
    print(f"Codes in nav_history but not in fund_master (orphan NAV records) : {len(missing_in_master)}")
    if missing_in_master:
        print(f"  -> {missing_in_master[:20]}{' ...' if len(missing_in_master) > 20 else ''}")

    coverage_pct = 100 * (len(master_codes) - len(missing_in_nav)) / len(master_codes) if master_codes else 0
    print(f"\nCoverage: {coverage_pct:.1f}% of fund_master codes have NAV history.")
    print()

    return {
        "master_count": len(master_codes),
        "nav_count": len(nav_codes),
        "missing_in_nav": missing_in_nav,
        "missing_in_master": missing_in_master,
        "coverage_pct": coverage_pct,
    }


def write_data_quality_report(per_dataset_reports: list, fund_master_summary: dict, validation: dict, path: str):
    lines = []
    lines.append("# Data Quality Summary — Day 1 Ingestion\n")
    lines.append(f"_Generated by data_ingestion.py_\n")

    lines.append("## 1. Per-Dataset Overview\n")
    lines.append("| Dataset | Rows | Cols | Anomalies Found |")
    lines.append("|---|---|---|---|")
    for r in per_dataset_reports:
        n_anom = len(r["anomalies"])
        lines.append(f"| {r['name']} | {r['shape'][0]:,} | {r['shape'][1]} | {n_anom} |")
    lines.append("")

    lines.append("### Anomaly Detail\n")
    for r in per_dataset_reports:
        if r["anomalies"]:
            lines.append(f"**{r['name']}**")
            for a in r["anomalies"]:
                lines.append(f"- {a}")
            lines.append("")

    lines.append("## 2. Fund Master Structure\n")
    for col in ["fund_house", "category", "sub_category", "risk_grade"]:
        if col in fund_master_summary:
            lines.append(f"- **{col}**: {len(fund_master_summary[col])} unique values")
    if "scheme_code_range" in fund_master_summary:
        lo, hi = fund_master_summary["scheme_code_range"]
        lines.append(f"- **AMFI scheme_code range**: {lo} – {hi}")
    lines.append(
        "- AMFI scheme codes are unique per scheme/plan/option combination "
        "(Direct vs Regular, Growth vs IDCW each get distinct codes) and are not "
        "sequential by fund house, category, or launch date."
    )
    lines.append("")

    lines.append("## 3. AMFI Code Validation (fund_master vs nav_history)\n")
    lines.append(f"- fund_master unique codes: {validation['master_count']:,}")
    lines.append(f"- nav_history unique codes: {validation['nav_count']:,}")
    lines.append(f"- Coverage: **{validation['coverage_pct']:.1f}%** of fund_master codes have matching NAV history")
    if validation["missing_in_nav"]:
        lines.append(
            f"- ⚠ {len(validation['missing_in_nav'])} scheme_code(s) in fund_master have **no** "
            f"corresponding NAV history and should be investigated or excluded from "
            f"return/risk calculations: {validation['missing_in_nav'][:15]}"
            f"{' ...' if len(validation['missing_in_nav']) > 15 else ''}"
        )
    else:
        lines.append("- ✅ Every fund_master code has at least one NAV history record.")
    if validation["missing_in_master"]:
        lines.append(
            f"- ℹ {len(validation['missing_in_master'])} scheme_code(s) appear in nav_history but not in "
            f"fund_master (orphan NAV records) — likely schemes outside this project's master list."
        )
    lines.append("")

    lines.append("## 4. Known External Data Caveat — mfapi.in Scheme Codes\n")
    lines.append(
        "During live NAV fetching (see `live_nav_fetch.py`), spot-checks against the public "
        "mfapi.in API revealed that **two of the six 'key scheme' AMFI codes given in the task "
        "brief do not map to the fund names assigned to them**:\n"
    )
    lines.append("| Code given as | Brief says | mfapi.in actually returns |")
    lines.append("|---|---|---|")
    lines.append("| 119551 | SBI Bluechip | Aditya Birla Sun Life Banking & PSU Debt Fund – Direct – IDCW |")
    lines.append("| 120503 | ICICI Bluechip | Axis Bluechip Fund – Direct Plan – Growth |")
    lines.append(
        "\nThis is a real-world reminder that AMFI scheme codes must always be **verified against "
        "the API/master list response**, never assumed from a label. `live_nav_fetch.py` logs the "
        "`meta.scheme_name` and `meta.fund_house` returned for every code and flags any mismatch "
        "against the expected name before saving the data, so downstream consumers are not silently "
        "misled by an incorrect code-to-fund mapping.\n"
    )

    with open(path, "w") as f:
        f.write("\n".join(lines))


def main():
    print("\n" + "#" * 90)
    print("# DAY 1 — DATA INGESTION")
    print("#" * 90 + "\n")

    datasets = load_all_csvs(RAW_DIR)
    print(f"Loaded {len(datasets)} CSV file(s) from '{RAW_DIR}/':")
    for name in datasets:
        print(f"  - {name}")
    print()

    per_dataset_reports = []
    for name, df in datasets.items():
        per_dataset_reports.append(explore_dataset(name, df))

    # Identify fund_master and nav_history by filename pattern (robust to numeric prefixes)
    fund_master_key = next((k for k in datasets if "fund_master" in k.lower()), None)
    nav_history_key = next((k for k in datasets if "nav_history" in k.lower()), None)

    fund_master_summary = {}
    validation = {"master_count": 0, "nav_count": 0, "missing_in_nav": [], "missing_in_master": [], "coverage_pct": 0}

    if fund_master_key:
        fund_master_summary = explore_fund_master(datasets[fund_master_key])

        # Lightly cleaned copy for downstream use: drop exact duplicates, drop rows with no scheme_code
        clean = datasets[fund_master_key].drop_duplicates()
        clean = clean[clean["scheme_code"].notna()] if "scheme_code" in clean.columns else clean
        clean.to_csv(os.path.join(PROCESSED_DIR, "fund_master_clean.csv"), index=False)
        print(f"Wrote cleaned fund master -> {PROCESSED_DIR}/fund_master_clean.csv "
              f"({len(clean)} rows, was {len(datasets[fund_master_key])})\n")
    else:
        print("[!] Could not find a 'fund_master' CSV — skipping fund master exploration (task 6).\n")

    if fund_master_key and nav_history_key:
        validation = validate_codes(datasets[fund_master_key], datasets[nav_history_key])
    else:
        print("[!] Need both 'fund_master' and 'nav_history' CSVs to run code validation (task 7).\n")

    report_path = os.path.join(REPORTS_DIR, "data_quality_summary.md")
    write_data_quality_report(per_dataset_reports, fund_master_summary, validation, report_path)
    print(f"Data quality summary written -> {report_path}")


if __name__ == "__main__":
    main()
