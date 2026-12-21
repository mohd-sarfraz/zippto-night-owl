"""
Step 1 of the pipeline: clean the raw Zippto orders.

Run from the project root:   python src/data_cleaning.py

Input : data/raw/*.csv          (never modified)
Output: data/clean/orders_clean.parquet   (cleaned rows, all statuses)
        reports/cleaning_log.csv          (before/after counts per issue)
"""
from pathlib import Path
import numpy as np
import pandas as pd

RAW = Path("data/raw")
CLEAN = Path("data/clean")
REPORTS = Path("reports")
CLEAN.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

LAUNCH = pd.Timestamp("2026-09-28 00:00:00")   # IST
DATA_START = pd.Timestamp("2026-08-03")         # week 1 starts here

# 13 raw spellings -> 4 real cities (after strip + lowercase)
CITY_MAP = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}

log = []  # every cleaning step is recorded here


def record(issue, rows_affected, detection, fix, before, after):
    log.append({"issue": issue, "rows_affected": rows_affected,
                "how_detected": detection, "how_fixed": fix,
                "rows_before": before, "rows_after": after})


def main():
    df = pd.read_csv(RAW / "orders.csv")
    n_raw = len(df)
    print(f"Raw rows: {n_raw:,}")

    # ---- 1. Timestamps: UTC rows end with 'Z' (all from legacy_pos) ----
    is_utc = df["created_at"].str.endswith("Z")
    assert (is_utc == (df["source_system"] == "legacy_pos")).all()
    ts = pd.to_datetime(df["created_at"].str.replace("T", " ").str.replace("Z", ""))
    df["created_ts_ist"] = ts + pd.to_timedelta(is_utc * 330, unit="m")
    record("Mixed UTC and IST timestamps", int(is_utc.sum()),
           "created_at ends with 'Z' only for source_system = legacy_pos",
           "Added 5h30m to UTC rows so every timestamp is IST",
           n_raw, n_raw)

    # ---- 2. City spellings ----
    stripped = df["city"].str.strip()
    n_ws = int((df["city"] != stripped).sum())
    n_noncanon = int((~df["city"].isin(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])).sum())
    df["city_clean"] = stripped.str.lower().map(CITY_MAP)
    assert df["city_clean"].notna().all(), "unmapped city spelling found"
    record("City spelling variants", n_noncanon,
           f"{df['city'].nunique()} distinct spellings for 4 cities ({n_ws:,} rows also had trailing spaces)",
           "strip + lowercase + mapping dictionary", n_raw, n_raw)

    # ---- 3. Duplicate order rows (same order_id) ----
    dup_mask = df.duplicated(subset="order_id", keep="first")
    n_dup = int(dup_mask.sum())
    n_exact = int(df.duplicated(keep="first").sum())
    df = df[~dup_mask].copy()
    record("Duplicate order rows", n_dup,
           f"order_id appears twice ({n_exact:,} exact copies; the rest differ only in city spelling or timestamp format)",
           "Kept first row per order_id", n_raw, len(df))

    # ---- 4. Test orders ----
    n_before = len(df)
    test_mask = df["is_test"]
    n_test_after_dedup = int(test_mask.sum())
    df = df[~test_mask].copy()
    record("Test orders", n_test_after_dedup,
           "is_test = True / customer C_TEST_QA / order_id starts with 'T'",
           "Removed (counted after de-duplication)", n_before, len(df))

    # ---- 5. Refund rows: negative gmv, order_id ends with '-R' ----
    is_refund = df["status"] == "REFUNDED"
    assert (is_refund == df["order_id"].str.endswith("-R")).all()
    assert (df.loc[is_refund, "gmv"] < 0).all() and (df.loc[~is_refund, "gmv"] > 0).all()
    df["base_order_id"] = df["order_id"].str.replace("-R", "", regex=False)
    # A refund happens 6h after the order, so it must take the night/day
    # label of the ORIGINAL order, not of its own (later) timestamp.
    base_ts = df.loc[~is_refund].set_index("order_id")["created_ts_ist"]
    df["effective_ts_ist"] = df["created_ts_ist"].where(
        ~is_refund, df["base_order_id"].map(base_ts))
    assert df["effective_ts_ist"].notna().all(), "refund without a base order"
    record("Refunds stored as negative rows", int(is_refund.sum()),
           "status = REFUNDED, gmv < 0, order_id ends with '-R'",
           "Kept as separate rows (not counted as orders); linked to base order; night/day taken from base order",
           len(df), len(df))

    # ---- 6. Cancelled orders ----
    n_cancel = int((df["status"] == "CANCELLED").sum())
    record("Cancelled orders", n_cancel, "status = CANCELLED",
           "Kept in table, excluded from delivered-order analysis", len(df), len(df))

    # ---- 7. Derived columns (all from the corrected IST time) ----
    eff = df["effective_ts_ist"]
    df["order_date"] = eff.dt.normalize()
    df["hour"] = eff.dt.hour
    df["is_night"] = df["hour"] < 4
    df["is_post_launch"] = eff >= LAUNCH
    df["week_no"] = ((df["order_date"] - DATA_START).dt.days // 7) + 1
    df["is_row_refund"] = is_refund

    # ---- 8. Validation ----
    assert df["order_id"].is_unique
    assert not df["is_test"].any()
    assert df["city_clean"].isin(CITY_MAP.values()).all()
    assert not (df["is_night"] & ~df["is_post_launch"] & (df["status"] == "DELIVERED")).any(), \
        "night orders exist before launch"

    df.to_parquet(CLEAN / "orders_clean.parquet", index=False)
    pd.DataFrame(log).to_csv(REPORTS / "cleaning_log.csv", index=False)

    delivered = int((df["status"] == "DELIVERED").sum())
    print("\n--- CLEANING LOG ---")
    for r in log:
        print(f"{r['issue']:<34} affected={r['rows_affected']:>8,}  {r['rows_before']:>8,} -> {r['rows_after']:>8,}")
    print(f"\nRows after cleaning : {len(df):,}")
    print(f"Delivered orders    : {delivered:,}   (Q1)")
    print(f"Duplicate rows      : {n_dup:,}   (Q10)")
    print(f"Raw UTC rows        : {int(is_utc.sum()):,}   (Q11)")
    print("Saved: data/clean/orders_clean.parquet and reports/cleaning_log.csv")


if __name__ == "__main__":
    main()
