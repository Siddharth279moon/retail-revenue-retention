ImportCsv("review_accounts.csv", {
    {"scoring_month", type date}, {"customer_id", type text},
    {"review_rank", Int64.Type}, {"inactivity_probability", type number},
    {"days_since_last_purchase", type number},
    {"purchase_invoices_30d", Int64.Type}, {"purchase_invoices_90d", Int64.Type},
    {"gross_purchase_sales_90d", Currency.Type},
    {"posted_merchandise_credits_90d", Currency.Type},
    {"in_top_10pct", type logical}, {"in_top_20pct", type logical}
})
