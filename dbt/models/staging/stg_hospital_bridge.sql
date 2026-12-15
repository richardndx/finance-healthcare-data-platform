-- The published view excludes held batches and superseded releases.
select
    batch_id, facility, prior_year, drg, severity,
    prior_cases, current_cases, prior_cost, current_cost,
    volume, mix, unit_cost, coverage, change
from {{ source('approved', 'hospital_bridge') }}
