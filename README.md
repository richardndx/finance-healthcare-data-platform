# Financial & Healthcare Data Platform

**Python · PostgreSQL · dbt · Docker Compose · GitHub Actions · Power BI**

How much of a favorable change belongs in next year’s budget? This pipeline reconciles Target’s SEC filings and Albany Memorial’s inpatient cost records to separate changes in operating performance from refunds and shifts in the patient population.

[Interactive dashboard](bi/Finance_Dashboard.html) · [Power BI project](bi/Finance.pbip) · [Decision briefs](evidence/Finance_BI_Case_Studies.pdf) · [Verification record](evidence/Verification.md)

## Target margin forecast

**Exclude the $301M tariff refund from the recurring forecast.** It contributed 111 basis points to Q3 FY2026 gross margin. After removing it, margin still rose 117 basis points year over year. If half that improvement persists, gross profit would increase by **$5.87M per $1B of comparable sales**. Check the next quarter’s merchandising disclosures before adopting that scenario.

[Margin memo](evidence/Target_margin_memo.md) · [Excel scenarios](docs/Planning.xlsx) · [Eight reconciled quarters](evidence/target_eight_quarters.csv) · [SEC sources](evidence/target_sec/source_manifest.json)

![Target quarterly margins and forecast scenarios](bi/Target_preview.png)

## Albany Memorial inpatient costs

**Review heart failure and septicemia before setting a savings target.** Estimated inpatient costs fell $3.08M from 2016 to 2017 across 5,029 discharges. Changes in which diagnosis and severity groups appeared accounted for $859K of the decline. Among comparable groups, lower unit costs explained $1.52M, including about **$426K** from those two diagnoses. Check coding, cost reporting and service patterns with cost accounting.

[Cost memo](evidence/Hospital_decision_memo.md) · [Reconciliation across 522 groups](evidence/albany_memorial_bridge.csv)

![Albany Memorial cost changes by volume, case mix, unit cost and group coverage](bi/Albany_preview.png)

## Architecture

| Layer | Responsibility |
|---|---|
| [Python](src/pipeline.py) | Load SEC and NY SPARCS archives, fingerprint inputs with SHA-256 and quarantine invalid rows. |
| [PostgreSQL](sql/) | Reconcile [Target financial statements](sql/target/) and [hospital costs](sql/hospital/) independently. Failed releases leave the last approved data available. |
| [dbt](dbt/) | Build seven reporting views, track facility names with a snapshot and test reconciliations. |
| [Power BI](bi/) | Report approved snapshots by quarter, diagnosis and severity. |

[Continuous integration](.github/workflows/ci.yml) checks Python, PostgreSQL and dbt, including simulated failures. Separate workflows handle [hospital backfills](.github/workflows/hospital-backfill.yml) and [lineage documentation](.github/workflows/docs.yml).

## Run locally

From the repository root, use Docker Compose to start PostgreSQL, replay both archived datasets and build the dbt models. No cloud credentials are required.

```sh
docker compose up --build -d
docker compose logs -f pipeline
```

After the pipeline exits successfully, connect to PostgreSQL at `127.0.0.1:55432` using the [local settings](docker-compose.yml). Open the downloaded HTML dashboard locally or open `bi/Finance.pbip` in Power BI Desktop with its sibling folders intact.

```sh
# Replay Target or refresh Albany from NY SPARCS
docker compose run --rm pipeline python src/pipeline.py target-eight
docker compose run --rm pipeline python src/pipeline.py hospital --facility 4 --prior-year 2016

# Stop services and retain the warehouse volume
docker compose down
```
