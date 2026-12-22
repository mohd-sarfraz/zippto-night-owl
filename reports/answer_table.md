# Zippto Night Owl: answers to the 12 business questions

Every number below was produced by running the SQL shown with it (`python src/make_answer_table.py`).

**Definitions.** Night = order placed 00:00-04:00 IST. Since launch = on or after 28 Sep 2026 00:00 IST. Timestamps were converted from UTC to IST first. Orders are cleaned, delivered orders; refunds are separate negative rows. Contribution margin = 22% x (GMV - discount) + delivery fee - rider cost - Rs 7 packaging - night store cost (Rs 2,300 per night-enabled store per night, 56 nights x 16 stores = Rs 2,060,800, including store-nights with zero orders).

## 1. How many delivered orders are there after cleaning (all 16 weeks)?

**Answer**

| delivered_orders |
|---|
| 316,981 |

**Interpretation.** There are 316,981 delivered orders. Of 340,249 raw rows, duplicates, test orders, cancelled orders and refund rows are excluded, so refunds are never counted as orders.

<details><summary>SQL (sql/03_business_questions.sql)</summary>

```sql
SELECT COUNT(*) AS delivered_orders
FROM orders
WHERE status = 'DELIVERED';
```
</details>

## 2. Net GMV (GMV minus refunds) by city since launch, ranked.

**Answer**

| rank | city | net_gmv |
|---|---|---|
| 1 | Bengaluru | 32,123,771.74 |
| 2 | Mumbai | 29,164,027.49 |
| 3 | Gurugram | 17,017,372.66 |
| 4 | Hyderabad | 16,815,852.52 |

**Interpretation.** Bengaluru leads and Hyderabad is last. The top two cities, Bengaluru and Mumbai, bring in 64.4% of net GMV. Refund rows are negative amounts and are netted against delivered GMV.

<details><summary>SQL (sql/03_business_questions.sql)</summary>

```sql
SELECT RANK() OVER (ORDER BY SUM(gmv) DESC) AS rank,
       city_clean AS city,
       ROUND(SUM(gmv), 2) AS net_gmv
FROM orders
WHERE is_post_launch AND status IN ('DELIVERED', 'REFUNDED')
GROUP BY city_clean
ORDER BY rank;
```
</details>

## 3. What percentage of orders since launch are night orders?

**Answer**

| night_share_pct |
|---|
| 16.89 |

**Interpretation.** Night orders are 16.89% of delivered orders since launch, so night is still a small slice of the business.

<details><summary>SQL (sql/03_business_questions.sql)</summary>

```sql
SELECT ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM orders
WHERE is_post_launch AND status = 'DELIVERED';
```
</details>

## 4. Average order value (GMV) of night and day orders since launch.

**Answer**

| period | orders | aov |
|---|---|---|
| night | 29,343 | 475.08 |
| day | 144,383 | 575.3 |

**Interpretation.** Night baskets (₹475.08) are 17.4% smaller than day baskets (₹575.3), which means less revenue to cover the same per-order costs.

<details><summary>SQL (sql/03_business_questions.sql)</summary>

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov
FROM orders
WHERE is_post_launch AND status = 'DELIVERED'
GROUP BY is_night
ORDER BY is_night DESC;
```
</details>

## 5. On-time delivery % for night and day orders since launch (delivered_minutes <= promised_minutes).

**Answer**

| period | on_time_pct |
|---|---|
| night | 80.31 |
| day | 66.58 |

**Interpretation.** Night is on time 80.31% of the time versus 66.58% for day, so night service quality is not the problem.

<details><summary>SQL (sql/03_business_questions.sql)</summary>

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct
FROM orders
WHERE is_post_launch AND status = 'DELIVERED'
GROUP BY is_night
ORDER BY is_night DESC;
```
</details>

## 6. Contribution margin per order for night and day orders since launch.

**Answer**

| period | orders | gmv | discount | net_revenue | rider_cost | packaging | night_store_cost | contribution_margin_per_order |
|---|---|---|---|---|---|---|---|---|
| night | 29,343 | 475.08 | 10.84 | 113.71 | 58 | 7 | 70.23 | -21.52 |
| day | 144,383 | 575.3 | 11.73 | 138.99 | 34.81 | 7 | 0 | 97.17 |

