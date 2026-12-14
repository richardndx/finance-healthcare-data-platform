with observations as (
 select g.*,r.published_at,row_number() over (
 partition by g.facility,g.yr order by r.published_at desc,g.batch_id,g.drg,g.severity
 ) as recency
 from {{ source('curated','sparcs_groups') }} g
 join {{ source('approved','hospital_releases') }} r using(batch_id)
 where g.facility_name is not null
)
select facility || '/' || yr::text as facility_year_key,facility,yr,facility_name
from observations where recency=1
