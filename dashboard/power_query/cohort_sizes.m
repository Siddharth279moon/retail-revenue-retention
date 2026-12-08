ImportCsv("cohort_sizes.csv", {
    {"cohort_month", type date}, {"cohort_size", Int64.Type},
    {"cohort_note", type text}
})
