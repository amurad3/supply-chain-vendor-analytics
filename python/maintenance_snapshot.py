"""
maintenance_snapshot.py
-----------------------
Lightweight monitoring job intended to run on a schedule (e.g. weekly). It
re-runs the deterministic analytics pipeline and appends the current KPI values
as a dated row to `reports/metrics_history.csv`, building a time series of how
the supplier portfolio's headline metrics evolve.

This is the change that the scheduled auto-push commits, so each periodic commit
reflects a real monitoring snapshot rather than an empty commit.
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KPIS = os.path.join(ROOT, "reports", "kpis.json")
HISTORY = os.path.join(ROOT, "reports", "metrics_history.csv")

FIELDS = [
    "snapshot_date",
    "overall_on_time_rate_pct",
    "overall_defect_rate_pct",
    "overall_avg_lead_time_days",
    "products_with_rising_costs",
    "products_with_chronic_stockouts",
    "median_inventory_turnover",
    "worst_supplier",
    "top_delay_supplier",
]


def refresh_pipeline():
    """Recompute KPIs from the current processed data (deterministic). Only the
    analytics step is needed; cleaning is not re-run so the data-quality report's
    timestamp does not churn on every snapshot."""
    subprocess.run([sys.executable, os.path.join(HERE, "analytics.py")], check=True,
                   stdout=subprocess.DEVNULL)


def append_snapshot():
    with open(KPIS, encoding="utf-8") as f:
        kpis = json.load(f)

    row = {"snapshot_date": date.today().isoformat()}
    for key in FIELDS[1:]:
        row[key] = kpis.get(key, "")

    write_header = not os.path.exists(HISTORY)
    with open(HISTORY, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    print(f"Appended KPI snapshot for {row['snapshot_date']} -> {HISTORY}")


if __name__ == "__main__":
    refresh_pipeline()
    append_snapshot()
