"""
analytics.py
------------
Computes the supply-chain / vendor-performance KPIs from the cleaned tables and
produces the artifacts that feed the Tableau / Power BI dashboard and the
executive summary:

  * dashboard/extracts/*.csv   -> tidy extracts for the BI tool
  * dashboard/charts/*.png     -> static charts (matplotlib)
  * reports/kpis.json          -> machine-readable KPI values
  * reports/findings.md        -> human-readable headline findings

Every number quoted in the executive summary is produced here from the data —
nothing is hand-entered. The metric definitions mirror the SQL in sql/ so the
two implementations cross-check each other.
"""

from __future__ import annotations

import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROC_DIR = os.path.join(ROOT, "data", "processed")
EXTRACT_DIR = os.path.join(ROOT, "dashboard", "extracts")
CHART_DIR = os.path.join(ROOT, "dashboard", "charts")
REPORT_DIR = os.path.join(ROOT, "reports")

# Scorecard weights (documented in reports/findings.md and the dashboard guide).
WEIGHTS = {
    "on_time": 0.35,
    "defect": 0.25,
    "lead_time": 0.20,
    "price": 0.20,
}


def load(name: str) -> pd.DataFrame:
    return pd.read_csv(os.path.join(PROC_DIR, f"{name}.csv"))


def _minmax(s: pd.Series, higher_is_better: bool) -> pd.Series:
    """Scale to 0..100. If the metric is 'lower is better' (lead time, defects),
    invert so that a higher score is always better."""
    lo, hi = s.min(), s.max()
    if hi == lo:
        return pd.Series(100.0, index=s.index)
    scaled = (s - lo) / (hi - lo)
    if not higher_is_better:
        scaled = 1 - scaled
    return (scaled * 100).round(1)


