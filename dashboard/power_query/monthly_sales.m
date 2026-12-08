ImportCsv("monthly_sales.csv", {
    {"month_start", type date}, {"complete_month", type logical},
    {"gross_sales", Currency.Type}, {"credit_magnitude", Currency.Type},
    {"net_sales", Currency.Type}, {"purchase_invoices", Int64.Type},
    {"average_purchase_invoice_value", type number}
})
