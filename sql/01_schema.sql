-- ============================================================================
-- 01_schema.sql
-- Relational schema for the Supply Chain & Vendor Performance Analytics project.
--
-- Design notes
--   * Eight related tables: reference data (suppliers, categories, products,
--     supplier_products) plus transactional data (purchase_orders,
--     purchase_order_lines, inventory_snapshots, sales).
--   * Foreign keys enforce referential integrity that the Python step also
--     validates, so the database stays consistent even if loaded independently.
--   * Generated/derived columns (lead time, line extended cost) are computed in
--     the analysis queries rather than stored, to keep the base tables clean.
--
-- Target: PostgreSQL 13+
-- Run:    psql -d supplychain -f sql/01_schema.sql
-- ============================================================================

DROP TABLE IF EXISTS sales              CASCADE;
DROP TABLE IF EXISTS inventory_snapshots CASCADE;
DROP TABLE IF EXISTS purchase_order_lines CASCADE;
DROP TABLE IF EXISTS purchase_orders    CASCADE;
DROP TABLE IF EXISTS supplier_products  CASCADE;
DROP TABLE IF EXISTS products           CASCADE;
DROP TABLE IF EXISTS categories         CASCADE;
DROP TABLE IF EXISTS suppliers          CASCADE;

-- ---------------------------------------------------------------------------
-- Reference tables
-- ---------------------------------------------------------------------------
CREATE TABLE suppliers (
    supplier_id    INTEGER     PRIMARY KEY,
    supplier_name  TEXT        NOT NULL,
    country        TEXT,
    region         TEXT
);

CREATE TABLE categories (
    category_id    INTEGER     PRIMARY KEY,
    category_name  TEXT        NOT NULL
);

CREATE TABLE products (
    product_id      INTEGER    PRIMARY KEY,
    product_name    TEXT       NOT NULL,
    category_id     INTEGER    NOT NULL REFERENCES categories (category_id),
    unit_of_measure TEXT,
    standard_cost   NUMERIC(12, 2) NOT NULL CHECK (standard_cost > 0),
    weight_kg       NUMERIC(10, 2)
);

-- Which suppliers are approved to provide which products (many-to-many).
CREATE TABLE supplier_products (
    supplier_id    INTEGER     NOT NULL REFERENCES suppliers (supplier_id),
    product_id     INTEGER     NOT NULL REFERENCES products (product_id),
    PRIMARY KEY (supplier_id, product_id)
);

-- ---------------------------------------------------------------------------
-- Transactional tables
-- ---------------------------------------------------------------------------
CREATE TABLE purchase_orders (
    po_id                   INTEGER PRIMARY KEY,
    supplier_id             INTEGER NOT NULL REFERENCES suppliers (supplier_id),
    order_date              DATE    NOT NULL,
    expected_delivery_date  DATE,
    actual_delivery_date    DATE,            -- NULL while the order is open
    ship_mode               TEXT,
    freight_cost            NUMERIC(12, 2) CHECK (freight_cost >= 0),
    status                  TEXT,
    CHECK (expected_delivery_date >= order_date),
    CHECK (actual_delivery_date IS NULL OR actual_delivery_date >= order_date)
);

CREATE TABLE purchase_order_lines (
    po_line_id          INTEGER PRIMARY KEY,
    po_id               INTEGER NOT NULL REFERENCES purchase_orders (po_id),
    product_id          INTEGER NOT NULL REFERENCES products (product_id),
    order_quantity      INTEGER NOT NULL CHECK (order_quantity > 0),
    unit_cost           NUMERIC(12, 2) NOT NULL CHECK (unit_cost >= 0),
    received_quantity   INTEGER CHECK (received_quantity >= 0),
    defective_quantity  INTEGER CHECK (defective_quantity >= 0)
);

CREATE TABLE inventory_snapshots (
    product_id      INTEGER NOT NULL REFERENCES products (product_id),
    snapshot_date   DATE    NOT NULL,
    on_hand_units   INTEGER NOT NULL CHECK (on_hand_units >= 0),
    reorder_point   INTEGER,
    PRIMARY KEY (product_id, snapshot_date)
);

CREATE TABLE sales (
    sale_id      INTEGER PRIMARY KEY,
    product_id   INTEGER NOT NULL REFERENCES products (product_id),
    sale_week    DATE    NOT NULL,
    units_sold   INTEGER NOT NULL CHECK (units_sold >= 0),
    unit_price   NUMERIC(12, 2)
);

-- ---------------------------------------------------------------------------
-- Indexes to support the analytical joins / filters
-- ---------------------------------------------------------------------------
CREATE INDEX idx_po_supplier        ON purchase_orders (supplier_id);
CREATE INDEX idx_po_order_date       ON purchase_orders (order_date);
CREATE INDEX idx_pol_po              ON purchase_order_lines (po_id);
CREATE INDEX idx_pol_product         ON purchase_order_lines (product_id);
CREATE INDEX idx_inv_product_date    ON inventory_snapshots (product_id, snapshot_date);
CREATE INDEX idx_sales_product_week  ON sales (product_id, sale_week);
