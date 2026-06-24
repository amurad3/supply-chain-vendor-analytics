# Headline Findings

_All figures are computed by `python/analytics.py` from the cleaned data._

## Portfolio KPIs

- Overall on-time delivery rate: **82.8%**
- Overall defect rate: **2.15%**
- Average lead time: **16.5 days**
- Total purchase spend (analysis window): **$175,046,772**
- Total freight cost: **$2,336,577**
- Median inventory turnover: **17.27x**

## Top suppliers (composite scorecard)

| supplier_name | on_time_rate | defect_rate_pct | avg_lead_time | composite_score | grade |
| --- | --- | --- | --- | --- | --- |
| Lumen Office Supply | 93.8 | 1.11 | 9.6 | 95.6 | A |
| Aurora Components | 95.0 | 0.91 | 8.3 | 93.6 | A |
| Ironclad Hardware | 91.9 | 1.06 | 7.7 | 90.7 | A |
| Cascade Supply Co | 94.1 | 1.41 | 10.2 | 87.3 | A |
| Evergreen Materials | 89.1 | 1.23 | 10.1 | 83.5 | B |

## Lowest-rated suppliers

| supplier_name | on_time_rate | defect_rate_pct | avg_lead_time | composite_score | grade |
| --- | --- | --- | --- | --- | --- |
| Dongfeng Manufacturing | 67.3 | 3.47 | 27.4 | 23.7 | D |
| Ganges Textiles | 76.2 | 4.23 | 27.8 | 19.6 | D |
| Monsoon Raw Goods | 67.6 | 4.58 | 31.7 | 1.8 | D |

## Cost & inventory risks

- Products with a >5% unit-cost increase over the window: **16**
- Steepest increase: **Hex Bolt Set HAR-060** at **14.0%**
- Products with chronic stockouts (>10% of weeks): **18**
- Supplier responsible for the most cumulative delay: **Jade River Chemicals** (**329 late-days**)
