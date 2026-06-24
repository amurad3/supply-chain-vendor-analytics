-- ============================================================================
-- 05_supplier_scorecard.sql
-- Builds a weighted supplier scorecard and ranks vendors.
--
-- Each raw metric is normalized to a 0-100 score with a window MIN()/MAX()
-- OVER () so that "lower is better" metrics (lead time, defect rate, freight)
-- are inverted. The composite is a weighted blend, then RANK() and NTILE()
-- partition suppliers into performance tiers.
--
-- Weights (mirror python/analytics.py):
--   on-time 0.35 | defect 0.25 | lead time 0.20 | freight/price 0.20
--
-- Techniques: multiple CTEs, window functions (MIN/MAX OVER, RANK, NTILE),
-- conditional aggregation, FILTER.
-- ============================================================================

CREATE OR REPLACE VIEW v_supplier_metrics AS
WITH delivered AS (
    SELECT
        supplier_id,
        po_id,
        (actual_delivery_date - order_date)                  AS lead_time_days,
        (actual_delivery_date <= expected_delivery_date)     AS is_on_time,
        GREATEST(actual_delivery_date - expected_delivery_date, 0) AS late_days
    FROM purchase_orders
    WHERE actual_delivery_date IS NOT NULL
),
delivery_metrics AS (
    SELECT
        supplier_id,
        COUNT(*)                                              AS delivered_orders,
        AVG(CASE WHEN is_on_time THEN 1 ELSE 0 END) * 100     AS on_time_rate,
        AVG(lead_time_days)                                   AS avg_lead_time,
        COUNT(*) FILTER (WHERE NOT is_on_time)                AS late_orders,
        SUM(late_days)                                        AS total_late_days
    FROM delivered
    GROUP BY supplier_id
),
quality_metrics AS (
    SELECT
        po.supplier_id,
        SUM(pol.defective_quantity)::numeric
            / NULLIF(SUM(pol.received_quantity), 0) * 100     AS defect_rate
    FROM purchase_order_lines pol
    JOIN purchase_orders po USING (po_id)
    WHERE pol.received_quantity IS NOT NULL
    GROUP BY po.supplier_id
),
freight_metrics AS (
    SELECT
        po.supplier_id,
        SUM(po.freight_cost) / NULLIF(SUM(line_units.total_units), 0) AS freight_per_unit
    FROM purchase_orders po
    JOIN (
        SELECT po_id, SUM(order_quantity) AS total_units
        FROM purchase_order_lines GROUP BY po_id
    ) line_units USING (po_id)
    GROUP BY po.supplier_id
),
spend_metrics AS (
    SELECT
        po.supplier_id,
        SUM(pol.unit_cost * pol.order_quantity)                       AS total_spend,
        SUM((pol.unit_cost - p.standard_cost) * pol.order_quantity)   AS purchase_price_variance
    FROM purchase_order_lines pol
    JOIN purchase_orders po USING (po_id)
    JOIN products p         USING (product_id)
    GROUP BY po.supplier_id
)
SELECT
    s.supplier_id,
    s.supplier_name,
    s.country,
    s.region,
    dm.delivered_orders,
    ROUND(dm.on_time_rate, 1)        AS on_time_rate_pct,
    ROUND(dm.avg_lead_time, 1)       AS avg_lead_time_days,
    dm.late_orders,
    dm.total_late_days,
    ROUND(qm.defect_rate, 2)         AS defect_rate_pct,
    ROUND(fm.freight_per_unit, 3)    AS freight_per_unit,
    ROUND(sm.total_spend, 2)         AS total_spend,
    ROUND(sm.purchase_price_variance, 2) AS purchase_price_variance
FROM suppliers s
LEFT JOIN delivery_metrics dm USING (supplier_id)
LEFT JOIN quality_metrics  qm USING (supplier_id)
LEFT JOIN freight_metrics  fm USING (supplier_id)
LEFT JOIN spend_metrics    sm USING (supplier_id);


-- ----------------------------------------------------------------------------
-- The scorecard: normalize each metric 0-100 (inverting "lower is better"),
-- blend with weights, rank, and grade.
-- ----------------------------------------------------------------------------
WITH normalized AS (
    SELECT
        m.*,
        -- on-time: higher is better
        (on_time_rate_pct - MIN(on_time_rate_pct) OVER ())
            / NULLIF(MAX(on_time_rate_pct) OVER () - MIN(on_time_rate_pct) OVER (), 0) * 100 AS s_on_time,
        -- defect rate: lower is better -> invert
        (1 - (defect_rate_pct - MIN(defect_rate_pct) OVER ())
            / NULLIF(MAX(defect_rate_pct) OVER () - MIN(defect_rate_pct) OVER (), 0)) * 100 AS s_defect,
        -- lead time: lower is better -> invert
        (1 - (avg_lead_time_days - MIN(avg_lead_time_days) OVER ())
            / NULLIF(MAX(avg_lead_time_days) OVER () - MIN(avg_lead_time_days) OVER (), 0)) * 100 AS s_lead,
        -- freight per unit: lower is better -> invert
        (1 - (freight_per_unit - MIN(freight_per_unit) OVER ())
            / NULLIF(MAX(freight_per_unit) OVER () - MIN(freight_per_unit) OVER (), 0)) * 100 AS s_freight
    FROM v_supplier_metrics m
),
scored AS (
    SELECT
        supplier_id,
        supplier_name,
        country,
        region,
        on_time_rate_pct,
        avg_lead_time_days,
        defect_rate_pct,
        freight_per_unit,
        total_spend,
        total_late_days,
        ROUND(
            0.35 * s_on_time
          + 0.25 * s_defect
          + 0.20 * s_lead
          + 0.20 * s_freight, 1) AS composite_score
    FROM normalized
)
SELECT
    RANK()  OVER (ORDER BY composite_score DESC)              AS score_rank,
    supplier_name,
    on_time_rate_pct,
    avg_lead_time_days,
    defect_rate_pct,
    freight_per_unit,
    total_spend,
    composite_score,
    CASE
        WHEN composite_score >= 85 THEN 'A'
        WHEN composite_score >= 75 THEN 'B'
        WHEN composite_score >= 60 THEN 'C'
        ELSE 'D'
    END                                                       AS grade,
    NTILE(4) OVER (ORDER BY composite_score DESC)             AS performance_quartile
FROM scored
ORDER BY composite_score DESC;