def main():
    os.makedirs(EXTRACT_DIR, exist_ok=True)
    os.makedirs(CHART_DIR, exist_ok=True)
    os.makedirs(REPORT_DIR, exist_ok=True)

    suppliers = load("suppliers")
    products = load("products")
    categories = load("categories")
    po = load("purchase_orders")
    lines = load("purchase_order_lines")
    inventory = load("inventory_snapshots")
    sales = load("sales")

    # Parse dates.
    for c in ["order_date", "expected_delivery_date", "actual_delivery_date"]:
        po[c] = pd.to_datetime(po[c], errors="coerce")
    inventory["snapshot_date"] = pd.to_datetime(inventory["snapshot_date"])
    sales["sale_week"] = pd.to_datetime(sales["sale_week"])

    products = products.merge(categories, on="category_id", how="left")

    # ------------------------------------------------------------------ #
    # PO-level delivery metrics (closed orders only)
    # ------------------------------------------------------------------ #
    closed = po[po["actual_delivery_date"].notna()].copy()
    closed["lead_time_days"] = (closed["actual_delivery_date"] - closed["order_date"]).dt.days
    closed["expected_lead_days"] = (closed["expected_delivery_date"] - closed["order_date"]).dt.days
    closed["on_time"] = closed["actual_delivery_date"] <= closed["expected_delivery_date"]
    closed["late_days"] = (closed["actual_delivery_date"] - closed["expected_delivery_date"]).dt.days.clip(lower=0)

    # ------------------------------------------------------------------ #
    # Line-level cost / quality metrics
    # ------------------------------------------------------------------ #
    lines = lines.merge(products[["product_id", "standard_cost", "category_id", "category_name"]], on="product_id", how="left")
    lines = lines.merge(po[["po_id", "supplier_id", "order_date", "freight_cost"]], on="po_id", how="left")
    lines["extended_cost"] = lines["unit_cost"] * lines["order_quantity"]
    lines["ppv"] = (lines["unit_cost"] - lines["standard_cost"]) * lines["order_quantity"]
    received = lines[lines["received_quantity"].notna()].copy()

    # Freight allocated per unit at PO level.
    po_units = lines.groupby("po_id")["order_quantity"].sum().rename("po_units")
    po_freight = po.set_index("po_id")["freight_cost"]
    freight_per_unit = (po_freight / po_units).rename("freight_per_unit").reset_index()
    freight_per_unit = freight_per_unit.merge(po[["po_id", "supplier_id"]], on="po_id")

    # ------------------------------------------------------------------ #
    # Supplier-level aggregation
    # ------------------------------------------------------------------ #
    deliv = closed.groupby("supplier_id").agg(
        orders=("po_id", "nunique"),
        on_time_rate=("on_time", "mean"),
        avg_lead_time=("lead_time_days", "mean"),
        avg_late_days=("late_days", "mean"),
        total_late_days=("late_days", "sum"),
        late_orders=("on_time", lambda s: int((~s).sum())),
    )

    qual = received.groupby("supplier_id").agg(
        units_received=("received_quantity", "sum"),
        units_defective=("defective_quantity", "sum"),
    )
    qual["defect_rate"] = qual["units_defective"] / qual["units_received"]

    spend = lines.groupby("supplier_id").agg(
        total_spend=("extended_cost", "sum"),
        total_ppv=("ppv", "sum"),
    )

    frt = freight_per_unit.groupby("supplier_id")["freight_per_unit"].mean().rename("avg_freight_per_unit")

    scorecard = (
        suppliers.set_index("supplier_id")
        .join([deliv, qual[["defect_rate"]], spend, frt])
        .reset_index()
    )
    scorecard["on_time_rate"] = (scorecard["on_time_rate"] * 100).round(1)
    scorecard["defect_rate_pct"] = (scorecard["defect_rate"] * 100).round(2)
    scorecard["avg_lead_time"] = scorecard["avg_lead_time"].round(1)
    scorecard["avg_freight_per_unit"] = scorecard["avg_freight_per_unit"].round(3)

    # Composite score (0-100, higher is better).
    s_on_time = _minmax(scorecard["on_time_rate"], higher_is_better=True)
    s_defect = _minmax(scorecard["defect_rate_pct"], higher_is_better=False)
    s_lead = _minmax(scorecard["avg_lead_time"], higher_is_better=False)
    s_price = _minmax(scorecard["avg_freight_per_unit"], higher_is_better=False)
    scorecard["composite_score"] = (
        WEIGHTS["on_time"] * s_on_time
        + WEIGHTS["defect"] * s_defect
        + WEIGHTS["lead_time"] * s_lead
        + WEIGHTS["price"] * s_price
    ).round(1)
    scorecard["score_rank"] = scorecard["composite_score"].rank(ascending=False, method="min").astype(int)
    scorecard = scorecard.sort_values("composite_score", ascending=False).reset_index(drop=True)

    grade_bins = [0, 60, 75, 85, 101]
    grade_labels = ["D", "C", "B", "A"]
    scorecard["grade"] = pd.cut(scorecard["composite_score"], bins=grade_bins, labels=grade_labels, right=False)

    # ------------------------------------------------------------------ #
    # Products with increasing costs (first vs. last quarter unit cost)
    # ------------------------------------------------------------------ #
    lc = lines.dropna(subset=["order_date"]).copy()
    lc["quarter"] = lc["order_date"].dt.to_period("Q")
    cost_trend = lc.groupby(["product_id", "quarter"])["unit_cost"].mean().reset_index()
    rows = []
    for pid, g in cost_trend.groupby("product_id"):
        g = g.sort_values("quarter")
        if len(g) < 2:
            continue
        first, last = g["unit_cost"].iloc[0], g["unit_cost"].iloc[-1]
        rows.append({"product_id": pid, "first_cost": round(first, 2), "last_cost": round(last, 2),
                     "pct_change": round((last - first) / first * 100, 1)})
    cost_change = pd.DataFrame(rows).merge(products[["product_id", "product_name", "category_name"]], on="product_id")
    cost_change = cost_change.sort_values("pct_change", ascending=False).reset_index(drop=True)

    # ------------------------------------------------------------------ #
    # Inventory turnover + stockout frequency
    # ------------------------------------------------------------------ #
    sales_val = sales.merge(products[["product_id", "standard_cost", "category_name"]], on="product_id", how="left")
    sales_val["cogs"] = sales_val["units_sold"] * sales_val["standard_cost"]
    cogs_by_product = sales_val.groupby("product_id")["cogs"].sum()

    inv_val = inventory.merge(products[["product_id", "standard_cost", "category_name"]], on="product_id", how="left")
    inv_val["inv_value"] = inv_val["on_hand_units"] * inv_val["standard_cost"]
    avg_inv_by_product = inv_val.groupby("product_id")["inv_value"].mean()

    turnover = (cogs_by_product / avg_inv_by_product).rename("inventory_turnover").reset_index()
    turnover = turnover.merge(products[["product_id", "product_name", "category_name"]], on="product_id")

    # Stockout frequency: share of weeks at zero on-hand.
    stockout = inventory.assign(is_stockout=inventory["on_hand_units"] == 0)
    stockout_freq = stockout.groupby("product_id")["is_stockout"].mean().rename("stockout_rate").reset_index()
    stockout_freq = stockout_freq.merge(products[["product_id", "product_name", "category_name"]], on="product_id")
    stockout_freq["stockout_rate_pct"] = (stockout_freq["stockout_rate"] * 100).round(1)
    stockout_freq = stockout_freq.sort_values("stockout_rate", ascending=False).reset_index(drop=True)

    # ------------------------------------------------------------------ #
    # Headline / recommendation scenario (data-derived)
    # ------------------------------------------------------------------ #
    overall_on_time = round(closed["on_time"].mean() * 100, 1)
    overall_defect = round(received["defective_quantity"].sum() / received["received_quantity"].sum() * 100, 2)
    overall_lead = round(closed["lead_time_days"].mean(), 1)
    total_spend = round(lines["extended_cost"].sum(), 2)
    total_freight = round(po["freight_cost"].sum(), 2)

    # Recommendation: shift 20% of the *late orders* from the bottom-3 suppliers
    # to the top-2 suppliers and estimate the reduction in late deliveries.
    top2 = scorecard.head(2)
    bottom3 = scorecard.tail(3)
    top2_on_time = top2["on_time_rate"].mean() / 100
    bottom3_late_orders = int(bottom3["late_orders"].sum())
    bottom3_total_orders = int(bottom3["orders"].sum())

    shifted_orders = int(round(0.20 * bottom3_total_orders))
    # Late orders currently produced by that shifted volume (at bottom-3 late rate):
    bottom3_late_rate = bottom3_late_orders / bottom3_total_orders
    late_before = shifted_orders * bottom3_late_rate
    late_after = shifted_orders * (1 - top2_on_time)
    late_reduction = int(round(late_before - late_after))

    findings = {
        "overall_on_time_rate_pct": overall_on_time,
        "overall_defect_rate_pct": overall_defect,
        "overall_avg_lead_time_days": overall_lead,
        "total_purchase_spend": total_spend,
        "total_freight_cost": total_freight,
        "supplier_count": int(len(scorecard)),
        "best_supplier": scorecard.iloc[0]["supplier_name"],
        "best_supplier_score": float(scorecard.iloc[0]["composite_score"]),
        "worst_supplier": scorecard.iloc[-1]["supplier_name"],
        "worst_supplier_score": float(scorecard.iloc[-1]["composite_score"]),
        "top_delay_supplier": scorecard.sort_values("total_late_days", ascending=False).iloc[0]["supplier_name"],
        "top_delay_total_late_days": int(scorecard["total_late_days"].max()),
        "products_with_rising_costs": int((cost_change["pct_change"] > 5).sum()),
        "steepest_cost_increase_product": cost_change.iloc[0]["product_name"],
        "steepest_cost_increase_pct": float(cost_change.iloc[0]["pct_change"]),
        "products_with_chronic_stockouts": int((stockout_freq["stockout_rate"] > 0.10).sum()),
        "median_inventory_turnover": round(float(turnover["inventory_turnover"].median()), 2),
        "recommendation_top2_suppliers": top2["supplier_name"].tolist(),
        "recommendation_bottom3_suppliers": bottom3["supplier_name"].tolist(),
        "recommendation_orders_shifted": shifted_orders,
        "recommendation_late_deliveries_avoided": late_reduction,
    }

    # ------------------------------------------------------------------ #
    # Write extracts for the BI tool
    # ------------------------------------------------------------------ #
    scorecard.to_csv(os.path.join(EXTRACT_DIR, "supplier_scorecard.csv"), index=False)
    cost_change.to_csv(os.path.join(EXTRACT_DIR, "product_cost_trend.csv"), index=False)
    turnover.sort_values("inventory_turnover").to_csv(os.path.join(EXTRACT_DIR, "inventory_turnover.csv"), index=False)
    stockout_freq.to_csv(os.path.join(EXTRACT_DIR, "stockout_frequency.csv"), index=False)
    freight_per_unit.merge(suppliers[["supplier_id", "supplier_name"]], on="supplier_id").to_csv(
        os.path.join(EXTRACT_DIR, "freight_per_unit.csv"), index=False)

    # A wide monthly fact table for time-series visuals in the dashboard.
    closed["order_month"] = closed["order_date"].dt.to_period("M").astype(str)
    monthly = closed.merge(suppliers[["supplier_id", "supplier_name"]], on="supplier_id").groupby(
        ["order_month", "supplier_name"]).agg(
        orders=("po_id", "nunique"),
        on_time_rate=("on_time", "mean"),
        avg_lead_time=("lead_time_days", "mean"),
    ).reset_index()
    monthly["on_time_rate"] = (monthly["on_time_rate"] * 100).round(1)
    monthly.to_csv(os.path.join(EXTRACT_DIR, "monthly_supplier_performance.csv"), index=False)

    with open(os.path.join(REPORT_DIR, "kpis.json"), "w") as f:
        json.dump(findings, f, indent=2)

    write_findings_md(findings, scorecard, cost_change, stockout_freq, turnover)
    make_charts(scorecard, cost_change, stockout_freq, monthly)

    print("KPIs computed. Key headline numbers:")
    for k in ["overall_on_time_rate_pct", "overall_defect_rate_pct", "overall_avg_lead_time_days",
              "best_supplier", "worst_supplier", "recommendation_late_deliveries_avoided"]:
        print(f"  {k:<38} {findings[k]}")
    print("\nExtracts -> dashboard/extracts/  | Charts -> dashboard/charts/  | KPIs -> reports/kpis.json")


