"""
generate_raw_data.py
---------------------
Generates a realistic but synthetic set of supply-chain *source* files for the
Supply Chain & Vendor Performance Analytics project.

The data is intentionally "messy" the way real exports from an ERP / supplier
portal usually are:

  * Supplier names with inconsistent casing, trailing spaces, and punctuation
  * Mixed date formats (YYYY-MM-DD, MM/DD/YYYY, "Jan 5 2024")
  * Currency values stored as strings ("$1,234.50")
  * Missing freight costs and missing actual-delivery dates (open orders)
  * A handful of duplicate rows and out-of-range values (negative quantities)

`clean_validate.py` is responsible for turning these raw files into clean,
validated tables. Keeping the messiness here makes the cleaning step a genuine
piece of work rather than a formality.

Output: data/raw/*.csv
Reproducible: fixed random seed.
"""

from __future__ import annotations

import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW_DIR = os.path.join(ROOT, "data", "raw")

START_DATE = date(2024, 1, 1)
END_DATE = date(2026, 5, 31)   # "today" in the project narrative is mid-2026
WEEKS = pd.date_range(START_DATE, END_DATE, freq="W-MON")


# --------------------------------------------------------------------------- #
# Reference data: suppliers, categories, products
# --------------------------------------------------------------------------- #
def build_suppliers() -> pd.DataFrame:
    """Each supplier carries a latent performance profile so that the downstream
    analytics produce meaningful, defensible differences between vendors."""
    suppliers = [
        # name, country, region, on_time_prob, lead_mean, lead_sd, defect_rate, price_index, cost_drift, freight_factor
        ("Aurora Components",      "USA",     "North America", 0.94,  9,  2.0, 0.008, 0.98, 0.000, 0.90),
        ("Brightway Industrial",   "USA",     "North America", 0.88, 12,  3.0, 0.015, 1.02, 0.010, 1.00),
        ("Cascade Supply Co",      "Canada",  "North America", 0.91, 11,  2.5, 0.012, 1.00, 0.005, 0.95),
        ("Dongfeng Manufacturing", "China",   "Asia",          0.72, 28,  7.0, 0.030, 0.86, 0.020, 1.25),
        ("Evergreen Materials",    "USA",     "North America", 0.90, 10,  2.2, 0.010, 1.05, 0.000, 0.92),
        ("Fjord Nordic Parts",     "Norway",  "Europe",        0.85, 16,  4.0, 0.014, 1.12, 0.008, 1.15),
        ("Ganges Textiles",        "India",   "Asia",          0.68, 31,  8.0, 0.038, 0.82, 0.025, 1.30),
        ("Helios Packaging",       "Mexico",  "North America", 0.83, 14,  3.5, 0.018, 0.94, 0.012, 1.05),
        ("Ironclad Hardware",      "USA",     "North America", 0.93,  8,  1.8, 0.009, 1.08, 0.000, 0.88),
        ("Jade River Chemicals",   "China",   "Asia",          0.70, 27,  6.5, 0.028, 0.88, 0.018, 1.22),
        ("Kestrel Logistics Mfg",  "Germany", "Europe",        0.89, 15,  3.2, 0.011, 1.10, 0.004, 1.12),
        ("Lumen Office Supply",    "USA",     "North America", 0.92, 10,  2.0, 0.010, 1.01, 0.002, 0.93),
        ("Monsoon Raw Goods",      "India",   "Asia",          0.66, 33,  9.0, 0.041, 0.80, 0.030, 1.33),
        ("Northgate Industrial",   "USA",     "North America", 0.87, 13,  3.0, 0.016, 1.03, 0.006, 0.98),
        ("Orchid Pacific Trading", "Vietnam", "Asia",          0.74, 26,  6.0, 0.026, 0.84, 0.015, 1.20),
    ]
    rows = []
    for i, s in enumerate(suppliers, start=1):
        rows.append(
            {
                "supplier_id": i,
                "supplier_name": s[0],
                "country": s[1],
                "region": s[2],
                "_on_time_prob": s[3],
                "_lead_mean": s[4],
                "_lead_sd": s[5],
                "_defect_rate": s[6],
                "_price_index": s[7],
                "_cost_drift": s[8],
                "_freight_factor": s[9],
            }
        )
    return pd.DataFrame(rows)


def build_categories() -> pd.DataFrame:
    cats = [
        "Electronics",
        "Packaging",
        "Raw Materials",
        "Industrial Parts",
        "Office Supplies",
        "Chemicals",
        "Textiles",
        "Hardware",
    ]
    return pd.DataFrame(
        {"category_id": range(1, len(cats) + 1), "category_name": cats}
    )


