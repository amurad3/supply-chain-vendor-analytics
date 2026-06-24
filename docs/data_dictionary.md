# Data Dictionary

Eight related tables. Reference tables describe the *what* (suppliers,
categories, products); transactional tables record *events* (orders,
deliveries, inventory positions, sales). Primary keys are **bold**, foreign keys
are _italic_.

## `suppliers`
| Column | Type | Notes |
| --- | --- | --- |
| **supplier_id** | INTEGER | Primary key |
| supplier_name | TEXT | Standardized in cleaning (casing, whitespace, punctuation) |
| country | TEXT | Normalized country code |
| region | TEXT | North America / Europe / Asia |

## `categories`
| Column | Type | Notes |
| --- | --- | --- |
| **category_id** | INTEGER | Primary key |
| category_name | TEXT | 8 product categories |

## `products`
| Column | Type | Notes |
| --- | --- | --- |
| **product_id** | INTEGER | Primary key |
| product_name | TEXT | |
| _category_id_ | INTEGER | → `categories.category_id` |
| unit_of_measure | TEXT | EA / BOX / CASE / ROLL / KG |
| standard_cost | NUMERIC | Baseline cost; the benchmark for purchase price variance |
| weight_kg | NUMERIC | Per-unit weight; drives freight modeling |

## `supplier_products`
Many-to-many: which suppliers may provide which products.
| Column | Type | Notes |
| --- | --- | --- |
| **_supplier_id_** | INTEGER | → `suppliers.supplier_id` |
| **_product_id_** | INTEGER | → `products.product_id` |

## `purchase_orders`
| Column | Type | Notes |
| --- | --- | --- |
| **po_id** | INTEGER | Primary key |
| _supplier_id_ | INTEGER | → `suppliers.supplier_id` |
| order_date | DATE | When the PO was placed |
| expected_delivery_date | DATE | Supplier-quoted delivery (planning value) |
| actual_delivery_date | DATE | NULL while the order is open |
| ship_mode | TEXT | Ground / Air / Ocean / Express |
| freight_cost | NUMERIC | PO-level freight; missing values imputed to median in cleaning |
| status | TEXT | Open / Received |

## `purchase_order_lines`
| Column | Type | Notes |
| --- | --- | --- |
| **po_line_id** | INTEGER | Primary key |
| _po_id_ | INTEGER | → `purchase_orders.po_id` |
| _product_id_ | INTEGER | → `products.product_id` |
| order_quantity | INTEGER | Units ordered (negative source errors corrected in cleaning) |
| unit_cost | NUMERIC | Actual paid cost per unit (currency formatting stripped in cleaning) |
| received_quantity | INTEGER | Units received; NULL for open orders |
| defective_quantity | INTEGER | Units rejected/returned; NULL for open orders |

## `inventory_snapshots`
Weekly position per product.
| Column | Type | Notes |
| --- | --- | --- |
| **_product_id_** | INTEGER | → `products.product_id` |
| **snapshot_date** | DATE | Week ending |
| on_hand_units | INTEGER | Units in stock (0 = stockout) |
| reorder_point | INTEGER | Threshold that should trigger replenishment |

## `sales`
Weekly demand per product.
| Column | Type | Notes |
| --- | --- | --- |
| **sale_id** | INTEGER | Primary key |
| _product_id_ | INTEGER | → `products.product_id` |
| sale_week | DATE | Week ending |
| units_sold | INTEGER | Units of demand fulfilled |
| unit_price | NUMERIC | Selling price per unit |

---

## Metric definitions

| Metric | Definition |
| --- | --- |
| On-time delivery rate | share of received POs where `actual_delivery_date ≤ expected_delivery_date` |
| Lead time | `actual_delivery_date − order_date` (days), received POs only |
| Late-days | `max(actual − expected, 0)` summed across a supplier's POs |
| Defect rate | `Σ defective_quantity / Σ received_quantity` |
| Purchase price variance (PPV) | `Σ (unit_cost − standard_cost) × order_quantity`; positive = unfavorable |
| Freight per unit | PO freight allocated across PO units, averaged per supplier |
| Inventory turnover | `COGS / average inventory value`, using standard cost |
| Stockout frequency | share of weekly snapshots with `on_hand_units = 0` |
| Composite score | weighted blend (on-time 0.35, defect 0.25, lead time 0.20, freight 0.20), each metric min-max normalized 0–100 |
| Grade | A ≥ 85, B ≥ 75, C ≥ 60, else D |
