# Target | How much of the Q3 FY2026 margin improvement belongs in the plan?

**Recommendation.** Exclude the $301 million tariff refund from the recurring gross-margin baseline. Evaluate the remaining improvement against the next quarter's merchandising disclosures before carrying it into the forecast.

| USD millions except margins | Q3 FY2025 | Q3 FY2026 |
|---|---:|---:|
| Net sales | 25,270 | 27,067 |
| Cost of sales | 18,137 | 18,808 |
| Gross profit | 7,133 | 8,259 |
| Reported gross margin | 28.23% | 30.51% |

On unrounded inputs, reported gross margin improved by about **229 basis points**. The refund contributed **111 basis points** of current-quarter sales. Removing it leaves approximately **117 basis points** of improvement over the prior year's reported margin. Round the components only after calculating them. This residual can reflect product mix, costs, and other changes.

## Planning sensitivity

The [workbook](Planning.xlsx) applies the unrounded margin change to $1 billion of assumed comparable sales. The amounts below are scenarios for the planning discussion. Use a comparable seasonal baseline for an actual forecast.

| Share of adjusted improvement retained | Additional gross profit |
|---|---:|
| 0% | $0 |
| 50% | $5,869,845 |
| 100% | $11,739,689 |

## Filing reconciliation

The [component schedule](../data/exports/target_review.csv) links each reported amount to a filing. For FY2024 and FY2025, subtract nine-month results from the full year to isolate Q4. For example, FY2024 sales of $106.566 billion less $75.651 billion through Q3 give $30.915 billion for Q4. The [report check](../tests/check_reports.py) repeats the calculation for sales, cost of sales and operating income and checks the workbook’s saved scenario values against the warehouse.

The accompanying Q3 controls use Target's November 18 earnings release. The availability date for the XBRL comparison can be later than the release. The eight-quarter warehouse release also passes these controls. Q2 FY2026 contained $994 million of tariff refunds and triggered the cost-of-sales-ratio monitor. Investigate that disclosed item before interpreting the flag as an ongoing shift.

[Target Q3 FY2026 earnings release, consolidated statements and tariff refund footnote](https://corporate.target.com/press/release/2026/11/target-corporation-reports-third-quarter-earnings)

[SEC filing cross-check, accession 0000027419-26-000053, consolidated statements](https://www.sec.gov/Archives/edgar/data/27419/000002741926000053/R2.htm)
