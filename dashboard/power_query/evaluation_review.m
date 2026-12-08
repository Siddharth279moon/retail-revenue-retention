ImportCsv("evaluation_review.csv", {
    {"scoring_month", type date}, {"method", type text},
    {"capacity_label", type text}, {"eligible_accounts", Int64.Type},
    {"review_slots", Int64.Type}, {"inactivity_cases", Int64.Type},
    {"inactive_captured", Int64.Type}, {"precision", type number},
    {"recall", type number}, {"background_inactivity_prevalence", type number}
})
