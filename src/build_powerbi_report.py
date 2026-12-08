"""Assemble the local four-page PBIR report from Desktop-saved visual samples.

Run while Power BI Desktop is closed. On the first run this script preserves
Desktop-created card, line, matrix, table, slicer, and textbox JSON as templates.
The resulting PBIR is a supported Desktop project definition, but the rendered
report must still be checked in Desktop after every structural change.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "dashboard" / "Retail Revenue & Retention Intelligence.Report" / "definition"
PAGES = REPORT / "pages"
TEMPLATES = ROOT / "dashboard" / "pbir_templates"
FIRST_PAGE = "fdbb2ccd5bb452a25991"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"


def stable_id(label: str) -> str:
    return hashlib.sha1(label.encode("utf-8")).hexdigest()[:20]


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".new")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def field(table: str, name: str, *, measure: bool = False) -> dict:
    kind = "Measure" if measure else "Column"
    return {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def projection(table: str, name: str, *, measure: bool = False, label: str | None = None) -> dict:
    item = {
        "field": field(table, name, measure=measure),
        "queryRef": f"{table}.{name}",
        "nativeQueryRef": name,
    }
    if label:
        item["displayName"] = label
    return item


def group_projection(table: str, name: str) -> dict:
    item = projection(table, name)
    item["active"] = True
    return item


def load_templates() -> dict:
    TEMPLATES.mkdir(exist_ok=True)
    if not list(TEMPLATES.glob("*.json")):
        source = PAGES / FIRST_PAGE / "visuals"
        found = {}
        for path in source.glob("*/visual.json"):
            value = json.loads(path.read_text(encoding="utf-8-sig"))
            found[value["visual"]["visualType"]] = value
        for visual_type in ("cardVisual", "lineChart", "pivotTable", "tableEx", "slicer", "textbox"):
            if visual_type not in found:
                raise ValueError(f"Desktop-generated {visual_type} sample is missing")
            write_json(TEMPLATES / f"{visual_type}.json", found[visual_type])
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in TEMPLATES.glob("*.json")}


class Page:
    def __init__(self, page_id: str, title: str, templates: dict):
        self.page_id = page_id
        self.title = title
        self.templates = templates
        self.visuals = []
        self.filters = []

    def page_filter(self, table: str, column: str, literal: str) -> None:
        self.filters.append({
            "name": stable_id(self.page_id + ":filter:" + table + ":" + column),
            "field": field(table, column), "type": "Categorical", "howCreated": "User",
            "filter": {
                "Version": 2,
                "From": [{"Name": "p", "Entity": table, "Type": 0}],
                "Where": [{"Condition": {"In": {
                    "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "p"}},
                                                "Property": column}}],
                    "Values": [[{"Literal": {"Value": literal}}]],
                }}}],
            },
        })

    def add(self, visual_type: str, key: str, x: int, y: int, width: int, height: int) -> dict:
        visual = copy.deepcopy(self.templates[visual_type])
        visual["name"] = stable_id(self.page_id + ":" + key)
        visual["position"] = {
            "x": x, "y": y, "z": len(self.visuals),
            "height": height, "width": width, "tabOrder": len(self.visuals),
        }
        visual.pop("filterConfig", None)
        visual["visual"].pop("query", None)
        visual["visual"].pop("objects", None)
        self.visuals.append(visual)
        return visual

    def text(self, key: str, content: str, x: int, y: int, width: int, height: int,
             *, size: int = 18, color: str = "#354A5C", bold: bool = False) -> None:
        visual = self.add("textbox", key, x, y, width, height)
        style = {"fontFamily": "Segoe UI Semibold" if bold else "Segoe UI",
                 "fontSize": f"{size}px", "color": color}
        visual["visual"]["objects"] = {"general": [{"properties": {"paragraphs": [
            {"textRuns": [{"value": content, "textStyle": style}],
             "horizontalTextAlignment": "left"}
        ]}}]}

    def heading(self, subtitle: str) -> None:
        self.text("title", self.title, 48, 20, 1780, 65, size=32, color="#17324D", bold=True)
        self.text("subtitle", subtitle, 50, 88, 1770, 55, size=18, color="#53697B")

    def card(self, key: str, measure_name: str, x: int, y: int, width: int, height: int) -> None:
        visual = self.add("cardVisual", key, x, y, width, height)
        visual["visual"]["query"] = {"queryState": {"Data": {"projections": [
            projection("dim_month", measure_name, measure=True)
        ]}}}

    def line(self, key: str, axis_table: str, axis_name: str, measures: list[str],
             x: int, y: int, width: int, height: int,
             *, series: tuple[str, str] | None = None) -> None:
        visual = self.add("lineChart", key, x, y, width, height)
        query = {
            "Category": {"projections": [group_projection(axis_table, axis_name)]},
            "Y": {"projections": [projection("dim_month", name, measure=True) for name in measures]},
        }
        if series:
            query["Series"] = {"projections": [group_projection(*series)]}
        visual["visual"]["query"] = {
            "queryState": query,
            "sortDefinition": {"sort": [{"field": field(axis_table, axis_name), "direction": "Ascending"}],
                               "isDefaultSort": True},
        }

    def table(self, key: str, columns: list[tuple[str, str, bool, str | None]],
              x: int, y: int, width: int, height: int,
              *, sort: tuple[str, str] | None = None) -> dict:
        visual = self.add("tableEx", key, x, y, width, height)
        query = {"queryState": {"Values": {"projections": [
            projection(table, name, measure=is_measure, label=label)
            for table, name, is_measure, label in columns
        ]}}}
        if sort:
            query["sortDefinition"] = {"sort": [{"field": field(*sort), "direction": "Ascending"}],
                                       "isDefaultSort": True}
        visual["visual"]["query"] = query
        return visual

    def matrix(self, key: str, x: int, y: int, width: int, height: int) -> None:
        visual = self.add("pivotTable", key, x, y, width, height)
        visual["visual"]["query"] = {"queryState": {
            "Rows": {"projections": [group_projection("cohort_sizes", "cohort_month")]},
            "Columns": {"projections": [group_projection("cohort_retention", "month_index")]},
            "Values": {"projections": [projection("dim_month", "Cohort Retention", measure=True)]},
        }}
        # Keep incomplete cells uncolored; a two-stop blue scale represents observed retention magnitude.
        visual["visual"]["objects"] = {"values": [{
            "properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {
                "Input": {"SelectRef": {"ExpressionName": "dim_month.Cohort Retention"}},
                "FillRule": {"linearGradient2": {
                    "min": {"color": {"Literal": {"Value": "'#E8F2F7'"}}},
                    "max": {"color": {"Literal": {"Value": "'#2B7295'"}}},
                    "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'noColor'"}}},
                }},
            }}}}}},
            "selector": {
                "data": [{"dataViewWildcard": {"matchingOption": 1}}],
                "metadata": "dim_month.Cohort Retention",
            },
        }]}

    def slicer(self, key: str, table: str, column: str, caption: str,
               x: int, y: int, width: int, height: int,
               *, default: str | None = None, single_select: bool = True) -> None:
        visual = self.add("slicer", key, x, y, width, height)
        visual["visual"]["query"] = {"queryState": {"Values": {"projections": [
            group_projection(table, column)
        ]}}}
        literal = lambda value: {"expr": {"Literal": {"Value": value}}}
        objects = {
            "data": [{"properties": {"mode": literal("'Dropdown'")}}],
            "header": [{"properties": {"show": literal("true"), "text": literal("'" + caption + "'")}}],
        }
        if single_select:
            objects["selection"] = [{"properties": {"singleSelect": literal("true"),
                                                    "strictSingleSelect": literal("true")}}]
        if default is not None:
            objects["general"] = [{"properties": {"filter": {"filter": {
                "Version": 2,
                "From": [{"Name": "s", "Entity": table, "Type": 0}],
                "Where": [{"Condition": {"In": {
                    "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}},
                                                "Property": column}}],
                    "Values": [[{"Literal": {"Value": default}}]],
                }}}],
            }}}}]
        visual["visual"]["objects"] = objects

    def save(self) -> None:
        page_dir = PAGES / self.page_id
        visuals_dir = page_dir / "visuals"
        if visuals_dir.exists():
            for old_file in visuals_dir.glob("*/visual.json"):
                old_file.unlink()
                old_file.parent.rmdir()
        page_definition = {
            "$schema": PAGE_SCHEMA, "name": self.page_id, "displayName": self.title,
            "displayOption": "FitToPage", "height": 1080, "width": 1920,
        }
        if self.filters:
            page_definition["filterConfig"] = {"filters": self.filters}
        write_json(page_dir / "page.json", page_definition)
        for visual in self.visuals:
            write_json(visuals_dir / visual["name"] / "visual.json", visual)


def add_review_filter(visual: dict) -> None:
    measure = "Review List Flag"
    visual["filterConfig"] = {"filters": [{
        "name": stable_id("review-list-filter"),
        "field": field("dim_month", measure, measure=True),
        "type": "Advanced",
        "howCreated": "User",
        "filter": {
            "Version": 2,
            "From": [{"Name": "d", "Entity": "dim_month", "Type": 0}],
            "Where": [{"Condition": {"Comparison": {
                "ComparisonKind": 1,
                "Left": {"Measure": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": measure}},
                "Right": {"Literal": {"Value": "0D"}},
            }}}],
        },
    }]}


def build() -> None:
    if not (PAGES / FIRST_PAGE / "page.json").is_file():
        raise FileNotFoundError("Desktop-created PBIR page is missing")
    templates = load_templates()

    sales = Page(FIRST_PAGE, "Sales overview", templates)
    sales.page_filter("dim_month", "complete_month", "true")
    sales.heading("Complete posting months, December 2009 to November 2011. December 2010 is complete; December 2011 is partial and excluded.")
    for index, name in enumerate(("Gross Merchandise Sales", "Posted Credit Magnitude", "Net Merchandise Sales",
                                  "Purchase Invoice Count", "Average Purchase Invoice Value")):
        sales.card(f"kpi{index}", name, 50 + index * 370, 165, 345, 165)
    sales.text("trend_label", "Monthly sales and posted credits", 50, 346, 970, 42, size=22, bold=True)
    sales.line("sales_trend", "dim_month", "month_start",
               ["Gross Merchandise Sales", "Posted Credit Magnitude", "Net Merchandise Sales"],
               50, 390, 1120, 370)
    sales.text("coverage_label", "Identified and unidentified purchases", 1210, 346, 660, 42, size=22, bold=True)
    sales.line("coverage_trend", "dim_month", "month_start",
               ["Identified Gross Sales", "Unidentified Gross Sales"], 1210, 390, 660, 370)
    sales.text("concentration_label", "Monthly identified-customer concentration", 50, 780, 1120, 42, size=22, bold=True)
    sales.line("concentration", "dim_month", "month_start",
               ["Monthly Top 10 Share", "Monthly Top 1 Percent Share"], 50, 825, 1120, 200)
    sales.card("coverage_share", "Identified Sales Coverage", 1210, 800, 350, 140)
    sales.text("sales_note", "Credits are shown as a positive posted magnitude; net equals gross less credits. Monthly top customers can change. Invoice-line amounts are not cash collected, profit, or customer lifetime value.",
               1210, 945, 660, 105, size=18)

    retention = Page(stable_id("customer_retention_page"), "Customer retention", templates)
    retention.heading("First-observed-purchase cohorts. Monthly cells are blank when the activity month is future or partially observed.")
    for index, name in enumerate(("Original Cohort Size", "Complete Follow-up Customers",
                                  "First-Purchase Repeat Customers", "First-Purchase 60-Day Repeat Share")):
        retention.card(f"ret_kpi{index}", name, 50 + index * 450, 165, 425, 150)
    retention.text("heatmap_label", "Monthly retention by first observed cohort", 50, 340, 1250, 43, size=22, bold=True)
    retention.matrix("cohort_matrix", 50, 390, 1250, 595)
    retention.slicer("cohort_slicer", "cohort_sizes", "cohort_month", "Cohort month", 1330, 350, 520, 85)
    retention.line("cohort_activity", "cohort_retention", "month_index", ["Cohort Retention"],
                   1330, 465, 520, 315)
    retention.text("retention_note", "Original cohort size is the denominator in each elapsed-month cell. A complete month with no observed purchase is zero; future and partial cells stay blank. First observed purchase does not prove customer acquisition, and customers can skip a month then return. The 60-day summary includes only customers with complete individual follow-up.",
                   1330, 805, 520, 215, size=18)

    review = Page(stable_id("historical_review_page"), "Historical account review", templates)
    review.heading("August–October 2011 snapshots. Scores are estimates available at the historical scoring cutoff, before the next 60 days.")
    review.slicer("review_month", "review_accounts", "scoring_month", "Scoring month", 50, 160, 370, 85,
                  default="datetime'2011-08-01T00:00:00.0000000'")
    review.slicer("review_capacity", "review_capacity", "capacity_label", "Review capacity", 445, 160, 350, 85,
                  default="'10%'")
    review.card("eligible", "Eligible Review Accounts", 850, 155, 305, 155)
    review.card("slots", "Review Slots", 1190, 155, 290, 155)
    review.card("refresh", "Refresh Timestamp UTC", 1510, 155, 360, 155)
    review.text("list_label", "Ranked accounts within selected review capacity", 50, 330, 1300, 45, size=22, bold=True)
    account_columns = [
        ("review_accounts", "review_rank", False, "Rank"),
        ("review_accounts", "customer_id", False, "Customer ID"),
        ("review_accounts", "inactivity_probability", False, "Estimated 60-day inactivity probability"),
        ("review_accounts", "days_since_last_purchase", False, "Days since last purchase"),
        ("review_accounts", "purchase_invoices_30d", False, "Purchase invoices, prior 30 days"),
        ("review_accounts", "purchase_invoices_90d", False, "Purchase invoices, prior 90 days"),
        ("review_accounts", "gross_purchase_sales_90d", False, "Prior 90-day gross purchases"),
        ("review_accounts", "posted_merchandise_credits_90d", False, "Prior 90-day posted credits"),
    ]
    account_table = review.table("accounts", account_columns, 50, 385, 1820, 555,
                                 sort=("review_accounts", "review_rank"))
    add_review_filter(account_table)
    review.text("review_note", "10% and 20% are evaluated monthly slot options, not staffing commitments. Ranking uses descending estimated inactivity probability, then customer ID ascending. All displayed attributes end before scoring. No future purchase outcome appears on this page; a high score does not show that outreach will help.",
                50, 955, 1820, 95, size=18)

    evaluation = Page(stable_id("historical_evaluation_page"), "Historical model evaluation", templates)
    evaluation.page_filter("evaluation_review", "capacity_label", "'10%'")
    evaluation.heading("Frozen August–October 2011 test. Review precision is at 10% monthly capacity; equal-month and pooled summaries use different weighting.")
    evaluation.slicer("eval_month", "evaluation_review", "scoring_month", "Evaluation month", 50, 154, 300, 85,
                      single_select=False)
    top_cards = ["Selected Equal-Month Precision", "Recency Equal-Month Precision", "Equal-Month Difference pp",
                 "Interval Lower pp", "Interval Upper pp"]
    for index, name in enumerate(top_cards):
        evaluation.card(f"eval_top{index}", name, 365 + index * 300, 155, 275, 150)
    lower_cards = ["Selected Pooled Precision", "Recency Pooled Precision", "Background Inactivity Prevalence",
                   "Selected Brier Score", "Selected Log Loss", "Selected Mean Predicted Repeat",
                   "Observed Test Repeat"]
    for index, name in enumerate(lower_cards):
        evaluation.card(f"eval_lower{index}", name, 50 + index * 260, 325, 245, 145)
    evaluation.text("monthly_label", "Monthly precision: selected model and recency rule", 50, 490, 900, 43, size=21, bold=True)
    evaluation.line("monthly_precision", "evaluation_review", "scoring_month", ["Monthly Review Precision"],
                    50, 535, 890, 325, series=("evaluation_review", "method"))
    evaluation.text("cases_label", "Review slots and inactivity cases captured", 990, 490, 850, 43, size=21, bold=True)
    evaluation.table("monthly_cases", [
        ("evaluation_review", "scoring_month", False, "Scoring month"),
        ("evaluation_review", "method", False, "Method"),
        ("dim_month", "Monthly Review Slots", True, "Review slots"),
        ("dim_month", "Monthly Inactive Captured", True, "Inactive captured"),
        ("dim_month", "Monthly Review Precision", True, "Precision"),
        ("dim_month", "Monthly Background Prevalence", True, "Background inactivity"),
    ], 990, 535, 850, 325, sort=("evaluation_review", "scoring_month"))
    evaluation.text("eval_note", "Full three-month 10% view: selected 76.87%, recency 57.58%, difference +19.28 percentage points; exploratory interval +14.13 to +24.23 points. Interval and probability-quality cards blank for month subsets. The interval is conditional on fitted models and only three observed months. Repeated snapshots, missing IDs, duplicate source rows, and variable wholesale cadence limit generalization. Prediction does not show an outreach effect.",
                    50, 885, 1820, 165, size=18)

    pages = [sales, retention, review, evaluation]
    for page in pages:
        page.save()
    write_json(PAGES / "pages.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
        "pageOrder": [page.page_id for page in pages], "activePageName": sales.page_id,
    })
    print("Wrote four PBIR pages and", sum(len(page.visuals) for page in pages), "visuals")


if __name__ == "__main__":
    build()
