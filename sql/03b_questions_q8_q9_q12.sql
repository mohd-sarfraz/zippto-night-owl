-- Business questions Q8, Q9, Q12 (DuckDB SQL), since launch

-- Q8: Night repeat rate = of customers with >= 1 night order, % with >= 2 night orders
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

-- Q9: Refund rate = refunded GMV / delivered GMV, for night and day orders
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

-- Q12: Night orders per ASSIGNED user, free_delivery vs control (users with zero orders count in the denominator)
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