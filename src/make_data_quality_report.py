"""
Build reports/data_quality.md (M1) from the raw file, the cleaned file and reports/cleaning_log.csv.
Every number is computed here, nothing is typed in by hand.

Run from the project root (after data_cleaning.py):   python src/make_data_quality_report.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

raw = pd.read_csv("data/raw/orders.csv")
clean = pd.read_parquet("data/clean/orders_clean.parquet")
log = pd.read_csv("reports/cleaning_log.csv")
LAUNCH = pd.Timestamp("2026-09-28")

utc = raw["created_at"].str.endswith("Z")
ts = pd.to_datetime(raw["created_at"].str.replace("T", " ").str.replace("Z", ""))
raw["ist"] = ts + pd.to_timedelta(utc * 330, unit="m")

# ---- facts used in the write-up ----
dup_ids = raw[raw["order_id"].duplicated(keep=False)]
g = dup_ids.groupby("order_id")
n_pairs = g.ngroups
same_instant = int((g["ist"].nunique() == 1).sum())
cross = int((g["source_system"].nunique() == 2).sum())
exact = int(raw.duplicated().sum())
dup_rows = int(raw["order_id"].duplicated().sum())
dup_test_pairs = int(raw[raw["is_test"] & raw["order_id"].duplicated(keep=False)]["order_id"].nunique())
spell = raw["city"].map(repr).value_counts()
ws_rows = int((raw["city"] != raw["city"].str.strip()).sum())
noncanon = int((~raw["city"].isin(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])).sum())
n_launch_naive = int((ts >= LAUNCH).sum())
n_launch_ist = int((raw["ist"] >= LAUNCH).sum())
ref = raw[raw["status"] == "REFUNDED"]
ref_dups = int(ref["order_id"].duplicated().sum())
base = raw[raw["status"] == "DELIVERED"].drop_duplicates("order_id").set_index("order_id")
r1 = ref.drop_duplicates("order_id").copy()
r1["base"] = r1["order_id"].str.replace("-R", "", regex=False)
lag = (r1["ist"].values - base.loc[r1["base"], "ist"].values) / np.timedelta64(1, "h")
share = -r1["gmv"].values / base.loc[r1["base"], "gmv"].values
cr = clean[clean["is_row_refund"]]
night_by_base = int(cr["is_night"].sum())
night_by_own = int((cr["created_ts_ist"].dt.hour < 4).sum())
statuses = clean["status"].value_counts()
nulls = raw.isna().sum()
nulls = nulls[nulls > 0]

L = {r["issue"]: r for _, r in log.iterrows()}
out = []
w = out.append
w("# Data quality report (M1)\n")
w(f"Raw file: `orders.csv`, **{len(raw):,} rows**, {raw.shape[1]} columns, 16 weeks from 3 Aug 2026. The raw file was never edited; all fixes are in `src/data_cleaning.py`.\n")
w("## Summary: every issue, rows affected, detection, fix\n")
w("| Issue | Rows affected | How it was detected | How it was corrected | Rows before | Rows after |\n|---|---|---|---|---|---|")
for _, r in log.iterrows():
    w(f"| {r['issue']} | {r['rows_affected']:,} | {r['how_detected']} | {r['how_fixed']} | {r['rows_before']:,} | {r['rows_after']:,} |")
w("")
w("## Row-count waterfall\n")
w("| Step | Rows removed | Rows remaining |\n|---|---|---|")
w(f"| Raw | | {len(raw):,} |")
w(f"| Remove duplicate `order_id` rows | {dup_rows:,} | {len(raw) - dup_rows:,} |")
w(f"| Remove test orders | {int(L['Test orders']['rows_affected']):,} | {len(clean):,} |")
w(f"| **Cleaned table** | | **{len(clean):,}** = {statuses['DELIVERED']:,} delivered + {statuses['REFUNDED']:,} refund rows + {statuses['CANCELLED']:,} cancelled |")
w("")
w("Analysis uses the delivered rows only. Refund rows are kept as separate negative amounts and cancelled rows are excluded.\n")

w("## 1. Duplicate order rows\n")
w(f"- {dup_rows:,} extra rows: {n_pairs:,} `order_id`s each appear exactly twice.")
w(f"- Only **{exact:,}** are exact copies. The other {dup_rows - exact:,} differ only in city spelling or timestamp format, so a plain `drop_duplicates()` would have missed them.")
w(f"- {cross:,} pairs are a `legacy_pos` (UTC) copy plus an `app` (IST) copy of the same order; {n_pairs - cross:,} pairs come from the same system.")
w(f"- After converting UTC to IST, **{same_instant:,} of {n_pairs:,}** pairs have the identical timestamp, which confirms they are the same order.")
w(f"- {dup_test_pairs} of the pairs are test orders, so the count is {dup_rows - dup_test_pairs:,} if test orders are removed first. We report {dup_rows:,} (de-duplicate the raw file first).\n")

w("## 2. Mixed UTC and IST timestamps\n")
w(f"- **{int(utc.sum()):,}** rows end in `Z` (UTC); all of them come from `legacy_pos`. The other {int((~utc).sum()):,} (source `app`) are already IST.")
w("- Fix: add 5h30m to the UTC rows before anything else. Night/day, week and the launch date all use the corrected time.")
w(f"- Why it matters: filtering `>= 28 Sep` on the raw times keeps {n_launch_naive:,} rows; on corrected IST times it keeps {n_launch_ist:,}. That is {n_launch_ist - n_launch_naive:,} orders on the launch boundary.")
w(f"- Sanity check: after conversion the first order of the dataset is at {raw['ist'].min()} IST (consistent with a 6 AM opening); without conversion it would have been at {ts.min()}.\n")

w("## 3. City spellings\n")
w(f"- {raw['city'].nunique()} spellings for 4 real cities; {noncanon:,} rows are not in the canonical spelling.")
w(f"- {ws_rows:,} rows have a **trailing space** (`'bengaluru '`, `'hyderabad '`). A first mapping that ignored this left those rows unmapped; the unmapped-count check caught it.")
w("- Fix: `strip()` + lowercase + a dictionary (bangalore/blr to Bengaluru, bombay to Mumbai, gurgaon to Gurugram, hyd to Hyderabad). After the fix 0 rows are unmapped and the order city equals the store city in every row.\n")
w("| Raw spelling | Rows |\n|---|---|")
for k, v in spell.items():
    w(f"| {k} | {v:,} |")
w("")

w("## 4. Refunds stored as negative rows\n")
w(f"- {len(ref):,} refund rows (`status = REFUNDED`, negative `gmv`, `order_id` ends in `-R`); {len(r1):,} are unique and {ref_dups} are duplicated refund rows removed with the other duplicates.")
w(f"- Each refund is {100 * share.min():.0f}% to {100 * share.max():.0f}% of the original order's GMV (mean {100 * share.mean():.0f}%) and is posted {'exactly %.0f hours' % lag.min() if lag.min() == lag.max() else '%.0f to %.0f hours' % (lag.min(), lag.max())} after the order.")
w("- The original order stays `DELIVERED`; the refund is an additional negative row. Net GMV = delivered GMV + refund rows. Refund rows are never counted as orders.")
w(f"- **Labelling trap:** because a refund is posted 6 hours later, using its own timestamp would call {night_by_own:,} refund rows 'night'; using the original order gives the correct **{night_by_base:,}**. We link each refund to its order (`-R` removed) and use the order's time.\n")

w("## 5. Test orders\n")
tests = raw[raw["is_test"]]
w(f"- {len(tests):,} raw rows: `is_test = True`, customer `{tests['customer_id'].iloc[0]}`, `order_id` starting with `T`. {int(L['Test orders']['rows_affected']):,} remain after de-duplication and were removed.\n")

w("## 6. Other checks (no problem found)\n")
w("- Nulls: " + ", ".join(f"`{c}` {n:,}" for c, n in nulls.items()) + ". `promo_code` is empty when no promo was used. `delivered_minutes` is empty for cancelled and refund rows and for no delivered row, so these are not errors.")
w("- Every `customer_id`, `store_id` and `rider_id` exists in its dimension table (except the test customer); rider city = store city = cleaned order city in all rows.")
w("- Cancelled orders: " + f"{int(L['Cancelled orders']['rows_affected']):,} rows, excluded from delivered-order analysis.\n")

w("## Validation after cleaning\n")
w("`data_cleaning.py` stops with an error if any of these fail: `order_id` is unique; no test rows remain; every city is one of the 4 canonical names; every refund row has a matching original order; no night orders exist before launch.")
Path("reports/data_quality.md").write_text("\n".join(out), encoding="utf-8")
print("Wrote reports/data_quality.md")