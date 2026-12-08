ImportCsv("sales_coverage.csv", {
    {"month_start", type date}, {"id_status", type text},
    {"gross_sales", Currency.Type}
})
