-- Query examples use the logical FactOrders and DimUsers analysis tables; the optional Power BI CSV export can be regenerated with src/prepare_powerbi.py.
-- Questions 10-11 use the raw_orders staging table.

-- Question 1
SELECT COUNT(DISTINCT order_id) AS delivered_orders FROM FactOrders;

-- Question 2
SELECT city, SUM(net_gmv) AS net_gmv_inr FROM FactOrders WHERE since_launch = TRUE GROUP BY city ORDER BY net_gmv_inr DESC;

-- Question 3
SELECT 100.0 * SUM(CASE WHEN is_night = TRUE THEN 1 ELSE 0 END) / COUNT(*) AS night_order_share_pct FROM FactOrders WHERE since_launch = TRUE;

-- Question 4
SELECT CASE WHEN is_night = TRUE THEN 'Night' ELSE 'Day' END AS period, AVG(gmv) AS aov_inr FROM FactOrders WHERE since_launch = TRUE GROUP BY CASE WHEN is_night = TRUE THEN 'Night' ELSE 'Day' END;

-- Question 5
SELECT CASE WHEN is_night = TRUE THEN 'Night' ELSE 'Day' END AS period, 100.0 * SUM(CASE WHEN on_time = TRUE THEN 1 ELSE 0 END) / COUNT(*) AS on_time_pct FROM FactOrders WHERE since_launch = TRUE GROUP BY CASE WHEN is_night = TRUE THEN 'Night' ELSE 'Day' END;

-- Question 6
SELECT CASE WHEN is_night = TRUE THEN 'Night' ELSE 'Day' END AS period, SUM(contribution_margin) / COUNT(*) AS contribution_margin_per_order_inr FROM FactOrders WHERE since_launch = TRUE GROUP BY CASE WHEN is_night = TRUE THEN 'Night' ELSE 'Day' END;

-- Question 7
SELECT city, SUM(contribution_margin) / COUNT(*) AS night_margin_per_order_inr FROM FactOrders WHERE since_launch = TRUE AND is_night = TRUE GROUP BY city ORDER BY night_margin_per_order_inr ASC FETCH FIRST 1 ROW ONLY;

-- Question 8
WITH night_by_customer AS (SELECT customer_id, COUNT(*) AS night_orders FROM FactOrders WHERE since_launch = TRUE AND is_night = TRUE GROUP BY customer_id) SELECT 100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*) AS night_repeat_rate_pct FROM night_by_customer;

-- Question 9
SELECT CASE WHEN is_night = TRUE THEN 'Night' ELSE 'Day' END AS period, 100.0 * SUM(ABS(refund_gmv)) / SUM(gmv) AS refund_rate_pct FROM FactOrders WHERE since_launch = TRUE GROUP BY CASE WHEN is_night = TRUE THEN 'Night' ELSE 'Day' END;

-- Question 10
SELECT SUM(row_count - 1) AS duplicate_extra_rows FROM (SELECT order_id, COUNT(*) AS row_count FROM raw_orders GROUP BY order_id HAVING COUNT(*) > 1) d;

-- Question 11
SELECT COUNT(*) AS utc_timestamp_rows FROM raw_orders WHERE created_at LIKE '%Z' OR created_at LIKE '%+00:00%';

-- Question 12
SELECT u.experiment_group, SUM(CASE WHEN o.is_night = TRUE THEN 1 ELSE 0 END) * 1.0 / COUNT(DISTINCT u.customer_id) AS night_orders_per_assigned_user FROM DimUsers u LEFT JOIN FactOrders o ON o.customer_id = u.customer_id AND o.since_launch = TRUE WHERE u.experiment_group IN ('free_delivery', 'control') GROUP BY u.experiment_group;
