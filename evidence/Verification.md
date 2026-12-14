# Verification record

Executed with Python 3.12, PostgreSQL 16.2, dbt-core 1.12.8 and dbt-postgres 1.9.1.

| Check | Observed result |
|---|---|
| Python suite with PostgreSQL integration enabled | 14 passed |
| dbt build on CI target | 7 view models, 1 snapshot and 7 tests passed; 1 exposure |
| Static dbt docs | Generated from the warehouse catalog |
| Synthetic hospital bridge | $50,500 change, four group pairs, $7,500 net coverage effect |
| Injected warehouse failure | Both Target and hospital retained the prior approved release |
| Suppressed hospital cost | Bad row captured, candidate held, approved pointer preserved |
| Live facility 4, 2016–2017 | 829 rows, 522 pairs, 0 quarantined, -$3,079,306.57 estimated change |
| Replayed archived source after a separate live fetch | Same batch ID; replay status |
| Q3 FY2026 statement controls | Earnings release and SEC consolidated statements agree on sales, cost and operating income |
| Target fiscal calendar | Tests cover a 52-week and a 53-week year |
| SEC mapper | Eight quarters from SEC Companyfacts and five inline filings matched independent issuer controls. Both Q4s derived from annual minus nine-month facts. Amendment cutoff tested with fixtures. |

The PostgreSQL and dbt checks ran directly in a disposable database. The recorded checks ran outside Docker Compose and GitHub Actions. The eight-quarter Target release was published to PostgreSQL and replayed with the same ID. Its Q2 FY2026 cost ratio triggered the monitor against six prior quarters. Cloud hosting and Pages publication remain unverified.

Albany batch SHA-256: 2ece8ccdfa11ec429374c5c7cf97d3607de9d023415d7a579dc7b5e68f3cb5f1. This hash includes the facility, prior year and canonically ordered payload.

## Report and planning checks

The Target release published and replayed with ID c552cbb05d6ad6ceb793e2169afa09beeb72e6f54dba6db829e2790608de924c. The eight-quarter comparison includes 30 signed XBRL components. Source URLs and file hashes are in target_sec/source_manifest.json.

The browser report was opened and rendered in Chromium. Selecting diagnosis 194 returned a matched unit-cost reduction of $228,703. Changing Target persistence from 50% to 0% moved incremental gross profit from $5.87M to $0. Fifteen native Power BI report/project definition files passed validation against Microsoft JSON schemas. The native visual layout and Desktop model refresh have not been tested in Power BI Desktop. The exported images are from the browser edition.