**Interpretation.** Night loses ₹21.52 per order while day earns ₹97.17. Night net revenue (₹113.71) is lower than day (₹138.99), rider cost is higher (₹58 vs ₹34.81), and the fixed store cost adds ₹70.23 per night order. Store-nights with zero orders are included because the cost is built from stores x nights.

<details><summary>SQL (sql/04_unit_economics.sql)</summary>

```sql
WITH nights AS (
    SELECT COUNT(DISTINCT order_date) AS n_nights
    FROM orders
    WHERE is_post_launch AND NOT is_row_refund
),
store_cost AS (
    SELECT (SELECT COUNT(*) FROM stores WHERE night_enabled) * n_nights * night_store_cost AS total_night_store_cost
    FROM nights, cost_params
),
night_orders AS (
    SELECT COUNT(*) AS n FROM orders
    WHERE is_post_launch AND status = 'DELIVERED' AND is_night
),
base AS (
    SELECT o.is_night, o.gmv, o.discount, o.delivery_fee,
           p.gross_margin * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
           r.rider_cost_per_order AS rider_cost,
           p.packaging_cost AS packaging_cost,
           CASE WHEN o.is_night THEN sc.total_night_store_cost / n.n ELSE 0 END AS night_store_cost
    FROM orders o
    JOIN rider_cost r ON r.hour = o.hour
    CROSS JOIN cost_params p
    CROSS JOIN store_cost sc
    CROSS JOIN night_orders n
    WHERE o.is_post_launch AND o.status = 'DELIVERED'
)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS gmv,
       ROUND(AVG(discount), 2) AS discount,
       ROUND(AVG(net_revenue), 2) AS net_revenue,
       ROUND(AVG(rider_cost), 2) AS rider_cost,
       ROUND(AVG(packaging_cost), 2) AS packaging,
       ROUND(AVG(night_store_cost), 2) AS night_store_cost,
       ROUND(AVG(net_revenue - rider_cost - packaging_cost - night_store_cost), 2) AS contribution_margin_per_order
FROM base
GROUP BY is_night
ORDER BY is_night DESC;
```
</details>

**Supporting breakdowns for Q6**

*Margin by hour band. Store cost shown two ways: (A) same cost per night order, (B) pool split equally over the 4 hour-slots*

| hour_band | orders | net_revenue | rider_plus_packaging | store_cost_A | cm_A | store_cost_B | cm_B |
|---|---|---|---|---|---|---|---|
| 0 | 12,281 | 113.85 | 65 | 70.23 | -21.38 | 41.95 | 6.9 |
| 1 | 8,796 | 113.2 | 65 | 70.23 | -22.04 | 58.57 | -10.38 |
| 2 | 5,303 | 113.93 | 65 | 70.23 | -21.3 | 97.15 | -48.22 |
| 3 | 2,963 | 114.24 | 65 | 70.23 | -20.99 | 173.88 | -124.64 |

<details><summary>SQL (sql/04b_margin_breakdown.sql)</summary>

```sql
WITH pool AS (
    SELECT (SELECT COUNT(*) FROM stores WHERE night_enabled)
           * (SELECT COUNT(DISTINCT order_date) FROM orders WHERE is_post_launch AND NOT is_row_refund)
           * night_store_cost AS total_pool
    FROM cost_params
),
tot AS (
    SELECT COUNT(*) AS night_orders FROM orders
    WHERE is_post_launch AND status = 'DELIVERED' AND is_night
),
h AS (
    SELECT o.hour,
           COUNT(*) AS orders,
           AVG(p.gross_margin * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
           AVG(r.rider_cost_per_order) AS rider_cost,
           AVG(p.packaging_cost) AS packaging
    FROM orders o
    JOIN rider_cost r ON r.hour = o.hour
    CROSS JOIN cost_params p
    WHERE o.is_post_launch AND o.status = 'DELIVERED' AND o.hour < 4
    GROUP BY o.hour
)
SELECT h.hour AS hour_band,
       h.orders,
       ROUND(h.net_revenue, 2) AS net_revenue,
       ROUND(h.rider_cost + h.packaging, 2) AS rider_plus_packaging,
       ROUND(pool.total_pool / tot.night_orders, 2) AS store_cost_A,
       ROUND(h.net_revenue - h.rider_cost - h.packaging - pool.total_pool / tot.night_orders, 2) AS cm_A,
       ROUND((pool.total_pool / 4) / h.orders, 2) AS store_cost_B,
       ROUND(h.net_revenue - h.rider_cost - h.packaging - (pool.total_pool / 4) / h.orders, 2) AS cm_B
FROM h, pool, tot
ORDER BY h.hour;
```
</details>

