create or replace view curated.hospital_bridge as
{{ bridge_query('curated.sparcs_groups','raw.sparcs_batches') }};
create or replace view published.hospital_bridge as
 select h.* from curated.hospital_bridge h join published.hospital_releases r using(batch_id,facility,prior_year);
