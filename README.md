# Financial & Healthcare Data Platform

**Python · PostgreSQL · dbt · Docker Compose · GitHub Actions**

Two finance teams face the same budgeting question. How much of a favorable change can they expect to see again? This project uses public filings and hospital data to separate recurring performance from changes that could distort a forecast.

## Recommendations for the next budget

| Decision | What the analysis found | Recommended action |
|---|---|---|
| [Target margin forecast](evidence/Target_margin_memo.md) | A $301M tariff refund accounted for 111 basis points of the reported improvement. Gross margin still rose 117 basis points year over year after removing it. | Exclude the refund from the recurring baseline. Model how much of the remaining gain could persist, then check the next quarter’s disclosures before raising the forecast. |
| [Albany Memorial cost budget](evidence/Hospital_decision_memo.md) | Estimated costs fell $3.08M. Changes in which patient groups appeared in the data accounted for $859K of the decline. | Budget from comparable groups. Review the largest unit-cost declines with cost accounting before committing to a savings target. |

[Pipeline code](pipeline.py) · [dbt models](dbt_demo/models) · [Verification record](evidence/Verification.md) · [Dashboard](bi/Finance_Dashboard.html)

## Target — Financial Reporting & Margin Planning

**Python · PostgreSQL · dbt · Excel**

**What would a higher margin mean for gross profit?** Target’s reported gross margin rose from 28.23% in Q3 FY2025 to 30.51% in Q3 FY2026. The [Excel model](Planning.xlsx) translates the improvement after removing the refund into three planning scenarios.

| Share of adjusted improvement that persists | Additional gross profit per $1B of comparable sales |
|---|---:|
| 0% | $0 |
| 50% | $5.87M |
| 100% | $11.74M |

These scenarios show how sensitive the plan is to one assumption. Use the next merchandising disclosures to assess whether product mix or underlying costs support a higher margin.

The pipeline reconciles **8 fiscal quarters** and **30 signed XBRL components** across **5 SEC filings**. It derives standalone Q4 figures by subtracting nine-month totals from annual results.

[Margin memo](evidence/Target_margin_memo.md) · [Quarterly figures](evidence/target_eight_quarters.csv) · [Excel scenarios](Planning.xlsx) · [SEC sources](evidence/target_sec/source_manifest.json)

![Target margin and forecast scenarios](bi/Target_preview.png)

## Healthcare Finance — Inpatient Cost Analysis

**SQL · Python · Power BI**

**Where should cost accounting investigate first?** Albany Memorial’s estimated inpatient costs fell from $25.03M in 2016 to $21.95M in 2017. The largest driver was lower cost per discharge within comparable diagnosis and severity groups.

| Driver | Change in estimated cost |
|---|---:|
| Fewer discharges in matched groups | −$513,285 |
| Change in the mix of matched cases | −$187,453 |
| Lower cost per discharge in matched groups | −$1,519,718 |
| Groups entering or leaving the sample | −$858,851 |
| **Total** | **−$3,079,307** |

Start with heart failure and septicemia. Together they account for about **$426K** of the matched unit-cost decline. Check coding, service patterns and cost reporting before treating that amount as recurring savings.

The analysis reconciles 829 NY SPARCS records covering 5,029 discharges across 522 diagnosis and severity groups. Groups entering or leaving the sample generated $6.06M in combined increases and decreases, which netted to the $859K decline above.

[Hospital memo](evidence/Hospital_decision_memo.md) · [Group-level reconciliation](evidence/albany_memorial_bridge.csv) · [Power BI project](bi/Finance.pbip)

![Albany Memorial inpatient cost bridge](bi/Albany_preview.png)

## ELT and data quality

Python captures SEC and NY SPARCS inputs and fingerprints files with SHA-256. PostgreSQL holds candidate and approved releases. The pipeline quarantines invalid inputs and rolls back failed publication attempts. Seven dbt views and a snapshot support reporting and lineage.

The [verification record](evidence/Verification.md) documents **14 Python tests and 7 dbt tests** and shows how both releases survived simulated failures. GitHub Actions defines [continuous integration](.github/workflows/ci.yml), [manual hospital backfills](.github/workflows/hospital-backfill.yml) and [lineage publication](.github/workflows/docs.yml).

## Reports and source files

| Deliverable | Where to start |
|---|---|
| Interactive report with a diagnosis filter and forecast control | Open [the stand-alone dashboard](bi/Finance_Dashboard.html) locally after downloading |
| Editable Power BI project | Open [Finance.pbip](bi/Finance.pbip) in Power BI Desktop for Windows, then select Refresh. Keep its two sibling folders together. The model imports embedded release snapshots. |
| Change planning assumptions | [Planning.xlsx](Planning.xlsx), including source references and calculated examples |
| Check the findings and verification evidence | [Two decision briefs](evidence/Finance_BI_Case_Studies.pdf), [test record](evidence/Verification.md), [dbt models](dbt_demo/models) |

Both previews show the HTML dashboard. Power BI Desktop rendering and refresh remain unverified. The Power BI project defines a hospital waterfall, diagnosis slicer, severity-level detail, an eight-quarter margin chart, and an editable persistence scenario.

## Data flow

```mermaid
flowchart TD
    S["SEC Companyfacts and filings"] --> F["Fiscal period and filing reconciliation"]
    C["Issuer earnings releases"] --> F
    F --> T["Approved Target quarters"]
    N["NY SPARCS groups"] --> V["Validate hospital rows"]
    V -->|Invalid| Q["Quarantine and hold release"]
    V -->|Valid| H["Compare SQL and Python cost bridges"]
    H --> A["Approve facility and year pair"]
    T --> D["dbt reporting models"]
    A --> D
    D --> P["Published report snapshots"]
```

## Run locally

From the repository root, start PostgreSQL and replay the archived releases with Docker Compose.

```sh
docker compose up --build -d
docker compose logs -f pipeline
```

The pipeline loads the archived Albany and SEC inputs before running dbt. PostgreSQL listens on `127.0.0.1:55432`. The [Compose file](docker-compose.yml) defines the local database and credentials.

| Task | Command |
|---|---|
| Generate lineage locally after the initial build | `docker compose run --rm pipeline dbt docs generate --static --project-dir dbt_demo --profiles-dir dbt_demo --target-path /app/work/docs` then open `work/docs/static_index.html` |
| Refresh Albany from NY SPARCS | `docker compose run --rm pipeline python pipeline.py hospital --facility 4 --prior-year 2016` |
| Replay Target from archived filings | `docker compose run --rm pipeline python pipeline.py target-eight` |
| Stop services and retain the warehouse | `docker compose down` |

## Validation and operations

- **Hospital releases.** The pipeline compares SQL and Python calculations at the diagnosis and severity level. If a group fails reconciliation, the last approved release stays available. A change in the source update timestamp during pagination cancels the fetch.
- **Target releases.** Eight quarterly controls in [inputs](inputs) cover Q4 FY2024 through Q3 FY2026. Issuer releases provide an independent check on fiscal periods and derived Q4 results. The adjustment removes only the disclosed tariff refund.
- **Integration tests.** Use a disposable PostgreSQL database. The [CI workflow](.github/workflows/ci.yml) includes the Python environment, dbt profile, test commands and simulated failures. The [verification record](evidence/Verification.md) lists local results.
- **Backfills.** The manual workflow takes a facility and year, limits runtime to 20 minutes and reads `DATABASE_URL` from the warehouse environment. Rebuild dbt models after publication. The default local run requires no cloud account.
