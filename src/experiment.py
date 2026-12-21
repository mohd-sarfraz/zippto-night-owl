"""
Experiment analysis: free night delivery (treatment) vs control.

Run from the project root:   python src/experiment.py

Unit of analysis = ASSIGNED USER (all 42,000), including users with zero orders.
Outcome window   = night orders (00:00-04:00 IST) delivered since launch (28 Sep 2026).
Outputs          = printed report + reports/experiment_weekly.csv + reports/experiment_summary.csv
"""
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest

RAW = Path("data/raw")
REPORTS = Path("reports")
LAUNCH = pd.Timestamp("2026-09-28")
rng = np.random.default_rng(42)          # fixed seed so the bootstrap is reproducible

# ---------- load ----------
orders = pd.read_parquet("data/clean/orders_clean.parquet")
exp = pd.read_csv(RAW / "experiment_assignment.csv")
cust = pd.read_csv(RAW / "customers.csv")
rider_cost = pd.read_csv(RAW / "cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]

users = exp.merge(cust, on="customer_id")
users["free"] = (users["experiment_group"] == "free_delivery").astype(int)
delivered = orders[orders["status"] == "DELIVERED"].copy()

# pre-launch behaviour (weeks 1-8): used only to check the groups were alike BEFORE the test
pre = delivered[~delivered["is_post_launch"]].groupby("customer_id").size().rename("pre_orders")
users = users.merge(pre, on="customer_id", how="left").fillna({"pre_orders": 0})
users["tenure_days"] = (LAUNCH - pd.to_datetime(users["signup_date"])).dt.days

# night orders since launch, with margin BEFORE the shared fixed store cost
night = delivered[delivered["is_post_launch"] & delivered["is_night"]].copy()
night["cm_before_store"] = (0.22 * (night["gmv"] - night["discount"]) + night["delivery_fee"]
                            - night["hour"].map(rider_cost) - 7.0)
per_user = night.groupby("customer_id").agg(night_orders=("order_id", "size"),
                                            cm_before_store=("cm_before_store", "sum"),
                                            night_gmv=("gmv", "sum"))
users = users.merge(per_user, on="customer_id", how="left").fillna(
    {"night_orders": 0, "cm_before_store": 0, "night_gmv": 0})
users["converted"] = (users["night_orders"] > 0).astype(int)

treat, ctrl = users[users["free"] == 1], users[users["free"] == 0]
summary = []


def add(metric, free, control, diff, lo, hi, p):
    summary.append(dict(metric=metric, free=free, control=control, diff=diff, ci_low=lo, ci_high=hi, p_value=p))


def welch(col, label):
    a, b = treat[col], ctrl[col]
    diff = a.mean() - b.mean()
    se = np.sqrt(a.var() / len(a) + b.var() / len(b))
    p = stats.ttest_ind(a, b, equal_var=False).pvalue
    add(label, a.mean(), b.mean(), diff, diff - 1.96 * se, diff + 1.96 * se, p)
    return diff, se, p


print("=" * 70)
print("1. RANDOMISATION CHECK")
print("=" * 70)
srm_p = stats.binomtest(int(users["free"].sum()), len(users), 0.5).pvalue
print(f"Group sizes: free={len(treat):,}  control={len(ctrl):,}  (expected 21,000 each)  split test p={srm_p:.3f}")
for col, label in [("pre_orders", "Orders per user BEFORE launch"), ("tenure_days", "Account age (days)")]:
    p = stats.ttest_ind(treat[col], ctrl[col], equal_var=False).pvalue
    print(f"{label:<32} free={treat[col].mean():8.3f}  control={ctrl[col].mean():8.3f}  p={p:.3f}")
chi_p = stats.chi2_contingency(pd.crosstab(users["city"], users["free"]))[1]
print(f"City mix                         chi-square p={chi_p:.3f}")

print("\n" + "=" * 70)
print("2. CONVERSION  (share of assigned users with >= 1 night order)")
print("=" * 70)
p1, p0 = treat["converted"].mean(), ctrl["converted"].mean()
se = np.sqrt(p1 * (1 - p1) / len(treat) + p0 * (1 - p0) / len(ctrl))
pz = proportions_ztest([treat["converted"].sum(), ctrl["converted"].sum()], [len(treat), len(ctrl)])[1]
add("conversion (share of users)", p1, p0, p1 - p0, p1 - p0 - 1.96 * se, p1 - p0 + 1.96 * se, pz)
print(f"free={p1:.4f}  control={p0:.4f}  diff={p1 - p0:+.4f}  95% CI [{p1 - p0 - 1.96 * se:+.4f}, {p1 - p0 + 1.96 * se:+.4f}]  p={pz:.3f}")

print("\n" + "=" * 70)
print("3. ORDER FREQUENCY  (night orders per ASSIGNED user, zeros included)")
print("=" * 70)
diff, se, p = welch("night_orders", "night orders per assigned user")
fa, ca = treat["night_orders"].to_numpy(), ctrl["night_orders"].to_numpy()
boot = [(rng.choice(fa, len(fa)).mean() / rng.choice(ca, len(ca)).mean() - 1) * 100 for _ in range(2000)]
lo, hi = np.percentile(boot, [2.5, 97.5])
print(f"free={fa.mean():.4f}  control={ca.mean():.4f}  diff={diff:+.4f}  95% CI [{diff - 1.96 * se:+.4f}, {diff + 1.96 * se:+.4f}]  p={p:.2g}")
print(f"Lift = {(fa.mean() / ca.mean() - 1) * 100:.2f}%   (bootstrap 95% CI {lo:.2f}% to {hi:.2f}%)")
print(f"Orders per user who ordered: free={treat[treat.converted == 1].night_orders.mean():.3f}  control={ctrl[ctrl.converted == 1].night_orders.mean():.3f}")
adj = smf.ols("night_orders ~ free + tenure_days + pre_orders + C(city)", users).fit(cov_type="HC1")
print(f"Adjusted for tenure, pre-launch orders and city: effect = {adj.params['free']:+.4f}  (p={adj.pvalues['free']:.2g})  -> same story")
summary.append(dict(metric="frequency lift %", free=np.nan, control=np.nan, diff=(fa.mean() / ca.mean() - 1) * 100, ci_low=lo, ci_high=hi, p_value=p))

print("\n" + "=" * 70)
print("4. AOV  (night orders; order-level, standard errors clustered by user)")
print("=" * 70)
n2 = night.merge(exp, on="customer_id")
n2["free"] = (n2["experiment_group"] == "free_delivery").astype(int)
m = smf.ols("gmv ~ free", n2).fit(cov_type="cluster", cov_kwds={"groups": n2["customer_id"].factorize()[0]})
ci = m.conf_int().loc["free"]
a = n2.groupby("free")["gmv"].mean()
add("AOV of night orders", a[1], a[0], m.params["free"], ci[0], ci[1], m.pvalues["free"])
print(f"free={a[1]:.2f}  control={a[0]:.2f}  diff={m.params['free']:+.2f}  95% CI [{ci[0]:+.2f}, {ci[1]:+.2f}]  p={m.pvalues['free']:.3f}")
print("(Only people who ordered are in this number, so read it as descriptive, not causal.)")

print("\n" + "=" * 70)
print("5. CONTRIBUTION MARGIN  (before the fixed night-store cost, which both groups share)")
print("=" * 70)
b = n2.groupby("free")[["cm_before_store", "delivery_fee"]].mean()
print(f"Per night ORDER: free={b.loc[1, 'cm_before_store']:.2f}  control={b.loc[0, 'cm_before_store']:.2f}  "
      f"(delivery fee collected: free={b.loc[1, 'delivery_fee']:.0f}, control={b.loc[0, 'delivery_fee']:.0f})")
diff, se, p = welch("cm_before_store", "margin per assigned user (before store cost)")
print(f"Per assigned USER: free={treat['cm_before_store'].mean():.2f}  control={ctrl['cm_before_store'].mean():.2f}  "
      f"diff={diff:+.2f}  95% CI [{diff - 1.96 * se:+.2f}, {diff + 1.96 * se:+.2f}]  p={p:.2g}")

print("\n" + "=" * 70)
print("6. NOVELTY EFFECT  (night orders per assigned user, by week)")
print("=" * 70)
n2["wk"] = n2["week_no"] - 9
wk = n2.groupby(["week_no", "free"]).size().unstack()
wk = wk.div(users.groupby("free").size(), axis=1)
wk.columns = ["control", "free"]
wk["lift_pct"] = (wk["free"] / wk["control"] - 1) * 100
print(wk.round(4).to_string())
cnt = n2.groupby(["customer_id", "wk"]).size().rename("o").reset_index()
grid = pd.MultiIndex.from_product([users["customer_id"], range(8)], names=["customer_id", "wk"]).to_frame(index=False)
grid = grid.merge(cnt, how="left", on=["customer_id", "wk"]).fillna({"o": 0}).merge(users[["customer_id", "free"]], on="customer_id")
mm = smf.ols("o ~ free * wk", grid).fit(cov_type="cluster", cov_kwds={"groups": grid["customer_id"].factorize()[0]})
print(f"\nTreatment effect changes by {mm.params['free:wk']:+.4f} orders/user each week (p={mm.pvalues['free:wk']:.2g})")
print("A clearly negative number means the effect is fading, i.e. a novelty effect.")
wk.round(5).to_csv(REPORTS / "experiment_weekly.csv")
pd.DataFrame(summary).to_csv(REPORTS / "experiment_summary.csv", index=False)
print("\nSaved: reports/experiment_weekly.csv, reports/experiment_summary.csv")