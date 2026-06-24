-- ============================================================================
-- 03_supplier_performance.sql
-- Core supplier-performance metrics:
--   * On-time delivery rate
--   * Average lead time
--   * Defect rate
--   * Purchase price variance (PPV)
--   * Freight cost per unit
--
-- Techniques: CTEs, conditional aggregation (FILTER), joins across the
-- order / line / product tables. Closed (received) orders only for delivery
-- and quality metrics; open orders have no actual delivery date.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 3.1  On-time delivery rate and average lead time, per supplier
-- ----------------------------------------------------------------------------
WITH delivered AS (
    SELECT
        po.supplier_id,
        po.po_id,
        (po.actual_delivery_date - po.order_date)             AS lead_time_days,
        (po.actual_delivery_date <= po.expected_delivery_date) AS is_on_time,
        GREATEST(po.actual_delivery_date - po.expected_delivery_date, 0) AS late_days
    FROM purchase_orders po
    WHERE po.actual_delivery_date IS NOT NULL          -- closed orders only
)
SELECT
    s.supplier_id,
    s.supplier_name,
    COUNT(*)                                              AS delivered_orders,
    ROUND(AVG(CASE WHEN d.is_on_time THEN 1 ELSE 0 END) * 100, 1) AS on_time_rate_pct,
    ROUND(AVG(d.lead_time_days), 1)                       AS avg_lead_time_days,
    COUNT(*) FILTER (WHERE NOT d.is_on_time)              AS late_orders,
    SUM(d.late_days)                                      AS total_late_days
FROM delivered d
JOIN suppliers s USING (supplier_id)
GROUP BY s.supplier_id, s.supplier_name
ORDER BY on_time_rate_pct DESC;


-- ----------------------------------------------------------------------------
-- 3.2  Defect rate per supplier (defective units / received units)
-- ----------------------------------------------------------------------------
SELECT
    s.supplier_id,
    s.supplier_name,
    SUM(pol.received_quantity)                            AS units_received,
    SUM(pol.defective_quantity)                           AS units_defective,
    ROUND(
        SUM(pol.defective_quantity)::numeric
        / NULLIF(SUM(pol.received_quantity), 0) * 100, 2) AS defect_rate_pct
FROM purchase_order_lines pol
JOIN purchase_orders po USING (po_id)
JOIN suppliers s USING (supplier_id)
WHERE pol.received_quantity IS NOT NULL
GROUP BY s.supplier_id, s.supplier_name
ORDER BY defect_rate_pct DESC;


-- ----------------------------------------------------------------------------
-- 3.3  Purchase price variance (PPV) per supplier
--      PPV = (actual unit cost - standard cost) * order quantity
--      Positive PPV = paying above the standard cost (unfavorable).
-- ----------------------------------------------------------------------------
SELECT
    s.supplier_id,
    s.supplier_name,
    ROUND(SUM(pol.unit_cost * pol.order_quantity), 2)         AS actual_spend,
    ROUND(SUM(p.standard_cost * pol.order_quantity), 2)       AS standard_spend,
    ROUND(SUM((pol.unit_cost - p.standard_cost) * pol.order_quantity), 2) AS purchase_price_variance,
    ROUND(
        SUM((pol.unit_cost - p.standard_cost) * pol.order_quantity)
        / NULLIF(SUM(p.standard_cost * pol.order_quantity), 0) * 100, 1)  AS ppv_pct
FROM purchase_order_lines pol
JOIN purchase_orders po USING (po_id)
JOIN products p          USING (product_id)
JOIN suppliers s         ON s.supplier_id = po.supplier_id
GROUP BY s.supplier_id, s.supplier_name
ORDER BY purchase_price_variance DESC;


-- ----------------------------------------------------------------------------
-- 3.4  Freight cost per unit, per supplier
--      Allocate each PO's freight across the units on that PO, then average.
-- ----------------------------------------------------------------------------
WITH po_units AS (
    SELECT po_id, SUM(order_quantity) AS total_units
    FROM purchase_order_lines
    GROUP BY po_id
)
SELECT
    s.supplier_id,
    s.supplier_name,
    ROUND(SUM(po.freight_cost), 2)                          AS total_freight,
    SUM(pu.total_units)                                     AS total_units,
    ROUND(SUM(po.freight_cost) / NULLIF(SUM(pu.total_units), 0), 3) AS freight_per_unit
FROM purchase_orders po
JOIN po_units pu  USING (po_id)
JOIN suppliers s  USING (supplier_id)
GROUP BY s.supplier_id, s.supplier_name
ORDER BY freight_per_unit DESC;
