with ratios as (
 select fiscal_quarter_key,cost_usd/nullif(sales_usd,0) as ratio from {{ ref('finance_contract') }}
), history as (
 select *, avg(ratio) over w as baseline,stddev_samp(ratio) over w as sigma,count(ratio) over w as observations
 from ratios window w as (order by fiscal_quarter_key rows between 12 preceding and 1 preceding)
)
select * from history where observations>=6 and abs(ratio-baseline)>3*sigma
