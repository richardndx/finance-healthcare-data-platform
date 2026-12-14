-- Return failures, not passing rows. An empty or mixed-release source also fails.
with bad as (
  select fiscal_quarter_key from {{ ref('finance_review') }}
  where sales_usd <= 0 or gm is null or adjusted_gm is null
    or gross_profit_usd is null or adjusted_gross_profit_usd is null
    or gross_profit_usd <> sales_usd - cost_usd
    or gross_profit_usd - adjusted_gross_profit_usd <> gross_profit_effect_usd
    or abs(gm - (sales_usd-cost_usd)/nullif(sales_usd,0)) > 0.00000001
    or abs(adjusted_gm - (sales_usd-cost_usd-gross_profit_effect_usd)/nullif(sales_usd,0)) > 0.00000001
), counts as (
  select count(*) as n, count(distinct release_id) as releases from {{ ref('finance_review') }}
)
select fiscal_quarter_key::text as failure from bad
union all
select 'empty or mixed release' from counts where n=0 or releases<>1
