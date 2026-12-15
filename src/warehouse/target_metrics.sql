CREATE OR REPLACE VIEW work.target_metrics AS
WITH q AS (
 SELECT *, fiscal_year*4+quarter AS seq,
 (sales_usd-cost_usd)/sales_usd AS gm,
 (sales_usd-cost_usd-gross_profit_effect_usd)/sales_usd AS adjusted_gm
 FROM work.target)
SELECT a.*, b.gm AS prior_gm, b.adjusted_gm AS prior_adjusted_gm,
 10000*(a.gm-b.gm) AS yoy_bps,
 10000*a.gross_profit_effect_usd/a.sales_usd AS adjustment_bps,
 10000*(a.adjusted_gm-b.gm) AS ex_current_adjustment_yoy_bps,
 10000*(a.adjusted_gm-b.adjusted_gm) AS both_adjusted_yoy_bps
FROM q a LEFT JOIN q b ON a.seq=b.seq+4 AND a.definition=b.definition;
