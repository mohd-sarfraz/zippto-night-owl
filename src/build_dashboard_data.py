"""
Build the small, ANONYMOUS summary tables the dashboard reads.
No customer ids and no order ids are written out.

Run from the project root:   python src/build_dashboard_data.py
Writes: dashboard/data/cells.csv, dashboard/data/repeat.csv,
        dashboard/data/experiment_weekly.csv, dashboard/data/experiment_summary.csv
"""
from pathlib import Path
import itertools
import pandas as pd

RAW = Path("data/raw")
OUT = Path("dashboard/data")
OUT.mkdir(parents=True, exist_ok=True)
STORE_COST, PACKAGING, MARGIN = 2300.0, 7.0, 0.22
NIGHTS_PER_WEEK = 7

# Hour-band names used by the dashboard (hours 4 and 5 have no orders)
def fine_band(h):
    if h < 4:
        return f"{h:02d}-{h + 1:02d}"
    if h < 12:
        return "Morning 06-12"
    if h < 18:
        return "Afternoon 12-18"
    return "Evening 18-24"

BAND_SETS = {
    "All hours": None,
    "Night 00-04": ["00-01", "01-02", "02-03", "03-04"],
    "Day 06-24": ["Morning 06-12", "Afternoon 12-18", "Evening 18-24"],
    "00-01": ["00-01"], "01-02": ["01-02"], "02-03": ["02-03"], "03-04": ["03-04"],
    "Morning 06-12": ["Morning 06-12"], "Afternoon 12-18": ["Afternoon 12-18"], "Evening 18-24": ["Evening 18-24"],
}
WEEK_SETS = {"Since launch (wk 9-16)": list(range(9, 17)), "All 16 weeks": list(range(1, 17))}
WEEK_SETS.update({f"Week {w}": [w] for w in range(1, 17)})

orders = pd.read_parquet("data/clean/orders_clean.parquet")
exp = pd.read_csv(RAW / "experiment_assignment.csv")[["customer_id", "experiment_group"]]
stores = pd.read_csv(RAW / "stores.csv")
rider = pd.read_csv(RAW / "cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]

d = orders.merge(exp, on="customer_id", how="left")
assert d["experiment_group"].notna().all()
d["band"] = d["hour"].map(fine_band)
deliv = d[d["status"] == "DELIVERED"].copy()
deliv["net_revenue"] = MARGIN * (deliv["gmv"] - deliv["discount"]) + deliv["delivery_fee"]
deliv["rider_cost"] = deliv["hour"].map(rider)
deliv["packaging"] = PACKAGING
deliv["on_time"] = (deliv["delivered_minutes"] <= deliv["promised_minutes"]).astype(int)
deliv["is_night_int"] = deliv["is_night"].astype(int)

keys = ["week_no", "hour", "band", "store_id", "experiment_group"]
cells = deliv.groupby(keys).agg(orders=("order_id", "size"), gmv=("gmv", "sum"), discount=("discount", "sum"),
                                net_revenue=("net_revenue", "sum"), rider_cost=("rider_cost", "sum"),
                                packaging=("packaging", "sum"), on_time=("on_time", "sum")).reset_index()
ref = d[d["status"] == "REFUNDED"].groupby(keys).agg(refund_gmv=("gmv", lambda s: -s.sum())).reset_index()
cells = cells.merge(ref, on=keys, how="outer").fillna(0)

# --- night store cost: built from stores x weeks x hours, so store-hours with ZERO orders are included ---
night_stores = stores[stores["night_enabled"]]["store_id"].tolist()
grid = pd.DataFrame(list(itertools.product(night_stores, range(9, 17), range(4), ["free_delivery", "control"])),
                    columns=["store_id", "week_no", "hour", "experiment_group"])
grid["band"] = grid["hour"].map(fine_band)
pool = STORE_COST / 4 * NIGHTS_PER_WEEK                    # cost of one store x one hour-slot x one week
g = grid.merge(cells[["store_id", "week_no", "hour", "experiment_group", "orders"]],
               on=["store_id", "week_no", "hour", "experiment_group"], how="left").fillna({"orders": 0})
tot = g.groupby(["store_id", "week_no", "hour"])["orders"].transform("sum")
g["night_store_cost"] = pool * (g["orders"] / tot).where(tot > 0, 0.5)   # share by orders; 50/50 if no orders at all
cells = cells.merge(g[["store_id", "week_no", "hour", "experiment_group", "night_store_cost"]],
                    on=["store_id", "week_no", "hour", "experiment_group"], how="outer").fillna(0)
# rows that exist only because of store cost need band + zero metrics
cells["band"] = cells["hour"].astype(int).map(fine_band)
cells = cells.merge(stores[["store_id", "city"]], on="store_id")
cells["is_night"] = (cells["hour"] < 4).astype(int)
cells = cells.round(4)
cells.to_csv(OUT / "cells.csv", index=False)

# --- repeat rate lookup: for every filter combination, customers with >=1 order and with >=2 orders ---
deliv["city"] = deliv["city_clean"]   # cleaned city (verified equal to the store city)
rows = []
for (wn, weeks), (bn, bands), cn, gn in itertools.product(
        WEEK_SETS.items(), BAND_SETS.items(), ["All cities"] + sorted(stores["city"].unique()),
        ["All groups", "free_delivery", "control"]):
    m = deliv["week_no"].isin(weeks)
    if bands is not None:
        m &= deliv["band"].isin(bands)
    if cn != "All cities":
        m &= deliv["city"] == cn
    if gn != "All groups":
        m &= deliv["experiment_group"] == gn
    per = deliv.loc[m].groupby("customer_id").size()
    rows.append(dict(week=wn, band=bn, city=cn, group=gn, customers=len(per), repeat_customers=int((per >= 2).sum())))
pd.DataFrame(rows).to_csv(OUT / "repeat.csv", index=False)

for f in ["experiment_weekly.csv", "experiment_summary.csv"]:
    pd.read_csv(f"reports/{f}").to_csv(OUT / f, index=False)

print("cells.csv  rows:", len(cells), " | repeat.csv rows:", len(rows))
print("columns in cells.csv:", list(cells.columns))