*Margin per order by city, night vs day*

| city | period | orders | cm_per_order |
|---|---|---|---|
| Bengaluru | night | 10,070 | -1.77 |
| Bengaluru | day | 48,679 | 96.98 |
| Gurugram | night | 5,239 | -50.65 |
| Gurugram | day | 25,770 | 97.63 |
| Hyderabad | night | 5,061 | -52.14 |
| Hyderabad | day | 25,581 | 97.14 |
| Mumbai | night | 8,973 | -9.41 |
| Mumbai | day | 44,353 | 97.14 |

<details><summary>SQL (sql/04b_margin_breakdown.sql)</summary>

```sql
WITH nights AS (
    SELECT COUNT(DISTINCT order_date) AS n FROM orders WHERE is_post_launch AND NOT is_row_refund
),
city_pool AS (
    SELECT s.city, COUNT(*) * n.n * p.night_store_cost AS pool
    FROM stores s CROSS JOIN nights n CROSS JOIN cost_params p
    WHERE s.night_enabled
    GROUP BY s.city, n.n, p.night_store_cost
),
x AS (
    SELECT o.city_clean AS city, o.is_night,
           COUNT(*) AS orders,
           SUM(p.gross_margin * (o.gmv - o.discount) + o.delivery_fee - r.rider_cost_per_order - p.packaging_cost) AS contribution_before_store
    FROM orders o
    JOIN rider_cost r ON r.hour = o.hour
    CROSS JOIN cost_params p
    WHERE o.is_post_launch AND o.status = 'DELIVERED'
    GROUP BY o.city_clean, o.is_night
)
SELECT x.city,
       CASE WHEN x.is_night THEN 'night' ELSE 'day' END AS period,
       x.orders,
       ROUND((x.contribution_before_store - CASE WHEN x.is_night THEN cp.pool ELSE 0 END) / x.orders, 2) AS cm_per_order
FROM x JOIN city_pool cp ON cp.city = x.city
ORDER BY x.city, x.is_night DESC;
```
</details>

*Sensitivity - margin per order after refunds (mild: refund removes the 22 pct goods margin on refunded GMV, harsh: full refunded amount is lost)*

| period | cm_official | cm_after_refunds_mild | cm_after_refunds_harsh |
|---|---|---|---|
| night | -21.52 | -24.36 | -34.44 |
| day | 97.17 | 94.88 | 86.76 |

<details><summary>SQL (sql/04b_margin_breakdown.sql)</summary>

```sql
WITH pool AS (
    SELECT (SELECT COUNT(*) FROM stores WHERE night_enabled)
           * (SELECT COUNT(DISTINCT order_date) FROM orders WHERE is_post_launch AND NOT is_row_refund)
           * night_store_cost AS total_pool
    FROM cost_params
),
d AS (
    SELECT is_night,
           COUNT(*) AS orders,
           SUM(p.gross_margin * (gmv - discount) + delivery_fee - r.rider_cost_per_order - p.packaging_cost) AS contribution_before_store
    FROM orders o
    JOIN rider_cost r ON r.hour = o.hour
    CROSS JOIN cost_params p
    WHERE o.is_post_launch AND o.status = 'DELIVERED'
    GROUP BY is_night
),
rf AS (
    SELECT is_night, -SUM(gmv) AS refunded_gmv
    FROM orders
    WHERE is_post_launch AND status = 'REFUNDED'
    GROUP BY is_night
)
SELECT CASE WHEN d.is_night THEN 'night' ELSE 'day' END AS period,
       ROUND((d.contribution_before_store - CASE WHEN d.is_night THEN pool.total_pool ELSE 0 END) / d.orders, 2) AS cm_official,
       ROUND((d.contribution_before_store - CASE WHEN d.is_night THEN pool.total_pool ELSE 0 END
              - p.gross_margin * rf.refunded_gmv) / d.orders, 2) AS cm_after_refunds_mild,
       ROUND((d.contribution_before_store - CASE WHEN d.is_night THEN pool.total_pool ELSE 0 END
              - rf.refunded_gmv) / d.orders, 2) AS cm_after_refunds_harsh
FROM d JOIN rf USING (is_night)
CROSS JOIN pool CROSS JOIN cost_params p
ORDER BY d.is_night DESC;
```
</details>

