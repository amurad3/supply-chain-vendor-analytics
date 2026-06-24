"""
clean_validate.py
-----------------
Cleans and validates the raw supply-chain source files produced by
`generate_raw_data.py` and writes analysis-ready tables to data/processed/.

Responsibilities
  1. Parse mixed date formats into ISO dates.
  2. Strip currency formatting ("$1,234.50" -> 1234.50).
  3. Standardize supplier names and country codes.
  4. Remove exact duplicate rows.
  5. Repair / flag out-of-range values (negative quantities, etc.).
  6. Enforce referential integrity (every FK resolves to a parent row).
  7. Emit a data-quality report (Markdown + JSON) documenting every fix.

The processed files are what the PostgreSQL loader (sql/02_load.sql) ingests and
what the analytics step consumes, so this is the single source of truth for
"clean" data.
"""

from __future__ import annotations

import json
import os
from datetime import datetime

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW_DIR = os.path.join(ROOT, "data", "raw")
PROC_DIR = os.path.join(ROOT, "data", "processed")
REPORT_DIR = os.path.join(ROOT, "reports")

# Tracks every cleaning action for the data-quality report.
AUDIT: dict[str, dict] = {}


def log(table: str, key: str, value):
    AUDIT.setdefault(table, {})[key] = value


# --------------------------------------------------------------------------- #
# Parsing helpers
# --------------------------------------------------------------------------- #
def parse_date(value):
    """Parse the several date formats present in the raw files into a date."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return pd.NaT
    s = str(value).strip()
    if s == "" or s.lower() in {"nan", "nat", "none"}:
        return pd.NaT
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%b %d %Y", "%B %d %Y"):
        try:
            return pd.Timestamp(datetime.strptime(s, fmt).date())
        except ValueError:
            continue
    # Last resort: let pandas infer.
    parsed = pd.to_datetime(s, errors="coerce")
    return parsed


def parse_money(value):
    """Strip currency symbols / thousands separators -> float (NaN if blank)."""
    if value is None:
        return np.nan
    s = str(value).strip()
    if s == "" or s.lower() in {"nan", "none"}:
        return np.nan
    s = s.replace("$", "").replace(",", "").replace("USD", "").strip()
    try:
        return float(s)
    except ValueError:
        return np.nan


# --------------------------------------------------------------------------- #
# Reference tables
# --------------------------------------------------------------------------- #
COUNTRY_MAP = {
    "usa": "USA",
    "us": "USA",
    "u.s.a.": "USA",
    "united states": "USA",
}


def clean_suppliers() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(RAW_DIR, "suppliers.csv"))
    before = len(df)

    # Standardize names: collapse internal whitespace, strip, drop trailing dots.
    original_names = df["supplier_name"].astype(str)
    cleaned_names = (
        original_names.str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .str.rstrip(".")
        .str.title()  # normalize inconsistent casing (e.g. "LUMEN OFFICE SUPPLY")
    )
    log("suppliers", "names_standardized", int((original_names != cleaned_names).sum()))
    df["supplier_name"] = cleaned_names

    # Standardize country codes.
    fixed_countries = df["country"].astype(str).str.strip().str.lower().map(COUNTRY_MAP)
    n_country_fixed = int(fixed_countries.notna().sum())
    df["country"] = fixed_countries.fillna(df["country"])
    log("suppliers", "country_codes_normalized", n_country_fixed)

    df = df.drop_duplicates(subset=["supplier_id"]).reset_index(drop=True)
    log("suppliers", "rows_in", before)
    log("suppliers", "rows_out", len(df))
    return df


def clean_categories() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(RAW_DIR, "categories.csv")).drop_duplicates()
    log("categories", "rows_out", len(df))
    return df


def clean_products() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(RAW_DIR, "products.csv")).drop_duplicates()
    # Standard cost must be positive.
    bad = df["standard_cost"] <= 0
    log("products", "nonpositive_standard_cost", int(bad.sum()))
    df = df[~bad].reset_index(drop=True)
    log("products", "rows_out", len(df))
    return df


def clean_supplier_products() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(RAW_DIR, "supplier_products.csv")).drop_duplicates()
    log("supplier_products", "rows_out", len(df))
    return df


# --------------------------------------------------------------------------- #
# Transactional tables
# --------------------------------------------------------------------------- #
def clean_purchase_orders() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(RAW_DIR, "purchase_orders.csv"), dtype=str)
    before = len(df)

    # Remove exact duplicates introduced in the raw export.
    df = df.drop_duplicates()
    log("purchase_orders", "exact_duplicates_removed", before - len(df))

    # Parse dates.
    for col in ["order_date", "expected_delivery_date", "actual_delivery_date"]:
        df[col] = df[col].map(parse_date)

    # Parse freight money.
    df["freight_cost"] = df["freight_cost"].map(parse_money)
    missing_freight = int(df["freight_cost"].isna().sum())
    log("purchase_orders", "missing_freight_costs", missing_freight)
    # Impute missing freight with the median freight (documented choice).
    median_freight = df["freight_cost"].median()
    df["freight_cost"] = df["freight_cost"].fillna(round(median_freight, 2))

    # Standardize status casing.
    df["status"] = df["status"].astype(str).str.strip().str.capitalize()

    # Types.
    df["po_id"] = df["po_id"].astype(int)
    df["supplier_id"] = df["supplier_id"].astype(int)

    # Validate: actual delivery should not precede order date.
    bad_dates = (
        df["actual_delivery_date"].notna()
        & (df["actual_delivery_date"] < df["order_date"])
    )
    log("purchase_orders", "actual_before_order_nullified", int(bad_dates.sum()))
    df.loc[bad_dates, "actual_delivery_date"] = pd.NaT

    log("purchase_orders", "rows_out", len(df))
    return df.reset_index(drop=True)


def clean_lines() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(RAW_DIR, "purchase_order_lines.csv"), dtype=str)
    before = len(df)
    df = df.drop_duplicates()
    log("purchase_order_lines", "exact_duplicates_removed", before - len(df))

    df["po_line_id"] = df["po_line_id"].astype(int)
    df["po_id"] = df["po_id"].astype(int)
    df["product_id"] = df["product_id"].astype(int)
    df["order_quantity"] = pd.to_numeric(df["order_quantity"], errors="coerce")
    df["unit_cost"] = df["unit_cost"].map(parse_money)

    # received / defective may be blank for open orders. Use pandas nullable
    # Int64 so whole numbers serialize as "229" (not "229.0") while open orders
    # stay blank -- otherwise the INTEGER columns fail to COPY into PostgreSQL.
    df["received_quantity"] = pd.to_numeric(df["received_quantity"], errors="coerce").astype("Int64")
    df["defective_quantity"] = pd.to_numeric(df["defective_quantity"], errors="coerce").astype("Int64")

    # Negative order quantities are data-entry sign errors -> take absolute value.
    neg = df["order_quantity"] < 0
    log("purchase_order_lines", "negative_quantities_corrected", int(neg.sum()))
    df.loc[neg, "order_quantity"] = df.loc[neg, "order_quantity"].abs()

    df["order_quantity"] = df["order_quantity"].astype(int)
    log("purchase_order_lines", "rows_out", len(df))
    return df.reset_index(drop=True)


def clean_inventory() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(RAW_DIR, "inventory_snapshots.csv")).drop_duplicates()
    df["snapshot_date"] = df["snapshot_date"].map(parse_date)
    df["on_hand_units"] = df["on_hand_units"].clip(lower=0)
    log("inventory_snapshots", "rows_out", len(df))
    return df.reset_index(drop=True)


def clean_sales() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(RAW_DIR, "sales.csv")).drop_duplicates()
    df["sale_week"] = df["sale_week"].map(parse_date)
    df["units_sold"] = df["units_sold"].clip(lower=0)
    log("sales", "rows_out", len(df))
    return df.reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Referential integrity
# --------------------------------------------------------------------------- #
def enforce_referential_integrity(tables: dict[str, pd.DataFrame]):
    sup_ids = set(tables["suppliers"]["supplier_id"])
    cat_ids = set(tables["categories"]["category_id"])
    prod_ids = set(tables["products"]["product_id"])
    po_ids = set(tables["purchase_orders"]["po_id"])

    # products -> categories
    p = tables["products"]
    bad = ~p["category_id"].isin(cat_ids)
    log("products", "orphan_category_fk_dropped", int(bad.sum()))
    tables["products"] = p[~bad]

    # supplier_products -> suppliers, products
    sp = tables["supplier_products"]
    bad = ~sp["supplier_id"].isin(sup_ids) | ~sp["product_id"].isin(prod_ids)
    log("supplier_products", "orphan_fk_dropped", int(bad.sum()))
    tables["supplier_products"] = sp[~bad]

    # purchase_orders -> suppliers
    po = tables["purchase_orders"]
    bad = ~po["supplier_id"].isin(sup_ids)
    log("purchase_orders", "orphan_supplier_fk_dropped", int(bad.sum()))
    tables["purchase_orders"] = po[~bad]
    po_ids = set(tables["purchase_orders"]["po_id"])

    # lines -> purchase_orders, products
    ln = tables["purchase_order_lines"]
    bad = ~ln["po_id"].isin(po_ids) | ~ln["product_id"].isin(prod_ids)
    log("purchase_order_lines", "orphan_fk_dropped", int(bad.sum()))
    tables["purchase_order_lines"] = ln[~bad]

    # inventory / sales -> products
    for t in ["inventory_snapshots", "sales"]:
        d = tables[t]
        bad = ~d["product_id"].isin(prod_ids)
        log(t, "orphan_product_fk_dropped", int(bad.sum()))
        tables[t] = d[~bad]

    return tables


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def write_report():
    os.makedirs(REPORT_DIR, exist_ok=True)
    with open(os.path.join(REPORT_DIR, "data_quality_report.json"), "w") as f:
        json.dump(AUDIT, f, indent=2)

    lines = [
        "# Data Quality Report",
        "",
        f"_Generated: {datetime.now():%Y-%m-%d %H:%M}_",
        "",
        "This report documents every cleaning and validation action applied when",
        "transforming the raw source exports into analysis-ready tables.",
        "",
    ]
    for table, actions in AUDIT.items():
        lines.append(f"## `{table}`")
        lines.append("")
        lines.append("| Check | Count |")
        lines.append("| --- | ---: |")
        for k, v in actions.items():
            lines.append(f"| {k.replace('_', ' ')} | {v} |")
        lines.append("")
    with open(os.path.join(REPORT_DIR, "data_quality_report.md"), "w") as f:
        f.write("\n".join(lines))


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main():
    os.makedirs(PROC_DIR, exist_ok=True)

    tables = {
        "suppliers": clean_suppliers(),
        "categories": clean_categories(),
        "products": clean_products(),
        "supplier_products": clean_supplier_products(),
        "purchase_orders": clean_purchase_orders(),
        "purchase_order_lines": clean_lines(),
        "inventory_snapshots": clean_inventory(),
        "sales": clean_sales(),
    }

    tables = enforce_referential_integrity(tables)

    # Write processed tables with ISO dates.
    for name, df in tables.items():
        out = df.copy()
        for col in out.columns:
            if pd.api.types.is_datetime64_any_dtype(out[col]):
                out[col] = out[col].dt.strftime("%Y-%m-%d")
        out.to_csv(os.path.join(PROC_DIR, f"{name}.csv"), index=False)

    write_report()

    print("Cleaned tables written to", PROC_DIR)
    for name, df in tables.items():
        print(f"  {name:<22} {len(df):>6} rows")
    print("\nData-quality report -> reports/data_quality_report.md")


if __name__ == "__main__":
    main()
