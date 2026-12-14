-- Keep reported and adjustment-free gross profit in dollars alongside margin rates.
select
    q.*,
    sales_usd - cost_usd as gross_profit_usd,
    sales_usd - cost_usd - gross_profit_effect_usd as adjusted_gross_profit_usd
from {{ ref('finance_contract') }} as q
