-- ============================================================================
-- 04_inventory_demand.sql
-- Inventory and demand analytics:
--   * Inventory turnover (per product and per category)
--   * Stockout frequency
--   * Weeks of supply / reorder-point breaches
--
-- Techniques: CTEs, aggregation, window functions for moving demand,
-- conditional aggregation for stockout counting.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 4.1  Inventory turnover per product
--      Turnover = COGS over the window / average inventory value.
--      COGS uses standard cost * units sold; inventory value uses the same
--      standard cost so the ratio is a clean units-based turnover.
-- ----------------------------------------------------------------------------
WITH cogs AS (
    SELECT
        sa.product_id,
        SUM(sa.units_sold * p.standard_cost) AS cogs_value
    FROM sales sa
    JOIN products p USING (product_id)
    GROUP BY sa.product_id
),
avg_inv AS (
    SELECT
        inv.product_id,
        AVG(inv.on_hand_units * p.standard_cost) AS avg_inventory_value
    FROM inventory_snapshots inv
    JOIN products p USING (product_id)
    GROUP BY inv.product_id
)
SELECT
    p.product_id,
    p.product_name,
    c.category_name,
    ROUND(cogs.cogs_value, 2)                                      AS cogs_value,
    ROUND(avg_inv.avg_inventory_value, 2)                          AS avg_inventory_value,
    ROUND(cogs.cogs_value / NULLIF(avg_inv.avg_inventory_value, 0), 2) AS inventory_turnover
FROM products p
JOIN categories c USING (category_id)
JOIN cogs      USING (product_id)
JOIN avg_inv   USING (product_id)
ORDER BY inventory_turnover ASC;     -- slow movers first (tie up cash)


-- ----------------------------------------------------------------------------
-- 4.2  Inventory turnover rolled up to category
-- ----------------------------------------------------------------------------
WITH product_flow AS (
    SELECT
        p.category_id,
        SUM(sa.units_sold * p.standard_cost) AS cogs_value
    FROM sales sa
    JOIN products p USING (product_id)
    GROUP BY p.category_id
),
product_inv AS (
    SELECT
        p.category_id,
        AVG(inv.on_hand_units * p.standard_cost) AS avg_inventory_value
    FROM inventory_snapshots inv
    JOIN products p USING (product_id)
    GROUP BY p.category_id
)
SELECT
    c.category_name,
    ROUND(pf.cogs_value / NULLIF(pi.avg_inventory_value, 0), 2) AS category_turnover
FROM categories c
JOIN product_flow pf ON pf.category_id = c.category_id
JOIN product_inv  pi ON pi.category_id = c.category_id
ORDER BY category_turnover DESC;


-- ----------------------------------------------------------------------------
-- 4.3  Stockout frequency per product
--      Share of weekly snapshots where on-hand hit zero.
-- ----------------------------------------------------------------------------
SELECT
    p.product_id,
    p.product_name,
    c.category_name,
    COUNT(*)                                                   AS weeks_observed,
    COUNT(*) FILTER (WHERE inv.on_hand_units = 0)              AS stockout_weeks,
    ROUND(
        COUNT(*) FILTER (WHERE inv.on_hand_units = 0)::numeric
        / COUNT(*) * 100, 1)                                   AS stockout_rate_pct
FROM inventory_snapshots inv
JOIN products p   USING (product_id)
JOIN categories c USING (category_id)
GROUP BY p.product_id, p.product_name, c.category_name
HAVING COUNT(*) FILTER (WHERE inv.on_hand_units = 0) > 0
ORDER BY stockout_rate_pct DESC;


-- ----------------------------------------------------------------------------
-- 4.4  Reorder-point health: latest snapshot vs. reorder point
--      Window function picks the most recent snapshot per product.
-- ----------------------------------------------------------------------------
WITH latest AS (
    SELECT
        inv.*,
        ROW_NUMBER() OVER (
            PARTITION BY inv.product_id
            ORDER BY inv.snapshot_date DESC
        ) AS rn
    FROM inventory_snapshots inv
)
SELECT
    p.product_name,
    c.category_name,
    l.snapshot_date         AS as_of,
    l.on_hand_units,
    l.reorder_point,
    CASE
        WHEN l.on_hand_units = 0                 THEN 'STOCKOUT'
        WHEN l.on_hand_units < l.reorder_point   THEN 'BELOW REORDER POINT'
        ELSE 'OK'
    END                     AS stock_status
FROM latest l
JOIN products p   USING (product_id)
JOIN categories c USING (category_id)
WHERE l.rn = 1
ORDER BY l.on_hand_units::numeric / NULLIF(l.reorder_point, 0) ASC;
