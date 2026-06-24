# Data Quality Report

_Generated: 2026-06-24 13:05_

This report documents every cleaning and validation action applied when
transforming the raw source exports into analysis-ready tables.

## `suppliers`

| Check | Count |
| --- | ---: |
| names standardized | 10 |
| country codes normalized | 6 |
| rows in | 15 |
| rows out | 15 |

## `categories`

| Check | Count |
| --- | ---: |
| rows out | 8 |

## `products`

| Check | Count |
| --- | ---: |
| nonpositive standard cost | 0 |
| rows out | 62 |
| orphan category fk dropped | 0 |

## `supplier_products`

| Check | Count |
| --- | ---: |
| rows out | 120 |
| orphan fk dropped | 0 |

## `purchase_orders`

| Check | Count |
| --- | ---: |
| exact duplicates removed | 12 |
| missing freight costs | 57 |
| actual before order nullified | 0 |
| rows out | 1800 |
| orphan supplier fk dropped | 0 |

## `purchase_order_lines`

| Check | Count |
| --- | ---: |
| exact duplicates removed | 0 |
| negative quantities corrected | 10 |
| rows out | 4427 |
| orphan fk dropped | 0 |

## `inventory_snapshots`

| Check | Count |
| --- | ---: |
| rows out | 7812 |
| orphan product fk dropped | 0 |

## `sales`

| Check | Count |
| --- | ---: |
| rows out | 7812 |
| orphan product fk dropped | 0 |