PRODUCT_NOUNS = {
    "Electronics": ["Sensor Module", "Control Board", "Power Unit", "Display Panel", "Relay Switch"],
    "Packaging": ["Corrugated Box", "Pallet Wrap", "Foam Insert", "Shipping Label", "Stretch Film"],
    "Raw Materials": ["Steel Coil", "Aluminum Sheet", "Copper Wire", "Polymer Resin", "Glass Pane"],
    "Industrial Parts": ["Bearing Assembly", "Hydraulic Valve", "Gear Set", "Drive Belt", "Coupling"],
    "Office Supplies": ["Printer Toner", "Paper Ream", "Binder Pack", "Pen Box", "Desk Organizer"],
    "Chemicals": ["Cleaning Agent", "Adhesive Drum", "Lubricant", "Solvent", "Coating Compound"],
    "Textiles": ["Cotton Bolt", "Nylon Roll", "Canvas Sheet", "Polyester Yarn", "Felt Pad"],
    "Hardware": ["Hex Bolt Set", "Anchor Kit", "Bracket", "Fastener Pack", "Hinge Set"],
}


def build_products(categories: pd.DataFrame) -> pd.DataFrame:
    rows = []
    pid = 1
    uoms = ["EA", "BOX", "CASE", "ROLL", "KG"]
    for _, c in categories.iterrows():
        nouns = PRODUCT_NOUNS[c["category_name"]]
        # ~7-8 products per category -> ~60 total
        n = rng.integers(7, 9)
        for k in range(n):
            base = rng.uniform(5, 220)  # standard cost baseline
            rows.append(
                {
                    "product_id": pid,
                    "product_name": f"{nouns[k % len(nouns)]} {c['category_name'][:3].upper()}-{pid:03d}",
                    "category_id": c["category_id"],
                    "unit_of_measure": uoms[(pid + k) % len(uoms)],
                    "standard_cost": round(base, 2),
                    "weight_kg": round(rng.uniform(0.2, 25.0), 2),
                }
            )
            pid += 1
    return pd.DataFrame(rows)


