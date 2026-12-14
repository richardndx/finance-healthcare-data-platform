{% macro bridge_query(groups,batches) %}
with paired as (
 select g.batch_id,g.facility,b.prior_year,g.drg,g.severity,
   max(case when yr=b.prior_year then cases end) as a,
   max(case when yr=b.prior_year+1 then cases end) as z,
   max(case when yr=b.prior_year then rate end) as p,
   max(case when yr=b.prior_year+1 then rate end) as q
 from {{ groups }} g join {{ batches }} b using(batch_id,facility)
 group by g.batch_id,g.facility,b.prior_year,g.drg,g.severity
), matched as (
 select *, sum(a) filter(where z is not null) over(partition by batch_id) as n0,
           sum(z) filter(where a is not null) over(partition by batch_id) as n1
 from paired
), effects as (
 select *, case when a is not null and z is not null then (n1-n0)*a*p/nullif(n0,0) else 0 end as volume,
 coalesce(z*q,0)-coalesce(a*p,0) as change
 from matched
)
select batch_id,facility,prior_year,drg,severity,coalesce(a,0) prior_cases,coalesce(z,0) current_cases,
 coalesce(a*p,0) prior_cost,coalesce(z*q,0) current_cost,volume,
 case when a is not null and z is not null then (z-a)*p-volume else 0 end as mix,
 coalesce(z*(q-p),0) as unit_cost,
 case when a is null or z is null then change else 0 end as coverage,change
from effects
{% endmacro %}
