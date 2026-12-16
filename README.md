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

[Run it locally](#reproduce-both-reviews)

The default [Docker Compose run](docker-compose.yml) replays two archived datasets. [Python](src/pipeline.py) prepares each release. [Warehouse SQL](src/warehouse/) checks the figures inside PostgreSQL before publication. [dbt](dbt/models/) then builds seven views for reporting and alerts.

```mermaid
flowchart LR
    SEC["SEC filings and controls"] --> T["Reconcile quarters"]
    NY["NY SPARCS records"] --> H["Validate hospital groups"]
    T --> P{"Release checks pass?"}
    H --> P
    P -->|Yes| A["Publish in PostgreSQL"]
    P -->|No| K["Keep previous release"]
    A --> V["dbt views"]
    V --> C["Compare with saved reports"]
    V --> M["Cost and volume alerts"]
```

Each dataset publishes independently. A failed release leaves its previous figures available. The [report check](tests/check_reports.py) compares the rebuilt views with saved CSVs and Excel values. Power BI loads its own embedded snapshot separately.

## From source records to reporting views

| Workflow | Before publication | After publication |
| --- | --- | --- |
| Target | Python matches 30 filing components to eight quarters. PostgreSQL calculates margins with and without refunds. | [finance_contract](dbt/models/staging/finance_contract.sql) reads approved quarters. [finance_review](dbt/models/marts/finance_review.sql) adds gross profit in dollars. |
| Albany Memorial | Python and SQL independently calculate the cost change for 522 diagnosis and severity pairs. The [loader](src/warehouse/facility.py) compares the results and holds batches with invalid rows. | [stg_hospital_bridge](dbt/models/staging/stg_hospital_bridge.sql) reads approved groups. [fct_hospital_cost_bridge](dbt/models/marts/fct_hospital_cost_bridge.sql) adds the difference between current and prior costs. |

<details>
<summary>Trace one figure · Target’s $994M refund in Q2 FY2026</summary>

The [adjustments file](data/controls/target_adjustments.csv) records the refund. [Python](src/target.py) matches it to the quarter. [PostgreSQL](src/warehouse/target_metrics.sql) subtracts it from $8.936B in reported gross profit before dividing by $26.539B in sales. Gross margin falls from **33.67% to 29.93%** in the adjusted calculation.

[View the eight reconciled quarters](data/exports/target_eight_quarters.csv).

</details>

![dbt Docs showing approved sources, staging models, facility name history, reporting views, alerts and tests](docs/images/dbt_lineage.png)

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
