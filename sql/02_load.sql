-- ============================================================================
-- 02_load.sql
-- Loads the cleaned, validated CSVs from data/processed/ into the schema.
--
-- Uses psql's \copy (client-side) so it works without server-side file access
-- or superuser privileges. Run from the PROJECT ROOT so the relative paths
-- resolve:
--
--     psql -d supplychain -f sql/02_load.sql
--
-- Order matters: parents before children to satisfy foreign keys.
-- ============================================================================

\copy suppliers          FROM 'data/processed/suppliers.csv'            WITH (FORMAT csv, HEADER true);
\copy categories         FROM 'data/processed/categories.csv'           WITH (FORMAT csv, HEADER true);
\copy products           FROM 'data/processed/products.csv'             WITH (FORMAT csv, HEADER true);
\copy supplier_products  FROM 'data/processed/supplier_products.csv'     WITH (FORMAT csv, HEADER true);
\copy purchase_orders    FROM 'data/processed/purchase_orders.csv'       WITH (FORMAT csv, HEADER true);
\copy purchase_order_lines FROM 'data/processed/purchase_order_lines.csv' WITH (FORMAT csv, HEADER true);
\copy inventory_snapshots FROM 'data/processed/inventory_snapshots.csv'  WITH (FORMAT csv, HEADER true);
\copy sales              FROM 'data/processed/sales.csv'                 WITH (FORMAT csv, HEADER true);

-- Quick row-count sanity check after loading.
SELECT 'suppliers'            AS table_name, COUNT(*) AS rows FROM suppliers
UNION ALL SELECT 'categories',            COUNT(*) FROM categories
UNION ALL SELECT 'products',              COUNT(*) FROM products
UNION ALL SELECT 'supplier_products',     COUNT(*) FROM supplier_products
UNION ALL SELECT 'purchase_orders',       COUNT(*) FROM purchase_orders
UNION ALL SELECT 'purchase_order_lines',  COUNT(*) FROM purchase_order_lines
UNION ALL SELECT 'inventory_snapshots',   COUNT(*) FROM inventory_snapshots
UNION ALL SELECT 'sales',                 COUNT(*) FROM sales;