## 7. Which city has the most negative contribution margin per night order?

**Answer**

| city | night_orders | net_revenue | rider_cost | packaging | night_store_cost | cm_per_night_order |
|---|---|---|---|---|---|---|
| Hyderabad | 5,061 | 114.65 | 58 | 7 | 101.8 | -52.14 |
| Gurugram | 5,239 | 112.68 | 58 | 7 | 98.34 | -50.65 |
| Mumbai | 8,973 | 113.01 | 58 | 7 | 57.42 | -9.41 |
| Bengaluru | 10,070 | 114.39 | 58 | 7 | 51.16 | -1.77 |

**Interpretation.** Hyderabad at ₹-52.14 per night order, followed by Gurugram (₹-50.65). These two cities have the fewest night orders, so the same ₹2,300 per store-night is spread over fewer orders. No city is margin-positive at night.

<details><summary>SQL (sql/04_unit_economics.sql)</summary>

```sql
-- Each city's pool = its night-enabled stores x nights x cost, spread over that city's night orders.
WITH nights AS (
    SELECT COUNT(DISTINCT order_date) AS n_nights
    FROM orders
    WHERE is_post_launch AND NOT is_row_refund
),
city_cost AS (
    SELECT s.city,
           COUNT(*) * n.n_nights * p.night_store_cost AS store_pool
    FROM stores s CROSS JOIN nights n CROSS JOIN cost_params p
    WHERE s.night_enabled
    GROUP BY s.city, n.n_nights, p.night_store_cost
),
city_orders AS (
    SELECT o.city_clean AS city,
           COUNT(*) AS night_orders,
           SUM(p.gross_margin * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
           SUM(r.rider_cost_per_order) AS rider_cost,
           SUM(p.packaging_cost) AS packaging
    FROM orders o
    JOIN rider_cost r ON r.hour = o.hour
    CROSS JOIN cost_params p
    WHERE o.is_post_launch AND o.status = 'DELIVERED' AND o.is_night
    GROUP BY o.city_clean
)
SELECT co.city,
       co.night_orders,
       ROUND(co.net_revenue / co.night_orders, 2) AS net_revenue,
       ROUND(co.rider_cost / co.night_orders, 2) AS rider_cost,
       ROUND(co.packaging / co.night_orders, 2) AS packaging,
       ROUND(cc.store_pool / co.night_orders, 2) AS night_store_cost,
       ROUND((co.net_revenue - co.rider_cost - co.packaging - cc.store_pool) / co.night_orders, 2) AS cm_per_night_order
FROM city_orders co
JOIN city_cost cc ON cc.city = co.city
ORDER BY cm_per_night_order;
```
</details>

## 8. Night repeat rate: of customers with at least one night order since launch, what % placed two or more?

**Answer**

| night_customers | repeat_customers | night_repeat_rate_pct |
|---|---|---|
| 8,968 | 7,687 | 85.72 |

**Interpretation.** 85.72% of night customers (7,687 of 8,968) ordered at night at least twice. This shows stickiness among people who tried night delivery, not that night creates new habits: the experiment shows the effect of free delivery fades.

<details><summary>SQL (sql/03b_questions_q8_q9_q12.sql)</summary>

```sql
WITH night_customers AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders
    WHERE is_post_launch AND status = 'DELIVERED' AND is_night
    GROUP BY customer_id
)
SELECT COUNT(*) AS night_customers,
       SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM night_customers;
```
</details>

## 9. Refund rate: refunded GMV as % of GMV for night and day orders since launch.

**Answer**

