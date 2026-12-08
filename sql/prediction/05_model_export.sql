-- Customer ID and scoring date are keys, not predictors. No model is fitted.
SELECT m.split_name, f.customer_id, f.scoring_at,
       f.days_since_last_purchase,
       f.purchase_invoices_30d, f.purchase_invoices_60d, f.purchase_invoices_90d,
       f.gross_purchase_sales_30d, f.gross_purchase_sales_60d, f.gross_purchase_sales_90d,
       f.average_purchase_invoice_value_90d, f.distinct_products_90d,
       f.days_since_first_observed_purchase, f.typical_purchase_gap_days,
       f.purchase_gap_observations, f.posted_merchandise_credits_90d,
       o.repeat_purchase_60d
FROM prediction.snapshot_features AS f
JOIN prediction.observed_outcomes AS o USING (customer_id, scoring_at)
JOIN prediction.split_membership AS m USING (customer_id, scoring_at)
ORDER BY f.scoring_at, f.customer_id;
