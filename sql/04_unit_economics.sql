-- Unit economics (DuckDB SQL), orders since launch (delivered only)
-- Net revenue    = gross_margin * (gmv - discount) + delivery_fee      (from cost_sheet.json)
-- Rider cost     = rider_cost_per_order for the hour the order was placed
-- Packaging      = flat per order
-- Night store    = night-enabled stores x nights since launch x cost per store-night,
--                  charged to NIGHT orders only. Store-nights with zero orders are included
--                  because the cost is built from stores x nights, not from orders.

-- Q6: Contribution margin per order, full build-up (night vs day)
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

-- Q7: Contribution margin per NIGHT order by city (most negative first)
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

-- Check: nights counted and total store cost
SELECT COUNT(DISTINCT order_date) AS nights_since_launch,
       (SELECT COUNT(*) FROM stores WHERE night_enabled) AS night_stores,
       (SELECT COUNT(*) FROM stores WHERE night_enabled) * COUNT(DISTINCT order_date) * 2300 AS total_night_store_cost
FROM orders
WHERE is_post_launch AND NOT is_row_refund;