| period | delivered_gmv | refunded_gmv | refund_rate_pct |
|---|---|---|---|
| night | 13,940,154.26 | 378,998.28 | 2.72 |
| day | 83,063,651.18 | 1,503,782.75 | 1.81 |

**Interpretation.** Night refund rate is 2.72% against 1.81% for day. A refund is attributed to the night or day of its original order (it is posted 6 hours later, so its own timestamp would mislabel it).

<details><summary>SQL (sql/03b_questions_q8_q9_q12.sql)</summary>

```sql
-- A refund row takes the night/day label of its ORIGINAL order (is_night was set in cleaning).
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       ROUND(SUM(CASE WHEN status = 'DELIVERED' THEN gmv ELSE 0 END), 2) AS delivered_gmv,
       ROUND(-SUM(CASE WHEN status = 'REFUNDED' THEN gmv ELSE 0 END), 2) AS refunded_gmv,
       ROUND(100.0 * -SUM(CASE WHEN status = 'REFUNDED' THEN gmv ELSE 0 END)
             / SUM(CASE WHEN status = 'DELIVERED' THEN gmv ELSE 0 END), 2) AS refund_rate_pct
FROM orders
WHERE is_post_launch AND status IN ('DELIVERED', 'REFUNDED')
GROUP BY is_night
ORDER BY is_night DESC;
```
</details>

## 10. How many duplicate order rows were removed?

**Answer**

| duplicate_rows_removed |
|---|
| 3,702 |

**Interpretation.** 3,702 rows. Only 1,133 were exact copies; the others differed in city spelling or timestamp format, so a plain drop_duplicates() would have missed them. 17 of these rows belong to test orders (3,685 if test orders are removed first).

<details><summary>SQL (sql/03_business_questions.sql)</summary>

```sql
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;
```
</details>

## 11. How many raw rows have timestamps in UTC?

**Answer**

| utc_rows |
|---|
| 102,224 |

**Interpretation.** 102,224 raw rows (all from the legacy_pos system, marked with a trailing Z). They were shifted by +5h30m to IST before deciding night or day and the launch date.

<details><summary>SQL (sql/03_business_questions.sql)</summary>

```sql
SELECT COUNT(*) AS utc_rows
FROM raw_orders
WHERE created_at LIKE '%Z';
```
</details>

## 12. Night orders per assigned user in the free-delivery group versus control since launch, and % lift.

**Answer**

| free_users | free_night_orders | free_orders_per_user | control_users | control_night_orders | control_orders_per_user | lift_pct |
|---|---|---|---|---|---|---|
| 21,098 | 15,754 | 0.7467 | 20,902 | 13,589 | 0.6501 | 14.85 |

**Interpretation.** Free delivery: 0.7467 night orders per assigned user versus 0.6501 for control, a lift of 14.85% (95% bootstrap CI 10.1% to 19.9%). All 42,000 assigned users are in the denominator, including those with no orders. The lift fades week by week (see experiment analysis).

<details><summary>SQL (sql/03b_questions_q8_q9_q12.sql)</summary>

```sql
WITH users AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM experiment_assignment
    GROUP BY experiment_group
),
night AS (
    SELECT e.experiment_group, COUNT(*) AS night_orders
    FROM orders o
    JOIN experiment_assignment e ON e.customer_id = o.customer_id
    WHERE o.is_post_launch AND o.status = 'DELIVERED' AND o.is_night
    GROUP BY e.experiment_group
),
rates AS (
    SELECT u.experiment_group, u.assigned_users, n.night_orders,
           1.0 * n.night_orders / u.assigned_users AS orders_per_user
    FROM users u JOIN night n USING (experiment_group)
)
SELECT f.assigned_users AS free_users, f.night_orders AS free_night_orders,
       ROUND(f.orders_per_user, 4) AS free_orders_per_user,
       c.assigned_users AS control_users, c.night_orders AS control_night_orders,
       ROUND(c.orders_per_user, 4) AS control_orders_per_user,
       ROUND(100.0 * (f.orders_per_user / c.orders_per_user - 1), 2) AS lift_pct
FROM rates f, rates c
WHERE f.experiment_group = 'free_delivery' AND c.experiment_group = 'control';
```
</details>
