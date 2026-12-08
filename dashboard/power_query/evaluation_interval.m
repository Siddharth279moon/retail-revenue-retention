ImportCsv("evaluation_interval.csv", {
    {"scope", type text}, {"capacity_label", type text},
    {"selected_minus_recency", type number}, {"bootstrap_lower", type number},
    {"bootstrap_upper", type number}, {"replicates", Int64.Type}
})
