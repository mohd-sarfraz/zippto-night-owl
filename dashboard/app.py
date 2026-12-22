"""
Zippto Night Owl - dashboard.
Reads only small anonymous summary tables in dashboard/data (no customer or order ids).
Run locally:  streamlit run dashboard/app.py
"""
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

DATA = Path(__file__).parent / "data"
st.set_page_config(page_title="Zippto Night Owl", layout="wide")

BAND_SETS = {
    "All hours": None,
    "Night 00-04": ["00-01", "01-02", "02-03", "03-04"],
    "Day 06-24": ["Morning 06-12", "Afternoon 12-18", "Evening 18-24"],
    "00-01": ["00-01"], "01-02": ["01-02"], "02-03": ["02-03"], "03-04": ["03-04"],
    "Morning 06-12": ["Morning 06-12"], "Afternoon 12-18": ["Afternoon 12-18"], "Evening 18-24": ["Evening 18-24"],
}
WEEK_SETS = {"Since launch (wk 9-16)": list(range(9, 17)), "All 16 weeks": list(range(1, 17))}
WEEK_SETS.update({f"Week {w}": [w] for w in range(1, 17)})


@st.cache_data
def load():
    return (pd.read_csv(DATA / "cells.csv"), pd.read_csv(DATA / "repeat.csv"),
            pd.read_csv(DATA / "experiment_weekly.csv"), pd.read_csv(DATA / "experiment_summary.csv"))


cells, repeat, exp_weekly, exp_summary = load()

# ---------------- filters ----------------
st.sidebar.header("Filters")
city = st.sidebar.selectbox("City", ["All cities"] + sorted(cells["city"].unique()))
band = st.sidebar.selectbox("Hour band", list(BAND_SETS))
week = st.sidebar.selectbox("Week", list(WEEK_SETS))
group = st.sidebar.selectbox("Experiment group", ["All groups", "free_delivery", "control"])
st.sidebar.caption("Weeks start Mon 3 Aug 2026. Night delivery launched in week 9 (28 Sep).")


def pick(df, use_band=True, use_week=True):
    m = pd.Series(True, index=df.index)
    if city != "All cities":
        m &= df["city"] == city
    if group != "All groups":
        m &= df["experiment_group"] == group
    if use_band and BAND_SETS[band] is not None:
        m &= df["band"].isin(BAND_SETS[band])
    if use_week:
        m &= df["week_no"].isin(WEEK_SETS[week])
    return df[m]


def kpis(df):
    o = df["orders"].sum()
    if o == 0:
        return None
    cm = (df["net_revenue"].sum() - df["rider_cost"].sum() - df["packaging"].sum() - df["night_store_cost"].sum()) / o
    return dict(orders=o, gmv=df["gmv"].sum(), aov=df["gmv"].sum() / o, cm=cm,
                on_time=100 * df["on_time"].sum() / o, refund=100 * df["refund_gmv"].sum() / df["gmv"].sum(),
                store_cost=df["night_store_cost"].sum())


sel = pick(cells)
k = kpis(sel)
rep = repeat[(repeat["week"] == week) & (repeat["band"] == band) & (repeat["city"] == city) & (repeat["group"] == group)].iloc[0]

st.title("Zippto Night Owl: are late-night orders making or losing money?")
st.caption(f"Selection: {city} | {band} | {week} | {group}.  Delivered orders only. Night = 00:00-04:00 IST.")

if k is None:
    st.warning("No orders for this combination of filters. Try widening a filter (for example week 'Since launch' with hour band 'Night 00-04').")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Orders", f"{k['orders']:,.0f}")
c2.metric("GMV", f"₹{k['gmv'] / 1e6:,.2f} M")
c3.metric("AOV", f"₹{k['aov']:,.2f}")
c4.metric("Contribution margin / order", f"₹{k['cm']:,.2f}")
c5, c6, c7, c8 = st.columns(4)
rr = 100 * rep["repeat_customers"] / rep["customers"] if rep["customers"] else float("nan")
c5.metric("Repeat rate (2+ orders)", f"{rr:.2f}%", help=f"{int(rep['repeat_customers']):,} of {int(rep['customers']):,} customers with an order in this selection placed 2 or more.")
c6.metric("On-time delivery", f"{k['on_time']:.2f}%")
c7.metric("Refund rate (of GMV)", f"{k['refund']:.2f}%")
c8.metric("Night store cost in selection", f"₹{k['store_cost']:,.0f}")

tab1, tab2, tab3, tab4, tab5 = st.tabs(["Weekly trend", "By hour of day", "City → store drill-down", "Experiment", "Definitions"])

