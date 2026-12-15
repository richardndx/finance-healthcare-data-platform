# Financial and healthcare reporting

Which gains belong in next year’s budget? These two independent case studies use public records to separate recurring performance from a one-time refund and changes in the patients a hospital served.

| Planning review | Evidence | Recommendation |
|---|---|---|
| [Target gross margin](docs/Target_margin_memo.md) | 8 quarters, 30 signed components from 5 SEC filings | Exclude the $301M refund and test how much of the remaining gain could persist. |
| [Albany Memorial inpatient costs](docs/Hospital_decision_memo.md) | 829 SPARCS records, 5,029 discharges, 522 diagnosis and severity groups | Compare the same groups in both years before setting a savings target. |

The [Python pipeline](src/pipeline.py) validates each release in PostgreSQL before seven [dbt views](dbt/models/) serve the reports. [Release checks](tests/test_publication.py) simulate failures and confirm that prior results stay available.

[Decision briefs (PDF)](docs/Finance_BI_Case_Studies.pdf) · [Planning workbook](docs/Planning.xlsx) · [Power BI project](bi/Finance.pbip) · [Reconciliation checks](docs/Verification.md)

## Target | Set the gross margin baseline

**Leave the $301 million tariff refund out of the recurring forecast.** It accounted for 111 basis points of Target’s Q3 FY2026 gross margin. After removing it, margin was still 117 basis points above the same quarter last year.

For every $1 billion of assumed sales, the workbook models **$0, $5.87 million or $11.74 million** in additional gross profit if 0%, 50% or 100% of the adjusted gain persists. Check the next quarter’s merchandising disclosures before adopting that assumption.

[Read the margin memo](docs/Target_margin_memo.md) · [Review eight quarters](data/exports/target_eight_quarters.csv) · [Trace the SEC filings](data/raw/target_sec/source_manifest.json)

<details>
<summary>View the margin and forecast dashboard</summary>

![Target quarterly margins and planning scenarios](docs/images/Target_preview.png)

</details>

## Albany Memorial | Assess a proposed savings target

**Investigate heart failure and septicemia before budgeting for repeat savings.** Estimated inpatient costs fell $3.08 million from 2016 to 2017. Groups that appeared in only one year moved costs by $6.06 million in both directions combined. Their net effect was an $859,000 decline.

Within comparable diagnosis and severity groups, lower costs per discharge accounted for $1.52 million. Heart failure and septicemia together accounted for about $426,000 of that amount. Cost accounting should check whether coding, service patterns or cost reporting changed.

[Read the cost memo](docs/Hospital_decision_memo.md) · [Inspect all 522 diagnosis and severity groups](data/exports/albany_memorial_bridge.csv)

<details>
<summary>View the inpatient cost dashboard</summary>

![Albany Memorial cost changes by volume, mix, unit cost and coverage](docs/images/Albany_preview.png)

</details>

## How the numbers reach the reports

1. [Python](src/pipeline.py) reads archived SEC filings and New York SPARCS records. The Target review checks filing components against [quarterly controls](data/controls/). The hospital review checks each row and records exceptions.
2. [PostgreSQL](src/warehouse/) checks each candidate before publication. For Albany, SQL and Python independently calculate four cost effects for every diagnosis and severity pair. If a check fails, the prior approved release stays available.
3. [dbt](dbt/models/) reads approved results, builds reporting views and flags unusual changes in cost ratios and discharge counts. Start with [finance_review](dbt/models/marts/finance_review.sql) or [fct_hospital_cost_bridge](dbt/models/marts/fct_hospital_cost_bridge.sql).

The [Power BI project](bi/) contains a snapshot. Open Finance.pbip with both sibling folders in Power BI Desktop. The previews above come from the [browser report](docs/Finance_Dashboard.html), which you can download and open locally. Rebuilding the warehouse leaves these snapshots unchanged.

## Reproduce both reviews

Run from the repository root with Docker Compose. The included archives are sufficient for both reviews.

```sh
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
