# Supply Chain & Vendor Performance Analytics

An end-to-end analytics project that measures supplier performance, sourcing
cost, and inventory health for a company that buys from multiple suppliers and
needs to **reduce costs, delays, and stockouts**.

It builds a relational **PostgreSQL** database, cleans and validates raw source
files in **Python**, computes vendor KPIs with **SQL** (CTEs, window functions,
ranking, conditional aggregation), and presents an interactive **supplier
scorecard** with an executive summary of recommendations.

> **Stack:** SQL · PostgreSQL · Python (pandas / NumPy / matplotlib) · Tableau / Power BI · Excel

---

## Why this project

A purchasing organization wanted to know, objectively: *which suppliers should
we trust with more volume, which are quietly costing us money, and where are we
about to run out of stock?* This project answers all three from one data model.

The headline insight is a realistic one: **the cheapest suppliers were not the
lowest-cost.** The five lowest-rated vendors invoice *below* standard cost
(favorable purchase price variance) yet carry **2–4× the defect rate** and
**~3× the lead time** of the top vendors — the price saving is given back through
scrap, delay, and safety stock.

## Architecture

```
 raw source files            cleaning & validation         analysis-ready data
 (messy CSV exports)   ──▶    python/clean_validate.py ──▶  data/processed/*.csv
                                                                   │
                              ┌────────────────────────────────────┼───────────────┐
                              ▼                                    ▼               ▼
                   PostgreSQL (sql/)                   Python analytics      BI dashboard
                   schema + CTE/window queries         (KPIs, scorecard,     (Tableau / Power BI
                                                        charts, exec numbers)  from extracts)
```

All three analysis layers (SQL, Python, BI) use the **same metric definitions**,
so they report identical numbers and cross-check each other.

## Repository layout

| Path | Contents |
| --- | --- |
| [`python/`](python) | `generate_raw_data.py` (synthetic source files), `clean_validate.py` (cleaning + validation), `analytics.py` (KPIs, extracts, charts) |
| [`sql/`](sql) | `01_schema.sql`, `02_load.sql`, and analysis scripts `03`–`06` |
| [`data/raw/`](data/raw) | Intentionally messy source exports |
| [`data/processed/`](data/processed) | Cleaned, validated, analysis-ready tables |
| [`dashboard/`](dashboard) | BI extracts, chart renders, and the dashboard build guide |
| [`reports/`](reports) | Executive summary, headline findings, KPI JSON, data-quality report |
| [`docs/`](docs) | Data dictionary and metric definitions |

## The data model

Eight related tables — reference data (suppliers, categories, products,
supplier_products) and transactional data (purchase_orders,
purchase_order_lines, inventory_snapshots, sales). Full schema in
[`sql/01_schema.sql`](sql/01_schema.sql); column-level docs in
[`docs/data_dictionary.md`](docs/data_dictionary.md).

## Analyses performed

- Supplier on-time delivery rate & average lead time
- Defect / return rate
- Purchase price variance (PPV)
- Freight cost per unit
- Inventory turnover (product and category) & stockout frequency
- **Weighted supplier scorecard** with ranking and letter grades
- Products with **increasing costs** (quarter-over-quarter via `LAG`)
- Suppliers **creating the most delay** (ranked by cumulative late-days)

SQL techniques on display: multi-CTE pipelines, window functions (`RANK`,
`NTILE`, `LAG`, `FIRST_VALUE`/`LAST_VALUE`, `MIN/MAX OVER`), `FILTER` conditional
aggregation, and a reusable scorecard **view**.

## Selected results

*(computed by `python/analytics.py`; see [`reports/findings.md`](reports/findings.md))*

| KPI | Value |
| --- | --- |
| Overall on-time delivery rate | 82.8% |
| Average lead time | 16.5 days |
| Defect rate | 2.15% |
| Suppliers graded A / D | 4 / 7 |
| Products with >5% cost increase | 16 |
| Products with chronic stockouts | 18 |

![Supplier scorecard](dashboard/charts/supplier_scorecard.png)

**Recommendation:** shift ~20% of volume from the three lowest-rated suppliers to
the two highest-rated suppliers (for products both can supply). On current
performance this projects **~15 fewer late deliveries** over a comparable window
at roughly **one-quarter the defect rate**, without increasing freight per unit.
Full reasoning in [`reports/executive_summary.md`](reports/executive_summary.md).

## How to run

### 1. Python pipeline (no database required)
```bash
pip install -r requirements.txt
python python/generate_raw_data.py     # writes data/raw/
python python/clean_validate.py        # writes data/processed/ + data-quality report
python python/analytics.py             # writes dashboard extracts, charts, reports/kpis.json
```

### 2. PostgreSQL (load + query)
```bash
createdb supplychain
psql -d supplychain -f sql/01_schema.sql
psql -d supplychain -f sql/02_load.sql        # run from the repo root (relative \copy paths)
psql -d supplychain -f sql/03_supplier_performance.sql
psql -d supplychain -f sql/04_inventory_demand.sql
psql -d supplychain -f sql/05_supplier_scorecard.sql
psql -d supplychain -f sql/06_cost_and_delay_analysis.sql
```

> **Verified on PostgreSQL 18.1:** the schema, loader, and all four analysis
> scripts run cleanly end-to-end, and the SQL results match the Python KPIs
> exactly (e.g. overall on-time rate 82.8%; scorecard ranks Lumen Office Supply
> #1 at 95.6 / grade A and Monsoon Raw Goods #15 at 1.8 / grade D).

### 3. Dashboard
Open the extracts in `dashboard/extracts/` with Tableau or Power BI following
[`dashboard/DASHBOARD_GUIDE.md`](dashboard/DASHBOARD_GUIDE.md). Static renders are
in `dashboard/charts/`.

## Notes on the data

The source data is **synthetic**, generated with a fixed random seed so the whole
pipeline is reproducible. Each supplier is given a latent performance profile, so
the KPIs, rankings, and recommendations reflect real, internally-consistent
patterns rather than noise. The schema and analysis would apply unchanged to a
real ERP extract.

---

### Resume summary

> **Supply Chain and Vendor Performance Analytics** — *SQL, PostgreSQL, Python, Tableau, Excel*
>
> - Designed a relational PostgreSQL database combining purchase orders, supplier performance, freight costs, inventory, and delivery records across multiple business tables.
> - Developed SQL queries using CTEs, window functions, joins, and conditional aggregations to measure lead time, on-time delivery, purchase price variance, defect rates, and inventory turnover.
> - Built an interactive Tableau supplier scorecard identifying cost increases, delivery bottlenecks, and underperforming vendors.
> - Presented sourcing and inventory recommendations through an executive summary supported by quantified operational findings.
