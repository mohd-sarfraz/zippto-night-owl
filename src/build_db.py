"""
Step 2 of the pipeline: load everything into a DuckDB database file.

Run from the project root:   python src/build_db.py
Creates: data/zippto.duckdb  (ignored by git)
"""
import json
from pathlib import Path
import duckdb

RAW = Path("data/raw")
con = duckdb.connect("data/zippto.duckdb")

# raw copy (untouched) - needed for Q10 and Q11
# created_at is forced to text so DuckDB does not reinterpret the 'Z' (UTC) timestamps
con.execute(f"CREATE OR REPLACE TABLE raw_orders AS SELECT * FROM read_csv_auto('{RAW / 'orders.csv'}', types={{'created_at': 'VARCHAR'}})")
# cleaned orders from step 1
con.execute("CREATE OR REPLACE TABLE orders AS SELECT * FROM read_parquet('data/clean/orders_clean.parquet')")
# dimension tables
for name in ["customers", "stores", "riders", "experiment_assignment"]:
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM read_csv_auto('{RAW / (name + '.csv')}')")
con.execute(f"CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv_auto('{RAW / 'cost_rider_by_hour.csv'}')")

# cost parameters from the JSON file
p = json.load(open(RAW / "cost_sheet.json"))
con.execute("CREATE OR REPLACE TABLE cost_params (gross_margin DOUBLE, packaging_cost DOUBLE, night_store_cost DOUBLE)")
con.execute("INSERT INTO cost_params VALUES (?, ?, ?)",
            [p["gross_margin_on_goods"], p["packaging_cost_per_order"],
             p["night_store_cost_per_store_per_night_inr"]])

print("Tables in zippto.duckdb:")
for (t,) in con.execute("SHOW TABLES").fetchall():
    n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    print(f"  {t:<24}{n:>10,} rows")
