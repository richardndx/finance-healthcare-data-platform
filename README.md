# Financial & Healthcare Data Platform

I built two reporting workflows in Python and PostgreSQL to answer one planning question. How much of last year’s improvement should carry into the next budget? Seven dbt views expose approved figures and flag unusual changes.

[Power BI project](bi/Finance.pbip) · [Excel scenarios](docs/Planning.xlsx) · [Decision briefs](docs/Finance_BI_Case_Studies.pdf) · [15 Python tests + 7 dbt tests](https://github.com/richardndx/finance-healthcare-data-platform/actions/runs/49649151152)

| [Target · Gross margin](docs/Target_margin_memo.md) | [Albany Memorial · Inpatient costs](docs/Hospital_decision_memo.md) |
| --- | --- |
| **117 basis points of improvement** remained after removing a $301M tariff refund from Q3 FY2026. Exclude the refund from next year’s baseline. | **$3.08M lower estimated costs** in 2017 included an $859K decline from groups present in only one year. Compare like groups before setting a savings target. |
| [![Target margin trends and forecast scenarios](docs/images/Target_preview.png)](docs/images/Target_preview.png) | [![Albany cost changes by volume, mix, unit cost and coverage](docs/images/Albany_preview.png)](docs/images/Albany_preview.png) |

*Select either image to enlarge the [browser report](docs/Finance_Dashboard.html) preview. The [Power BI model](bi/Finance.SemanticModel/model.bim) uses a saved snapshot.*

## Architecture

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

**What happens when a hospital load fails?** The [hospital loader](src/warehouse/facility.py) quarantines invalid rows and holds the batch. The [publication tests](tests/test_publication.py) replay a batch and inject failures to verify that the prior approved figures stay available.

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
