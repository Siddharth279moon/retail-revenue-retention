"""Render Phase C figures from the SQL-produced CSVs only."""

import csv
import os
from pathlib import Path

config_dir = Path(".local/matplotlib").resolve()
config_dir.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(config_dir))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


TABLES = Path("reports/tables")
FIGURES = Path("reports/figures")


def read_table(name):
    with (TABLES / f"{name}.csv").open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def values(rows, column, scale=1):
    return [float(row[column]) / scale for row in rows]


def finish(fig, name):
    fig.tight_layout()
    fig.savefig(FIGURES / f"{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def run():
    FIGURES.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "figure.facecolor": "white"})
    months = read_table("monthly_performance")
    dates = [row["month_start"][:7] for row in months]
    x = np.arange(len(months))
    ticks = x[::3]

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(x, values(months, "gross_sales", 1e6), label="Gross purchases", linewidth=2)
    ax.plot(x, values(months, "net_sales", 1e6), label="Net merchandise sales", linewidth=2)
    ax.bar(x, values(months, "credit_magnitude", 1e6), label="Credit magnitude", alpha=.55)
    ax.axvspan(23.5, 24.5, color="0.9", label="Partial Dec 2011")
    ax.set(title="Monthly merchandise sales and posted credits", ylabel="£ millions",
           xticks=ticks, xticklabels=[dates[i] for i in ticks])
    ax.legend(ncol=2, loc="upper left")
    finish(fig, "01_monthly_sales")

    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.bar(x, values(months, "identified_gross_sales", 1e6), label="Identified customers")
    ax.bar(x, values(months, "unidentified_gross_sales", 1e6),
           bottom=values(months, "identified_gross_sales", 1e6), label="Missing customer ID")
    ax.axvspan(23.5, 24.5, color="0.9")
    ax.set(title="Gross purchase sales by customer ID coverage", ylabel="£ millions",
           xticks=ticks, xticklabels=[dates[i] for i in ticks])
    ax.legend()
    finish(fig, "02_customer_id_coverage")

    fig, axes = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
    factor_columns = [
        ("active_identified_customers", "Active identified customers", 1),
        ("invoices_per_active_identified_customer", "Invoices per active customer", 1),
        ("average_identified_purchase_invoice_value", "Average identified invoice value (£)", 1),
    ]
    for ax, (column, label, scale) in zip(axes, factor_columns):
        ax.plot(x, values(months, column, scale), marker=".", linewidth=1.5)
        ax.set_ylabel(label)
        ax.axvspan(23.5, 24.5, color="0.9")
    axes[0].set_title("Identified gross sales = customers × invoices/customer × value/invoice")
    axes[-1].set(xticks=ticks, xticklabels=[dates[i] for i in ticks])
    finish(fig, "03_identified_sales_factors")

    concentration = read_table("customer_concentration")
    cx = np.arange(len(concentration))
    fig, ax = plt.subplots(figsize=(11, 5))
    for column, label in [("top_10_share", "Top 10 customers"),
                          ("top_1_percent_share", "Top 1% of customers"),
                          ("top_10_percent_share", "Top 10% of customers")]:
        ax.plot(cx, values(concentration, column, .01), label=label, linewidth=1.8)
    ax.set(title="Share of identified gross purchases by monthly customer rank",
           ylabel="Share (%)", xticks=cx[::3],
           xticklabels=[row["month_start"][:7] for row in concentration[::3]])
    ax.legend()
    finish(fig, "04_customer_concentration")

    cohorts = read_table("cohort_retention")
    cohort_names = sorted({row["cohort_month"][:7] for row in cohorts})
    matrix = np.full((len(cohort_names), 25), np.nan)
    for row in cohorts:
        if row["observation_status"] == "complete":
            matrix[cohort_names.index(row["cohort_month"][:7]), int(row["month_index"])] = float(row["retention_rate"]) * 100
    cmap = plt.colormaps["YlGnBu"].copy()
    cmap.set_bad("#eeeeee")
    fig, ax = plt.subplots(figsize=(12, 8))
    im = ax.imshow(matrix, aspect="auto", cmap=cmap, vmin=0, vmax=100)
    ax.set(title="Monthly purchase activity by first-observed-purchase cohort",
           xlabel="Months since first observed purchase (gray = future or partial)", ylabel="Cohort month",
           xticks=np.arange(0, 25, 2), yticks=np.arange(len(cohort_names)), yticklabels=cohort_names)
    fig.colorbar(im, ax=ax, label="Active / original cohort (%)")
    finish(fig, "05_cohort_retention")

    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.bar(x, values(months, "same_month_credit_to_gross_ratio", .01), color="#ad6c42")
    ax.axvspan(23.5, 24.5, color="0.9")
    ax.set(title="Posted merchandise credit magnitude / same-month gross purchases",
           ylabel="Ratio (%)", xticks=ticks, xticklabels=[dates[i] for i in ticks])
    ax.text(.01, .98, "Posting-period ratio; credits may refer to earlier purchases.",
            transform=ax.transAxes, va="top", fontsize=9)
    finish(fig, "06_credit_to_gross_ratio")
    print("Saved 6 figures in reports/figures")


if __name__ == "__main__":
    run()