with tab1:
    wk = pick(cells, use_band=False, use_week=False)
    wk = wk.assign(period=wk["is_night"].map({1: "Night", 0: "Day"}))
    g = wk.groupby(["week_no", "period"]).apply(
        lambda x: pd.Series({"orders": x["orders"].sum(),
                             "cm_per_order": (x["net_revenue"].sum() - x["rider_cost"].sum() - x["packaging"].sum() - x["night_store_cost"].sum()) / max(x["orders"].sum(), 1)}),
        include_groups=False).reset_index()
    a, b = st.columns(2)
    a.plotly_chart(px.line(g, x="week_no", y="orders", color="period", markers=True, title="Orders per week").update_xaxes(dtick=1), width="stretch")
    b.plotly_chart(px.line(g[g["orders"] > 0], x="week_no", y="cm_per_order", color="period", markers=True, title="Contribution margin per order (₹)").update_xaxes(dtick=1), width="stretch")
    st.caption("Uses the City and Experiment-group filters. Night orders only exist from week 9.")

with tab2:
    hr = pick(cells, use_band=False)
    h = hr.groupby("hour").apply(
        lambda x: pd.Series({"orders": x["orders"].sum(),
                             "cm_per_order": (x["net_revenue"].sum() - x["rider_cost"].sum() - x["packaging"].sum() - x["night_store_cost"].sum()) / max(x["orders"].sum(), 1)}),
        include_groups=False).reset_index()
    h = h[h["orders"] > 0]
    fig = px.bar(h, x="hour", y="cm_per_order", title="Contribution margin per order by hour of day (₹)", color=h["hour"] < 4,
                 color_discrete_map={True: "#d62728", False: "#2ca02c"}, labels={"color": "Night"})
    st.plotly_chart(fig, width="stretch")
    st.plotly_chart(px.bar(h, x="hour", y="orders", title="Orders by hour of day"), width="stretch")
    st.caption("Night store cost is split equally across the four night hour-slots of each store-night (an allocation assumption; the night total does not depend on it).")

with tab3:
    ct = sel.groupby("city").apply(lambda x: pd.Series({"orders": x["orders"].sum(), "gmv": x["gmv"].sum(),
        "aov": x["gmv"].sum() / max(x["orders"].sum(), 1),
        "cm_per_order": (x["net_revenue"].sum() - x["rider_cost"].sum() - x["packaging"].sum() - x["night_store_cost"].sum()) / max(x["orders"].sum(), 1),
        "on_time_pct": 100 * x["on_time"].sum() / max(x["orders"].sum(), 1)}), include_groups=False).reset_index()
    st.subheader("Cities (current filters)")
    st.dataframe(ct.round(2), width="stretch", hide_index=True)
    drill = st.selectbox("Drill into a city", sorted(cells["city"].unique()))
    sd = sel[sel["city"] == drill]
    if sd["orders"].sum() == 0:
        st.info("No orders in this city for the current hour/week/group filters.")
    else:
        stt = sd.groupby("store_id").apply(lambda x: pd.Series({"orders": x["orders"].sum(),
            "aov": x["gmv"].sum() / max(x["orders"].sum(), 1),
            "cm_per_order": (x["net_revenue"].sum() - x["rider_cost"].sum() - x["packaging"].sum() - x["night_store_cost"].sum()) / max(x["orders"].sum(), 1),
            "on_time_pct": 100 * x["on_time"].sum() / max(x["orders"].sum(), 1)}), include_groups=False).reset_index()
        st.subheader(f"Stores in {drill}")
        st.dataframe(stt.round(2), width="stretch", hide_index=True)

with tab4:
    st.subheader("Free delivery vs control (night orders since launch, all assigned users)")
    ex = exp_summary.copy()
    st.dataframe(ex.round(4), width="stretch", hide_index=True)
    w = exp_weekly.melt(id_vars="week_no", value_vars=["control", "free"], var_name="group", value_name="night_orders_per_user")
    a, b = st.columns(2)
    a.plotly_chart(px.line(w, x="week_no", y="night_orders_per_user", color="group", markers=True, title="Night orders per assigned user, by week"), width="stretch")
    b.plotly_chart(px.bar(exp_weekly, x="week_no", y="lift_pct", title="Weekly lift of free delivery over control (%)"), width="stretch")
    st.caption("The lift shrinks week by week: a novelty effect. This tab does not change with the sidebar filters.")

with tab5:
    st.markdown("""
- **Night** = order placed 00:00-04:00 IST. **Day** = everything else. Timestamps were converted from UTC to IST before this was decided.
- **Orders / GMV / AOV** = cleaned delivered orders (duplicates, test orders and cancelled orders removed). Refunds are separate negative rows and are never counted as orders.
- **Contribution margin / order** = net revenue (22% x (GMV - discount) + delivery fee) - rider cost - packaging (₹7) - night store cost (₹2,300 per night-enabled store per night, including store-nights with no orders).
- **Repeat rate** = of customers with at least one order in the selection, the % with two or more. With 'Night 00-04' and 'Since launch' this is the night repeat rate.
- **On-time** = delivered_minutes <= promised_minutes. **Refund rate** = refunded GMV / delivered GMV; a refund counts in the night/day of its original order.
""")