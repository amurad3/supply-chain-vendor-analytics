# Executive Summary — Supply Chain & Vendor Performance Analytics

**Prepared by:** Athir Murad
**Scope:** 1,800 purchase orders across 15 suppliers, 62 products, and 8
categories (Jan 2024 – May 2026).
**Every figure below is produced by the analysis pipeline** (`python/analytics.py`
and the queries in `sql/`); nothing is hand-entered. See
[`reports/findings.md`](findings.md) and [`reports/kpis.json`](kpis.json) for the
underlying values.

> The data is synthetic and generated for portfolio purposes, but the schema,
> metric definitions, and analytical methods are production-grade and would apply
> unchanged to a real ERP extract.

---

## 1. Situation

The company sources from 15 suppliers and is exposed to three pressures: rising
unit costs, inconsistent delivery, and recurring inventory shortages. Leadership
needs an objective, repeatable way to rank suppliers and to decide where to
shift volume.

## 2. Portfolio health

| KPI | Value |
| --- | --- |
| On-time delivery rate (all suppliers) | **82.8%** |
| Average lead time | **16.5 days** |
| Defect rate | **2.15%** |
| Total purchase spend (window) | **$175.0M** |
| Total freight cost | **$2.34M** |
| Median inventory turnover | **17.3×** |

On-time performance of 82.8% sits below a typical 90%+ target, and the average
masks a wide spread between the best and worst vendors (95% vs. 66%).

## 3. Key findings

**3.1 Supplier performance is sharply bimodal.**
Four suppliers earn an **A** grade (composite ≥ 85); seven earn a **D**. The top
performer, **Lumen Office Supply** (score 95.6, 93.8% on-time, 9.6-day lead
time), and the bottom performer, **Monsoon Raw Goods** (score 1.8, 67.6%
on-time, 31.7-day lead time), are effectively different businesses.

**3.2 The cheapest suppliers are not the lowest-cost.**
The low-cost Asian suppliers (Monsoon, Ganges, Dongfeng, Orchid, Jade River)
post **favorable** purchase price variance — they invoice *below* standard cost.
But they also carry the highest defect rates (**3.4%–4.6%**, versus ~1% for the
A-grade vendors) and the longest lead times (**25–32 days**, versus 8–10).
The unit-price saving is being given back through scrap, rework, expedite
freight, and the working capital tied up in safety stock. **Purchase price alone
is a misleading sourcing signal**; the scorecard exists to correct for that.

**3.3 A small group of suppliers drives most of the delay.**
The five D-grade overseas suppliers account for the large majority of cumulative
late-days. **Jade River Chemicals** alone contributes **329 late-days** across
124 delivered orders (42 of them late). Delay is concentrated, which makes it
addressable.

**3.4 Costs are creeping on specific items.**
**16 products** show a unit-cost increase greater than 5% from the first to the
most recent quarter, led by **Hex Bolt Set HAR-060 (+14.0%)**. These are
candidates for re-quoting or alternate sourcing.

**3.5 Inventory shortages are concentrated.**
**18 products** are out of stock in more than 10% of observed weeks. These align
with the understocked, high-demand items and are the first place service levels
break down.

## 4. Recommendation

**Shift roughly 20% of order volume away from the three lowest-rated suppliers
(Dongfeng Manufacturing, Ganges Textiles, Monsoon Raw Goods) toward the two
highest-rated suppliers (Lumen Office Supply, Aurora Components), for products
both vendors can supply.**

Modeled on current performance, reallocating that volume (~**63 orders**) from
the bottom-three late rate to the top-two on-time profile projects roughly
**15 fewer late deliveries** over a comparable window, while moving that volume
to vendors with ~**one-quarter the defect rate**. Freight per unit at the target
suppliers (≈ $0.79–$1.15) is at or below the suppliers being displaced, so the
shift is not expected to increase freight cost.

*No dollar savings figure is asserted here because the dataset does not include
the carrying-cost, scrap, and expedite rates required to compute one credibly.
The quantified operational gains above are taken directly from the analysis.*

### Supporting actions
1. **Re-quote the 16 rising-cost items**, starting with Hex Bolt Set HAR-060.
2. **Put the 5 D-grade suppliers on a corrective-action plan** with on-time and
   defect targets; review quarterly using this same scorecard.
3. **Raise reorder points** on the 18 chronic-stockout products to protect
   service levels during the supplier transition.

## 5. How to reproduce

```
python python/generate_raw_data.py     # synthetic source files
python python/clean_validate.py        # clean + validate -> data/processed
python python/analytics.py             # KPIs, extracts, charts, this summary's numbers
# then load + query in PostgreSQL: see README and sql/
```
