-- Business questions Q1-Q5 (DuckDB SQL)
-- "Since launch" = effective_ts_ist >= 2026-09-28 00:00 IST (column is_post_launch)
-- Night = hour 0-3 IST (column is_night). Refund rows take the night/day label of the original order.

-- Q1: Delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS delivered_orders
FROM orders
WHERE status = 'DELIVERED';

-- Q2: Net GMV by city since launch, ranked (delivered GMV plus negative refund rows)
SELECT RANK() OVER (ORDER BY SUM(gmv) DESC) AS rank,
       city_clean AS city,
       ROUND(SUM(gmv), 2) AS net_gmv
FROM orders
WHERE is_post_launch AND status IN ('DELIVERED', 'REFUNDED')
GROUP BY city_clean
ORDER BY rank;

-- Q3: Share of delivered orders since launch that are night orders (%)
SELECT ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM orders
WHERE is_post_launch AND status = 'DELIVERED';

-- Q4: Average order value (GMV) of night and day orders since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov
FROM orders
WHERE is_post_launch AND status = 'DELIVERED'
GROUP BY is_night
ORDER BY is_night DESC;

-- Q5: On-time % (delivered_minutes <= promised_minutes) for night and day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct
FROM orders
WHERE is_post_launch AND status = 'DELIVERED'
GROUP BY is_night
ORDER BY is_night DESC;

-- Q10: Duplicate order rows removed (raw rows minus distinct order_id)
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;

-- Q11: Raw rows with UTC timestamps (marked with a trailing Z)
SELECT COUNT(*) AS utc_rows
FROM raw_orders
WHERE created_at LIKE '%Z';