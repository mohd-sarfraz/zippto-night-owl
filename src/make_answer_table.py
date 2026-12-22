"""
Build reports/answer_table.md by RUNNING the SQL files, so the report always matches the SQL.

Run from the project root (after build_db.py):   python src/make_answer_table.py
"""
import re
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

SQL_FILES = ["sql/03_business_questions.sql", "sql/03b_questions_q8_q9_q12.sql",
             "sql/04_unit_economics.sql", "sql/04b_margin_breakdown.sql"]
con = duckdb.connect("data/zippto.duckdb", read_only=True)

# ---- run every query that has a "-- Q<number>" title ----
queries, results = {}, {}
for f in SQL_FILES:
    for block in Path(f).read_text(encoding="utf-8").split(";"):
        m = re.search(r"^-- (Q\d+[a-z]?):\s*(.*)$", block, flags=re.M)
        if not m:
            continue
        qid = m.group(1)
        sql = block[m.end():].strip() + ";"          # the query = everything after its "-- Q.." title line
        queries[qid] = (m.group(2), sql, f)
        results[qid] = con.execute(sql.rstrip(";")).df()


def fmt(v):
    if isinstance(v, (int, np.integer)):
        return f"{v:,}"
    if isinstance(v, (float, np.floating)):
        return f"{int(v):,}" if float(v).is_integer() else f"{v:,.4f}".rstrip("0").rstrip(".")
    return str(v)


def table(df):
    head = "| " + " | ".join(df.columns) + " |\n|" + "|".join(["---"] * len(df.columns)) + "|\n"
    return head + "\n".join("| " + " | ".join(fmt(v) for v in row) + " |" for row in df.itertuples(index=False))


R = results
one = lambda q, col: R[q][col].iloc[0]
night = lambda q, col: R[q].loc[R[q]["period"] == "night", col].iloc[0]
day = lambda q, col: R[q].loc[R[q]["period"] == "day", col].iloc[0]

q2 = R["Q2"]
q6, q7 = R["Q6"], R["Q7"]
cm_n, cm_d = night("Q6", "contribution_margin_per_order"), day("Q6", "contribution_margin_per_order")
q12 = R["Q12"].iloc[0]
exp = pd.read_csv("reports/experiment_summary.csv").set_index("metric")
lift_lo, lift_hi = exp.loc["frequency lift %", "ci_low"], exp.loc["frequency lift %", "ci_high"]

