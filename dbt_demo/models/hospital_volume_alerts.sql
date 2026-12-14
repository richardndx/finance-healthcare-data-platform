select facility,prior_year,sum(prior_cases) as prior_cases,sum(current_cases) as current_cases
from {{ ref('fct_hospital_cost_bridge') }}
group by facility,prior_year
having sum(current_cases)<0.85*sum(prior_cases)
