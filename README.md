# Financial & Healthcare Data Platform

| Planning decision | [Target · Gross margin](docs/Target_margin_review.md) | [Albany Memorial · Inpatient costs](docs/Hospital_cost_review.md) |
| --- | --- | --- |
| **Business question** | Did Q3 FY2026 gross margin improve without the tariff refund? | How much of the 2016–2017 cost decline came from lower costs per discharge? |
| **Answer** | Excluding the $301M refund, gross margin rose **117 basis points** year over year. The refund itself added 111 basis points to reported margin. | Lower unit costs within matched diagnosis and severity groups accounted for **$1.52M (49%)** of the $3.08M estimated decline. |
| **Recommendation** | Keep the refund out of the forecast. If half the remaining gain persists, gross profit rises by **$5.87M per $1B of sales**. | Before budgeting for repeat savings, check coding and service changes for heart failure and septicemia. Together they explain **$426K** of the unit cost decline. |
| **Power BI** | [![Target gross margin and the 50% planning scenario](docs/images/Target_PowerBI.webp)](docs/images/Target_PowerBI.webp) | [![Albany Memorial cost breakdown and diagnosis-level changes](docs/images/Albany_PowerBI.webp)](docs/images/Albany_PowerBI.webp) |

Select either screenshot to enlarge it. The [Power BI project](bi/Finance.pbip) contains a saved snapshot. Open it in Power BI Desktop and select **Home → Refresh** to load the embedded data.

[Excel scenarios](docs/reports/Margin_Planning.xlsx) · [Decision briefs](docs/reports/Financial_Analysis.pdf) · [Browser report](docs/reports/Finance_Dashboard.html) · [15 Python tests + 7 dbt tests](https://github.com/richardndx/finance-healthcare-data-platform/actions/runs/49649151152)

## Architecture

I built a Python and PostgreSQL pipeline to reconcile SEC filings and New York SPARCS hospital records. Seven dbt views provide approved figures for reporting and flag unusual changes in costs and discharge volumes.

**Python · SQL · PostgreSQL · dbt · Docker · GitHub Actions · Power BI · Excel**

```mermaid
flowchart LR
    SEC["SEC filings"] --> P["Python validation"]
    NY["NY SPARCS"] --> P
    P --> DB[("PostgreSQL")]
    DB -->|Approved| V["dbt views"]
    DB -->|Held| Q["Audit exceptions"]
    V --> R["Reporting snapshots"]
    V --> A["Cost and volume alerts"]
```

**Failed loads.** The [hospital loader](src/warehouse/facility.py) quarantines invalid rows and holds the batch. The [publication tests](tests/test_publication.py) replay a batch and inject failures to verify that the prior approved figures stay available.

## From source records to reporting views

![dbt Docs showing approved sources, staging models, facility name history, reporting views, alerts and tests](docs/images/dbt_lineage.png)

| Follow the data | What the code checks |
| --- | --- |
| [SEC components](data/exports/target_review.csv) → [Margin model](dbt/models/marts/finance_review.sql) | Reconcile 30 signed components from five filings across eight quarters. Derive Q4 by subtracting nine-month figures from annual results. |
| [Hospital SQL](src/warehouse/hospital.sql) → [Cost model](dbt/models/marts/fct_hospital_cost_bridge.sql) | Check 829 SPARCS records covering 5,029 discharges. Compare SQL and Python calculations for volume, mix, unit cost and coverage across 522 groups. |
| [Facility metadata](dbt/models/intermediate/facility_year_metadata.sql) → [dbt snapshot](dbt/snapshots/facility_names.sql) | Retain previous facility names when the source changes. |

## Release checks

The [report check](tests/check_reports.py) matched all 14 exported fields for each quarter and hospital group. It also reproduced the workbook’s **$5.87M gross profit scenario** if half the adjusted margin gain persists on $1B of sales.

![Local PostgreSQL replay showing matched exports, Excel scenarios, annual costs relative to charges and group coverage](docs/images/report_checks.png)

<details>
<summary>GitHub Actions · View the passing warehouse build</summary>

[![GitHub Actions run 7 showing the successful warehouse job](docs/images/ci_tests.png)](https://github.com/richardndx/finance-healthcare-data-platform/actions/runs/49649151152)

The [CI workflow](.github/workflows/ci.yml) runs Python tests, rebuilds both archived datasets, runs dbt, checks the reports and generates lineage documentation.

</details>

## Reproduce both reviews

The repository includes both source archives. If you already have a local copy, run the Docker Compose commands from its root.

```sh
git clone https://github.com/richardndx/finance-healthcare-data-platform.git
cd finance-healthcare-data-platform
docker compose up --build -d
docker compose logs -f pipeline
```

After the pipeline exits successfully, compare the archived release with both exports and the saved Excel scenarios. This read-only check is specific to the included reporting periods.

```sh
docker compose run --rm pipeline python tests/check_reports.py
```

To inspect the results directly, connect to PostgreSQL at `127.0.0.1:55432` using the [local settings](docker-compose.yml). Check the values against the [saved exports](data/exports/).

```sql
select fiscal_year, quarter, adjustment_bps, ex_current_adjustment_yoy_bps
from dbt_demo.finance_review
where fiscal_year = 2026 and quarter = 3;

select count(*) as groups, sum(change) as estimated_cost_change
from dbt_demo.fct_hospital_cost_bridge
where facility = '4' and prior_year = 2016;
```

Expect 522 groups and a change of −$3,079,306.57 for Albany. Run `docker compose down` to stop the services and retain the database volume.

[Release checks and refresh commands](docs/Verification.md) · [Automated tests](.github/workflows/ci.yml) · [Hospital backfill](.github/workflows/hospital-backfill.yml)
