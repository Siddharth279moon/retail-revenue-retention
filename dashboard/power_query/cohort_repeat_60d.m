ImportCsv("cohort_repeat_60d.csv", {
    {"cohort_month", type date}, {"first_observed_customers", Int64.Type},
    {"eligible_complete_follow_up", Int64.Type}, {"incomplete_follow_up", Int64.Type},
    {"repeat_customers", Int64.Type}, {"repeat_share", type number}
})