def build_supplier_products(suppliers: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    """Map which suppliers can provide which products (1-3 suppliers per product)."""
    rows = []
    sup_ids = suppliers["supplier_id"].to_numpy()
    for _, p in products.iterrows():
        n = int(rng.integers(1, 4))
        chosen = rng.choice(sup_ids, size=n, replace=False)
        for sid in chosen:
            rows.append({"supplier_id": int(sid), "product_id": int(p["product_id"])})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Transactional data: purchase orders + lines
# --------------------------------------------------------------------------- #
SHIP_MODES = ["Ground", "Air", "Ocean", "Express"]
SHIP_MODE_LEAD = {"Ground": 1.0, "Air": 0.6, "Ocean": 1.6, "Express": 0.4}
SHIP_MODE_FREIGHT = {"Ground": 1.0, "Air": 2.2, "Ocean": 0.7, "Express": 3.0}


def _months_between(d: date) -> float:
    return (d.year - START_DATE.year) * 12 + (d.month - START_DATE.month)


def build_purchase_orders(suppliers, products, supplier_products):
    sp_by_supplier = supplier_products.groupby("supplier_id")["product_id"].apply(list).to_dict()
    prod_lookup = products.set_index("product_id").to_dict("index")
    sup_lookup = suppliers.set_index("supplier_id").to_dict("index")

    po_rows = []
    line_rows = []
    po_id = 1
    line_id = 1

    total_days = (END_DATE - START_DATE).days
    n_orders = 1800

    for _ in range(n_orders):
        sid = int(rng.choice(suppliers["supplier_id"]))
        sup = sup_lookup[sid]
        order_date = START_DATE + timedelta(days=int(rng.integers(0, total_days)))
        ship_mode = str(rng.choice(SHIP_MODES, p=[0.45, 0.2, 0.2, 0.15]))

        # Expected lead time the supplier quotes (planning value).
        expected_lead = max(2, int(round(sup["_lead_mean"] * SHIP_MODE_LEAD[ship_mode])))
        expected_delivery = order_date + timedelta(days=expected_lead)

        # Actual performance: on-time with supplier probability, else late.
        is_on_time = rng.random() < sup["_on_time_prob"]
        actual_lead = rng.normal(sup["_lead_mean"], sup["_lead_sd"]) * SHIP_MODE_LEAD[ship_mode]
        actual_lead = max(1, actual_lead)
        if is_on_time:
            actual_lead = min(actual_lead, expected_lead)
        else:
            actual_lead = max(actual_lead, expected_lead + rng.uniform(1, 12))
        actual_delivery = order_date + timedelta(days=int(round(actual_lead)))

        # Recent orders may still be open (no actual delivery yet).
        days_since = (END_DATE - order_date).days
        is_open = days_since < expected_lead + 5 and rng.random() < 0.7

        # Order lines
        candidate_products = sp_by_supplier.get(sid, [])
        if not candidate_products:
            continue
        n_lines = int(rng.integers(1, min(5, len(candidate_products) + 1)))
        chosen_products = rng.choice(candidate_products, size=n_lines, replace=False)

        total_units = 0
        total_weight = 0.0
        for pid in chosen_products:
            prod = prod_lookup[int(pid)]
            qty = int(rng.integers(20, 800))
            total_units += qty
            total_weight += qty * prod["weight_kg"]

            # Unit cost: standard cost * supplier price index * upward drift over time.
            drift = 1.0 + sup["_cost_drift"] * (_months_between(order_date) / 12.0)
            noise = rng.normal(1.0, 0.03)
            unit_cost = prod["standard_cost"] * sup["_price_index"] * drift * noise
            unit_cost = max(0.5, unit_cost)

            received_qty = qty
            if not is_open and rng.random() < 0.05:
                received_qty = int(qty * rng.uniform(0.85, 0.99))  # short shipment

            defect_rate = sup["_defect_rate"] * rng.uniform(0.5, 1.8)
            defective_qty = int(rng.binomial(received_qty, min(0.2, defect_rate))) if not is_open else 0

            line_rows.append(
                {
                    "po_line_id": line_id,
                    "po_id": po_id,
                    "product_id": int(pid),
                    "order_quantity": qty,
                    "unit_cost": round(unit_cost, 2),
                    "received_quantity": "" if is_open else received_qty,
                    "defective_quantity": "" if is_open else defective_qty,
                }
            )
            line_id += 1

        # Freight cost driven by weight, ship mode, and supplier freight factor.
        base_freight = total_weight * 0.06 + total_units * 0.02
        freight = base_freight * SHIP_MODE_FREIGHT[ship_mode] * sup["_freight_factor"]
        freight = round(freight * rng.normal(1.0, 0.05), 2)

        po_rows.append(
            {
                "po_id": po_id,
                "supplier_id": sid,
                "order_date": order_date,
                "expected_delivery_date": expected_delivery,
                "actual_delivery_date": "" if is_open else actual_delivery,
                "ship_mode": ship_mode,
                "freight_cost": freight,
                "status": "Open" if is_open else "Received",
            }
        )
        po_id += 1

    return pd.DataFrame(po_rows), pd.DataFrame(line_rows)


# --------------------------------------------------------------------------- #
# Inventory snapshots + sales / demand
# --------------------------------------------------------------------------- #
def build_inventory_and_sales(products: pd.DataFrame):
    inv_rows = []
    sales_rows = []
    sale_id = 1
    for _, p in products.iterrows():
        pid = int(p["product_id"])
        # Baseline weekly demand level per product.
        base_demand = rng.uniform(30, 400)
        seasonal_amp = rng.uniform(0.1, 0.4)
        on_hand = base_demand * rng.uniform(2, 5)  # starting inventory
        # Some products are chronically under-stocked -> more stockouts.
        understocked = rng.random() < 0.25

        for w_idx, wk in enumerate(WEEKS):
            season = 1 + seasonal_amp * np.sin(2 * np.pi * (w_idx % 52) / 52)
            demand = max(0, int(rng.normal(base_demand * season, base_demand * 0.2)))

            # Replenishment roughly tracks demand, less so if understocked.
            replenish_factor = rng.uniform(0.7, 0.95) if understocked else rng.uniform(0.95, 1.2)
            replenishment = int(demand * replenish_factor)

            on_hand = on_hand + replenishment - demand
            if on_hand < 0:
                on_hand = 0  # stockout: demand exceeded supply

            units_sold = min(demand, demand)  # demand recorded as sales request
            unit_price = round(p["standard_cost"] * rng.uniform(1.25, 1.8), 2)

            inv_rows.append(
                {
                    "product_id": pid,
                    "snapshot_date": wk.date(),
                    "on_hand_units": int(on_hand),
                    "reorder_point": int(base_demand * 1.5),
                }
            )
            sales_rows.append(
                {
                    "sale_id": sale_id,
                    "product_id": pid,
                    "sale_week": wk.date(),
                    "units_sold": units_sold,
                    "unit_price": unit_price,
                }
            )
            sale_id += 1

    return pd.DataFrame(inv_rows), pd.DataFrame(sales_rows)


# --------------------------------------------------------------------------- #
# Messiness injectors (make the cleaning step real)
# --------------------------------------------------------------------------- #
def _vary_name(name: str) -> str:
    r = rng.random()
    if r < 0.25:
        return name.upper()
    if r < 0.45:
        return "  " + name + "  "
    if r < 0.6:
        return name + "."
    if r < 0.7:
        return name.replace(" ", "  ")
    return name


def messify_suppliers(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["supplier_name"] = out["supplier_name"].map(_vary_name)
    # Inconsistent country codes for a few rows.
    out.loc[out["country"] == "USA", "country"] = out.loc[out["country"] == "USA", "country"].map(
        lambda c: rng.choice(["USA", "United States", "U.S.A.", "us"])
    )
    return out


def _format_date_messy(d) -> str:
    if d == "" or pd.isna(d):
        return ""
    d = pd.Timestamp(d).date()
    r = rng.random()
    if r < 0.5:
        return d.strftime("%Y-%m-%d")
    if r < 0.8:
        return d.strftime("%m/%d/%Y")
    return d.strftime("%b %d %Y")  # "Jan 05 2024"


def messify_purchase_orders(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in ["order_date", "expected_delivery_date", "actual_delivery_date"]:
        out[col] = out[col].map(_format_date_messy)

    # Freight as messy currency strings; drop some entirely.
    def fmt_freight(v):
        if rng.random() < 0.04:
            return ""  # missing
        if rng.random() < 0.5:
            return f"${v:,.2f}"
        return f"{v:.2f}"

    out["freight_cost"] = out["freight_cost"].map(fmt_freight)

    # Inconsistent status casing.
    out["status"] = out["status"].map(lambda s: rng.choice([s, s.upper(), s.lower()]))

    # Inject a few exact duplicate rows.
    dups = out.sample(n=12, random_state=SEED)
    out = pd.concat([out, dups], ignore_index=True)
    return out


def messify_lines(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()

    # Currency symbols on some unit costs.
    def fmt_cost(v):
        if rng.random() < 0.4:
            return f"${v:,.2f}"
        return f"{v}"

    out["unit_cost"] = out["unit_cost"].map(fmt_cost)

    # A handful of erroneous negative quantities (data-entry errors).
    bad_idx = out.sample(n=10, random_state=SEED).index
    out.loc[bad_idx, "order_quantity"] = -out.loc[bad_idx, "order_quantity"].abs()
    return out


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main():
    os.makedirs(RAW_DIR, exist_ok=True)

    suppliers = build_suppliers()
    categories = build_categories()
    products = build_products(categories)
    supplier_products = build_supplier_products(suppliers, products)
    purchase_orders, lines = build_purchase_orders(suppliers, products, supplier_products)
    inventory, sales = build_inventory_and_sales(products)

    # Public-facing supplier columns only (drop latent "_" profile columns).
    suppliers_public = suppliers[[c for c in suppliers.columns if not c.startswith("_")]]

    # Apply messiness once (the injectors advance the RNG, so call them a single time).
    suppliers_raw = messify_suppliers(suppliers_public)
    purchase_orders_raw = messify_purchase_orders(purchase_orders)
    lines_raw = messify_lines(lines)

    # Write raw (messy) files.
    suppliers_raw.to_csv(os.path.join(RAW_DIR, "suppliers.csv"), index=False)
    categories.to_csv(os.path.join(RAW_DIR, "categories.csv"), index=False)
    products.to_csv(os.path.join(RAW_DIR, "products.csv"), index=False)
    supplier_products.to_csv(os.path.join(RAW_DIR, "supplier_products.csv"), index=False)
    purchase_orders_raw.to_csv(os.path.join(RAW_DIR, "purchase_orders.csv"), index=False)
    lines_raw.to_csv(os.path.join(RAW_DIR, "purchase_order_lines.csv"), index=False)
    inventory.to_csv(os.path.join(RAW_DIR, "inventory_snapshots.csv"), index=False)
    sales.to_csv(os.path.join(RAW_DIR, "sales.csv"), index=False)

    print("Raw source files written to", RAW_DIR)
    print(f"  suppliers:              {len(suppliers_raw):>6}")
    print(f"  categories:             {len(categories):>6}")
    print(f"  products:               {len(products):>6}")
    print(f"  supplier_products:      {len(supplier_products):>6}")
    print(f"  purchase_orders (+dups):{len(purchase_orders_raw):>6}")
    print(f"  purchase_order_lines:   {len(lines_raw):>6}")
    print(f"  inventory_snapshots:    {len(inventory):>6}")
    print(f"  sales:                  {len(sales):>6}")


if __name__ == "__main__":
    main()
