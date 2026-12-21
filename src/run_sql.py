"""
Run a .sql file against data/zippto.duckdb and print every result.
Usage:  python src/run_sql.py sql/03_business_questions.sql
"""
import sys
import duckdb
import pandas as pd

pd.set_option("display.width", 200)
con = duckdb.connect("data/zippto.duckdb", read_only=True)
text = open(sys.argv[1], encoding="utf-8").read()

for block in text.split(";"):
    lines = block.strip().splitlines()
    title = next((l for l in lines if l.startswith("-- Q")), None)
    code = "\n".join(l for l in lines if not l.startswith("--")).strip()
    if not code:
        continue
    print("\n" + (title or "-- query"))
    print(con.execute(code).df().to_string(index=False))
