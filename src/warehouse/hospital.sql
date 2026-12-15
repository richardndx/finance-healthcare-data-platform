create schema if not exists raw;
create schema if not exists audit;
create schema if not exists curated;
create schema if not exists published;
create table if not exists audit.hospital_runs (
 run_id uuid primary key, started_at timestamptz default now(), finished_at timestamptz,
 status text not null, batch_id text, row_count int, rejected_count int, detail text
);
create table if not exists raw.sparcs_batches (
 batch_id text primary key, facility text not null, prior_year int not null,
 loaded_at timestamptz default now(), payload jsonb not null
);
create table if not exists audit.quarantined_records (
 batch_id text references raw.sparcs_batches, row_number int, run_id uuid references audit.hospital_runs,
 failure_reason text not null, primary key(batch_id,row_number)
);
create table if not exists curated.sparcs_groups (
 batch_id text references raw.sparcs_batches, facility text, yr int, drg text, severity int,
 cases int not null, rate numeric not null, facility_name text, drg_description text,
 primary key(batch_id,facility,yr,drg,severity)
);
create table if not exists published.hospital_releases (
 facility text, prior_year int, batch_id text references raw.sparcs_batches,
 published_at timestamptz default now(), primary key(facility,prior_year)
);
create or replace view audit.hospital_exceptions as
 select q.*, b.payload -> (q.row_number-1) as raw_payload
 from audit.quarantined_records q join raw.sparcs_batches b using(batch_id);

-- Reconcile every candidate against the independent Python calculation before release.
create or replace view curated.hospital_bridge as
with paired as (
    select g.batch_id, g.facility, b.prior_year, g.drg, g.severity,
        max(cases) filter (where yr = b.prior_year) as prior_cases,
        max(cases) filter (where yr = b.prior_year + 1) as current_cases,
        max(rate) filter (where yr = b.prior_year) as prior_rate,
        max(rate) filter (where yr = b.prior_year + 1) as current_rate
    from curated.sparcs_groups g
    join raw.sparcs_batches b using (batch_id, facility)
    group by g.batch_id, g.facility, b.prior_year, g.drg, g.severity
), matched as (
    -- Groups present in only one year belong entirely to the coverage effect.
    select *,
        sum(prior_cases) filter (where current_cases is not null) over w as prior_total,
        sum(current_cases) filter (where prior_cases is not null) over w as current_total
    from paired
    window w as (partition by batch_id)
), effects as (
    select *,
        case when prior_cases is not null and current_cases is not null
            then (current_total - prior_total) * prior_cases * prior_rate / nullif(prior_total, 0)
            else 0 end as volume,
        coalesce(current_cases * current_rate, 0) - coalesce(prior_cases * prior_rate, 0) as change
    from matched
)
select batch_id, facility, prior_year, drg, severity,
    coalesce(prior_cases, 0) as prior_cases, coalesce(current_cases, 0) as current_cases,
    coalesce(prior_cases * prior_rate, 0) as prior_cost,
    coalesce(current_cases * current_rate, 0) as current_cost,
    volume,
    coalesce((current_cases - prior_cases) * prior_rate - volume, 0) as mix,
    coalesce(current_cases * (current_rate - prior_rate), 0) as unit_cost,
    case when prior_cases is null or current_cases is null then change else 0 end as coverage,
    change
from effects;

create or replace view published.hospital_bridge as
select h.*
from curated.hospital_bridge h
join published.hospital_releases r using (batch_id, facility, prior_year);
