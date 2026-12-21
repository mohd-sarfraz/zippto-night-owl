-- M2 breakdowns (DuckDB SQL), delivered orders since launch
-- Same definitions as 04_unit_economics.sql.
-- Store cost pool = 16 night-enabled stores x 56 nights x 2300 = 2,060,800 (zero-order store-nights included).

-- Q6a: Margin by hour band. Store cost shown two ways: (A) same cost per night order, (B) pool split equally over the 4 hour-slots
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

-- Q6b: Margin per order by city, night vs day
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

-- Q6c: Sensitivity - margin per order after refunds (mild: refund removes the 22 pct goods margin on refunded GMV, harsh: full refunded amount is lost)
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