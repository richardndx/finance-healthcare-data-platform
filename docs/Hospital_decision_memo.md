# Albany Memorial Hospital | Inpatient cost review, 2016–2017

Estimated inpatient cost fell **$3.08 million**, from $25.03 million across 2,537 discharges to $21.95 million across 2,492. The largest component was lower mean cost within matched APR-DRG and severity groups. Discharges declined by 45.

| Component | Change in estimated cost |
|---|---:|
| Volume at prior mix and rates, matched groups | −$513,285 |
| Case mix at prior rates, matched groups | −$187,453 |
| Unit cost at current volumes, matched groups | −$1,519,718 |
| Groups entering or exiting the observed cohort | −$858,851 |
| Total, independently rounded | **−$3,079,307** |

**Decision.** Review heart failure (APR-DRG 194) and septicemia/disseminated infections (720) with the cost-accounting team before using the decrease in a forecast. Their matched-group unit-cost effects were approximately −$229,000 and −$197,000. Check changes in reported costs, service patterns, and coding. The separate $859,000 coverage effect reflects which groups appeared in each year. Treat its persistence as a separate planning assumption.

## Why the sample matters

| Diagnosis and severity groups | Change in estimated cost |
|---|---:|
| Present only in 2017 | +$2,598,269 |
| Present only in 2016 | −$3,457,120 |
| Net effect on the annual cost comparison | −$858,851 |

The two amounts total $6.06 million in absolute terms. Only the net decline enters the cost breakdown above. Counting the full $6.06 million as savings would overstate the improvement.

## Cross-check against charges

| Year | Discharges | Estimated cost | Estimated charges | Cost as a share of charges |
|---|---:|---:|---:|---:|
| 2016 | 2,537 | $25,034,091 | $53,516,441 | 46.78% |
| 2017 | 2,492 | $21,954,784 | $50,398,728 | 43.56% |

The [report check](../tests/check_reports.py) multiplies each group’s reported mean charge and mean cost by its discharge count. It reconciles annual costs to the reporting view, then divides total costs by total charges. The ratio describes the relationship between costs and charges. Changes in prices or case mix can also move it.

## Source and method

 For facility 4, the NY State SPARCS Cost Transparency API returned 422 groups in 2016 and 407 in 2017. Each source row supplies discharges and a mean cost. Their product estimates the group total. The union contains 522 distinct DRG/severity pairs. SQL and an independent Python Decimal implementation reconciled all four effects for each pair. These are historical estimates from a public aggregate dataset. They do not establish realized savings or identify a clinical cause.

[NY State Department of Health dataset and column definitions](https://health.data.ny.gov/Health/Hospital-Inpatient-Discharges-SPARCS-De-Identified/7dtz-qxmr)