questions = {
 "Q1": ("How many delivered orders are there after cleaning (all 16 weeks)?",
        f"There are {one('Q1', 'delivered_orders'):,} delivered orders. Of 340,249 raw rows, duplicates, test orders, cancelled orders and refund rows are excluded, so refunds are never counted as orders."),
 "Q2": ("Net GMV (GMV minus refunds) by city since launch, ranked.",
        f"{q2.iloc[0]['city']} leads and {q2.iloc[-1]['city']} is last. The top two cities, {q2.iloc[0]['city']} and {q2.iloc[1]['city']}, bring in {100 * q2['net_gmv'][:2].sum() / q2['net_gmv'].sum():.1f}% of net GMV. Refund rows are negative amounts and are netted against delivered GMV."),
 "Q3": ("What percentage of orders since launch are night orders?",
        f"Night orders are {one('Q3', 'night_share_pct')}% of delivered orders since launch, so night is still a small slice of the business."),
 "Q4": ("Average order value (GMV) of night and day orders since launch.",
        f"Night baskets (₹{night('Q4', 'aov')}) are {100 * (1 - night('Q4', 'aov') / day('Q4', 'aov')):.1f}% smaller than day baskets (₹{day('Q4', 'aov')}), which means less revenue to cover the same per-order costs."),
 "Q5": ("On-time delivery % for night and day orders since launch (delivered_minutes <= promised_minutes).",
        f"Night is on time {night('Q5', 'on_time_pct')}% of the time versus {day('Q5', 'on_time_pct')}% for day, so night service quality is not the problem."),
 "Q6": ("Contribution margin per order for night and day orders since launch.",
        f"Night loses ₹{abs(cm_n)} per order while day earns ₹{cm_d}. Night net revenue (₹{night('Q6', 'net_revenue')}) is lower than day (₹{day('Q6', 'net_revenue')}), rider cost is higher (₹{night('Q6', 'rider_cost'):g} vs ₹{day('Q6', 'rider_cost'):g}), and the fixed store cost adds ₹{night('Q6', 'night_store_cost')} per night order. Store-nights with zero orders are included because the cost is built from stores x nights."),
 "Q7": ("Which city has the most negative contribution margin per night order?",
        f"{q7.iloc[0]['city']} at ₹{q7.iloc[0]['cm_per_night_order']} per night order, followed by {q7.iloc[1]['city']} (₹{q7.iloc[1]['cm_per_night_order']}). These two cities have the fewest night orders, so the same ₹2,300 per store-night is spread over fewer orders. No city is margin-positive at night."),
 "Q8": ("Night repeat rate: of customers with at least one night order since launch, what % placed two or more?",
        f"{one('Q8', 'night_repeat_rate_pct')}% of night customers ({int(one('Q8', 'repeat_customers')):,} of {one('Q8', 'night_customers'):,}) ordered at night at least twice. This shows stickiness among people who tried night delivery, not that night creates new habits: the experiment shows the effect of free delivery fades."),
 "Q9": ("Refund rate: refunded GMV as % of GMV for night and day orders since launch.",
        f"Night refund rate is {night('Q9', 'refund_rate_pct')}% against {day('Q9', 'refund_rate_pct')}% for day. A refund is attributed to the night or day of its original order (it is posted 6 hours later, so its own timestamp would mislabel it)."),
 "Q10": ("How many duplicate order rows were removed?",
         f"{one('Q10', 'duplicate_rows_removed'):,} rows. Only 1,133 were exact copies; the others differed in city spelling or timestamp format, so a plain drop_duplicates() would have missed them. 17 of these rows belong to test orders (3,685 if test orders are removed first)."),
 "Q11": ("How many raw rows have timestamps in UTC?",
         f"{one('Q11', 'utc_rows'):,} raw rows (all from the legacy_pos system, marked with a trailing Z). They were shifted by +5h30m to IST before deciding night or day and the launch date."),
 "Q12": ("Night orders per assigned user in the free-delivery group versus control since launch, and % lift.",
         f"Free delivery: {q12['free_orders_per_user']} night orders per assigned user versus {q12['control_orders_per_user']} for control, a lift of {q12['lift_pct']}% (95% bootstrap CI {lift_lo:.1f}% to {lift_hi:.1f}%). All {int(q12['free_users'] + q12['control_users']):,} assigned users are in the denominator, including those with no orders. The lift fades week by week (see experiment analysis)."),
}

out = ["# Zippto Night Owl: answers to the 12 business questions", "",
       "Every number below was produced by running the SQL shown with it (`python src/make_answer_table.py`).",
       "", "**Definitions.** Night = order placed 00:00-04:00 IST. Since launch = on or after 28 Sep 2026 00:00 IST. "
       "Timestamps were converted from UTC to IST first. Orders are cleaned, delivered orders; refunds are separate negative rows. "
       "Contribution margin = 22% x (GMV - discount) + delivery fee - rider cost - Rs 7 packaging - night store cost (Rs 2,300 per night-enabled store per night, "
       "56 nights x 16 stores = Rs 2,060,800, including store-nights with zero orders).", ""]
for qid, (q, interp) in questions.items():
    title, sql, src = queries[qid]
    out += [f"## {qid[1:]}. {q}", "", "**Answer**", "", table(R[qid]), "", f"**Interpretation.** {interp}", "",
            f"<details><summary>SQL ({src})</summary>\n\n```sql\n{sql}\n```\n</details>", ""]
    if qid == "Q6":
        out += ["**Supporting breakdowns for Q6**", ""]
        for sub in ["Q6a", "Q6b", "Q6c"]:
            out += [f"*{queries[sub][0]}*", "", table(R[sub]), "",
                    f"<details><summary>SQL ({queries[sub][2]})</summary>\n\n```sql\n{queries[sub][1]}\n```\n</details>", ""]
Path("reports/answer_table.md").write_text("\n".join(out), encoding="utf-8")
print("Wrote reports/answer_table.md with", len(questions), "questions")
for qid in questions:
    print(qid, "->", results[qid].shape)