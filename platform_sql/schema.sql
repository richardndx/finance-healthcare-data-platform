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
