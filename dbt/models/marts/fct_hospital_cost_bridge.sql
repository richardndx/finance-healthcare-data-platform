select
    h.*,
    current_cost - prior_cost as estimated_cost_change
from {{ ref('stg_hospital_bridge') }} as h
