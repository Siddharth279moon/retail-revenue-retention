ImportCsv("cohort_retention.csv", {
    {"cohort_month", type date}, {"month_index", Int64.Type},
    {"activity_month", type date}, {"observation_status", type text},
    {"active_customers", Int64.Type}, {"retention_rate", type number}
})
