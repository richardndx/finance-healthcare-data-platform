select * from {{ ref('fct_hospital_cost_bridge') }}
where abs(change-volume-mix-unit_cost-coverage)>0.0001 or change<>current_cost-prior_cost
