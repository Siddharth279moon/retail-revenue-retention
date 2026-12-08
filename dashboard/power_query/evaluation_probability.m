ImportCsv("evaluation_probability.csv", {
    {"method", type text}, {"brier_repeat", type number},
    {"log_loss_repeat", type number}, {"mean_predicted_repeat", type number},
    {"observed_repeat_rate", type number}
})
