ImportCsv("customer_concentration.csv", {
    {"month_start", type date}, {"identified_customer_count", Int64.Type},
    {"identified_gross_sales", Currency.Type}, {"top_10_sales", Currency.Type},
    {"top_1_percent_sales", Currency.Type}, {"top_10_percent_sales", Currency.Type},
    {"top_10_share", type number}, {"top_1_percent_share", type number},
    {"top_10_percent_share", type number}
})
