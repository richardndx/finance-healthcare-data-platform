select h.*,current_cost-prior_cost as estimated_cost_change
from {{ ref('int_hospital_bridge') }} h
join {{ source('approved','hospital_releases') }} r using(batch_id,facility,prior_year)
