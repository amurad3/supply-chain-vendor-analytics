-- ============================================================================
-- 06_cost_and_delay_analysis.sql
-- Two narrative-driving analyses:
--   A) Products whose unit cost is trending UP over time
--   B) Suppliers responsible for the most delivery delay
--
-- Techniques: window functions (LAG, FIRST_VALUE / LAST_VALUE, AVG OVER),
-- date_trunc bucketing, ranking, conditional aggregation.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- A.1  Quarter-over-quarter unit-cost change per product (LAG)
--      Shows the trajectory; the final row per product is the latest quarter.
-- ----------------------------------------------------------------------------
WITH quarterly_cost AS (
    SELECT
        pol.product_id,
        date_trunc('quarter', po.order_date)::date AS quarter,
        AVG(pol.unit_cost)                         AS avg_unit_cost
    FROM purchase_order_lines pol
    JOIN purchase_orders po USING (po_id)
    GROUP BY pol.product_id, date_trunc('quarter', po.order_date)
)
SELECT
    p.product_name,
    c.category_name,
    qc.quarter,
    ROUND(qc.avg_unit_cost, 2)                                          AS avg_unit_cost,
    ROUND(LAG(qc.avg_unit_cost) OVER w, 2)                              AS prev_quarter_cost,
    ROUND(qc.avg_unit_cost - LAG(qc.avg_unit_cost) OVER w, 2)          AS qoq_change,
    ROUND(
        (qc.avg_unit_cost - LAG(qc.avg_unit_cost) OVER w)
        / NULLIF(LAG(qc.avg_unit_cost) OVER w, 0) * 100, 1)            AS qoq_change_pct
FROM quarterly_cost qc
JOIN products p   USING (product_id)
JOIN categories c USING (category_id)
WINDOW w AS (PARTITION BY qc.product_id ORDER BY qc.quarter)
ORDER BY p.product_name, qc.quarter;


-- ----------------------------------------------------------------------------
-- A.2  Products with the largest first-quarter vs. latest-quarter increase
--      FIRST_VALUE / LAST_VALUE pull the endpoints of each product's series.
-- ----------------------------------------------------------------------------
WITH quarterly_cost AS (
    SELECT
        pol.product_id,
        date_trunc('quarter', po.order_date)::date AS quarter,
        AVG(pol.unit_cost)                         AS avg_unit_cost
    FROM purchase_order_lines pol
    JOIN purchase_orders po USING (po_id)
    GROUP BY pol.product_id, date_trunc('quarter', po.order_date)
),
endpoints AS (
    SELECT DISTINCT
        product_id,
        FIRST_VALUE(avg_unit_cost) OVER w AS first_cost,
        LAST_VALUE(avg_unit_cost)  OVER w AS last_cost
    FROM quarterly_cost
    WINDOW w AS (
        PARTITION BY product_id ORDER BY quarter
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    )
)
SELECT
    RANK() OVER (ORDER BY (last_cost - first_cost) / NULLIF(first_cost, 0) DESC) AS cost_increase_rank,
    p.product_name,
    c.category_name,
    ROUND(e.first_cost, 2)                                       AS first_cost,
    ROUND(e.last_cost, 2)                                        AS last_cost,
    ROUND((e.last_cost - e.first_cost) / NULLIF(e.first_cost, 0) * 100, 1) AS pct_change
FROM endpoints e
JOIN products p   USING (product_id)
JOIN categories c USING (category_id)
WHERE e.last_cost > e.first_cost
ORDER BY pct_change DESC
LIMIT 15;


-- ----------------------------------------------------------------------------
-- B.1  Suppliers creating the most delay
--      Ranks by total late-days and shows each supplier's share of all delay.
-- ----------------------------------------------------------------------------
WITH late AS (
    SELECT
        po.supplier_id,
        COUNT(*)                                              AS delivered_orders,
        COUNT(*) FILTER (
            WHERE po.actual_delivery_date > po.expected_delivery_date) AS late_orders,
        SUM(GREATEST(po.actual_delivery_date - po.expected_delivery_date, 0)) AS total_late_days,
        AVG(GREATEST(po.actual_delivery_date - po.expected_delivery_date, 0)) AS avg_late_days
    FROM purchase_orders po
    WHERE po.actual_delivery_date IS NOT NULL
    GROUP BY po.supplier_id
)
SELECT
    RANK() OVER (ORDER BY total_late_days DESC)              AS delay_rank,
    s.supplier_name,
    l.delivered_orders,
    l.late_orders,
    ROUND(l.late_orders::numeric / l.delivered_orders * 100, 1) AS late_order_pct,
    l.total_late_days,
    ROUND(l.avg_late_days, 1)                                AS avg_late_days,
    ROUND(
        l.total_late_days::numeric
        / SUM(l.total_late_days) OVER () * 100, 1)           AS share_of_total_delay_pct
FROM late l
JOIN suppliers s USING (supplier_id)
ORDER BY total_late_days DESC;
