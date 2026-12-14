select fiscal_year * 4 + quarter as fiscal_quarter_key,
       fiscal_year, quarter, sales_usd, cost_usd, gross_profit_effect_usd,
       operating_usd, prior_gm, adjustment_bps, ex_current_adjustment_yoy_bps, gm, adjusted_gm, yoy_bps, release_id
from {{ source('approved', 'target_metrics') }}