def df_to_md(df: pd.DataFrame) -> str:
    """Render a DataFrame as a GitHub-flavored Markdown table (no extra deps)."""
    cols = list(df.columns)
    header = "| " + " | ".join(str(c) for c in cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    rows = [
        "| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |"
        for row in df.itertuples(index=False, name=None)
    ]
    return "\n".join([header, sep, *rows])


def write_findings_md(f, scorecard, cost_change, stockout_freq, turnover):
    top = scorecard.head(5)[["supplier_name", "on_time_rate", "defect_rate_pct", "avg_lead_time", "composite_score", "grade"]]
    bottom = scorecard.tail(3)[["supplier_name", "on_time_rate", "defect_rate_pct", "avg_lead_time", "composite_score", "grade"]]
    lines = [
        "# Headline Findings",
        "",
        "_All figures are computed by `python/analytics.py` from the cleaned data._",
        "",
        "## Portfolio KPIs",
        "",
        f"- Overall on-time delivery rate: **{f['overall_on_time_rate_pct']}%**",
        f"- Overall defect rate: **{f['overall_defect_rate_pct']}%**",
        f"- Average lead time: **{f['overall_avg_lead_time_days']} days**",
        f"- Total purchase spend (analysis window): **${f['total_purchase_spend']:,.0f}**",
        f"- Total freight cost: **${f['total_freight_cost']:,.0f}**",
        f"- Median inventory turnover: **{f['median_inventory_turnover']}x**",
        "",
        "## Top suppliers (composite scorecard)",
        "",
        df_to_md(top),
        "",
        "## Lowest-rated suppliers",
        "",
        df_to_md(bottom),
        "",
        "## Cost & inventory risks",
        "",
        f"- Products with a >5% unit-cost increase over the window: **{f['products_with_rising_costs']}**",
        f"- Steepest increase: **{f['steepest_cost_increase_product']}** at **{f['steepest_cost_increase_pct']}%**",
        f"- Products with chronic stockouts (>10% of weeks): **{f['products_with_chronic_stockouts']}**",
        f"- Supplier responsible for the most cumulative delay: **{f['top_delay_supplier']}** "
        f"(**{f['top_delay_total_late_days']:,} late-days**)",
        "",
    ]
    with open(os.path.join(REPORT_DIR, "findings.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def make_charts(scorecard, cost_change, stockout_freq, monthly):
    plt.rcParams.update({"figure.dpi": 120, "axes.grid": True, "grid.alpha": 0.3})

    # 1. Supplier composite score ranking.
    fig, ax = plt.subplots(figsize=(9, 6))
    sc = scorecard.sort_values("composite_score")
    colors = ["#c0392b" if g == "D" else "#e67e22" if g == "C" else "#f1c40f" if g == "B" else "#27ae60"
              for g in sc["grade"]]
    ax.barh(sc["supplier_name"], sc["composite_score"], color=colors)
    ax.set_xlabel("Composite score (0-100)")
    ax.set_title("Supplier Performance Scorecard")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "supplier_scorecard.png"))
    plt.close(fig)

    # 2. On-time rate vs. defect rate scatter (bubble = lead time).
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.scatter(scorecard["on_time_rate"], scorecard["defect_rate_pct"],
               s=scorecard["avg_lead_time"] * 8, alpha=0.6, color="#2980b9")
    for _, r in scorecard.iterrows():
        ax.annotate(r["supplier_name"].split()[0], (r["on_time_rate"], r["defect_rate_pct"]),
                    fontsize=7, alpha=0.8)
    ax.set_xlabel("On-time delivery rate (%)")
    ax.set_ylabel("Defect rate (%)")
    ax.set_title("Delivery Reliability vs. Quality (bubble = avg lead time)")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "reliability_vs_quality.png"))
    plt.close(fig)

    # 3. Top product cost increases.
    fig, ax = plt.subplots(figsize=(9, 6))
    top_rise = cost_change.head(12).sort_values("pct_change")
    ax.barh(top_rise["product_name"], top_rise["pct_change"], color="#c0392b")
    ax.set_xlabel("Unit-cost change, first vs. last quarter (%)")
    ax.set_title("Products with the Largest Cost Increases")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "product_cost_increases.png"))
    plt.close(fig)

    # 4. Monthly on-time trend for the 3 best + 3 worst suppliers.
    fig, ax = plt.subplots(figsize=(11, 6))
    watch = list(scorecard.head(3)["supplier_name"]) + list(scorecard.tail(3)["supplier_name"])
    for name in watch:
        d = monthly[monthly["supplier_name"] == name].sort_values("order_month")
        ax.plot(d["order_month"], d["on_time_rate"], marker="o", markersize=3, label=name)
    ax.set_xlabel("Order month")
    ax.set_ylabel("On-time rate (%)")
    ax.set_title("Monthly On-Time Delivery Trend (best vs. worst suppliers)")
    ax.legend(fontsize=7, ncol=2)
    step = max(1, len(monthly["order_month"].unique()) // 12)
    ax.set_xticks(ax.get_xticks()[::step])
    plt.xticks(rotation=45, ha="right")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "monthly_ontime_trend.png"))
    plt.close(fig)


if __name__ == "__main__":
    main()
