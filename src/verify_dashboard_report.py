"""Check the saved PBIR bindings and dashboard data without claiming a UI render.

This is a source-level gate. The separate Power BI Desktop visual inspection is
required before Phase F can be called fully verified.
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "dashboard" / "Retail Revenue & Retention Intelligence.Report" / "definition"
MODEL = ROOT / "dashboard" / "Retail Revenue & Retention Intelligence.SemanticModel" / "definition"
EXPORT = ROOT / "data" / "processed" / "dashboard"
OUTPUT = ROOT / "reports" / "phase_f_report_validation.json"


def rows(name: str) -> list[dict[str, str]]:
    with (EXPORT / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def run() -> dict:
    checks = []

    def check(name: str, passed: bool, detail: str = "") -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    pages_root = REPORT / "pages"
    page_meta = json.loads((pages_root / "pages.json").read_text(encoding="utf-8-sig"))
    page_names = []
    visuals_by_page = {}
    for page_id in page_meta["pageOrder"]:
        page_dir = pages_root / page_id
        page = json.loads((page_dir / "page.json").read_text(encoding="utf-8-sig"))
        page_names.append(page["displayName"])
        visuals_by_page[page["displayName"]] = [
            json.loads(path.read_text(encoding="utf-8-sig"))
            for path in (page_dir / "visuals").glob("*/visual.json")
        ]
        check(f"page bounds {page['displayName']}", all(
            0 <= v["position"]["x"] and 0 <= v["position"]["y"]
            and v["position"]["x"] + v["position"]["width"] <= page["width"]
            and v["position"]["y"] + v["position"]["height"] <= page["height"]
            for v in visuals_by_page[page["displayName"]]
        ))

    expected_pages = ["Sales overview", "Customer retention", "Historical account review",
                      "Historical model evaluation"]
    check("four required pages", page_names == expected_pages, ", ".join(page_names))
    check("visual definitions", sum(map(len, visuals_by_page.values())) == 56,
          str({name: len(values) for name, values in visuals_by_page.items()}))

    model_fields = {}
    for path in (MODEL / "tables").glob("*.tmdl"):
        content = path.read_text(encoding="utf-8-sig")
        model_fields[path.stem] = {
            "columns": set(re.findall(r"(?m)^\tcolumn ([^\n]+)$", content)),
            "measures": set(re.findall(r"(?m)^\tmeasure '([^']+)' =", content)),
        }
    invalid_fields = []
    for page_name, visuals in visuals_by_page.items():
        for visual in visuals:
            state = visual["visual"].get("query", {}).get("queryState", {})
            for role, bucket in state.items():
                for item in bucket.get("projections", []):
                    for kind in ("Column", "Measure"):
                        if kind in item["field"]:
                            ref = item["field"][kind]
                            table = ref["Expression"]["SourceRef"]["Entity"]
                            name = ref["Property"]
                            if name not in model_fields.get(table, {}).get(kind.lower() + "s", set()):
                                invalid_fields.append(f"{page_name}/{role}: {table}.{name}")
    check("visual fields exist in model", not invalid_fields, "; ".join(invalid_fields))

    relationships = (MODEL / "relationships.tmdl").read_text(encoding="utf-8-sig")
    governed_relationships = re.findall(r"(?m)^relationship ([a-z][a-z0-9_]+)$", relationships)
    check("five governed relationships", set(governed_relationships) == {
        "dim_month_monthly_sales", "dim_month_sales_coverage",
        "dim_month_customer_concentration", "cohort_sizes_cohort_retention",
        "cohort_sizes_cohort_repeat_60d",
    })
    check("transaction and snapshots disconnected", not re.search(
        r"(?m)^\s+(?:fromColumn|toColumn): (?:review_accounts|evaluation_review)\.[^\n]+\n"
        r"\s+(?:toColumn|fromColumn): (?!LocalDateTable_)", relationships
    ))

    sales_page = json.loads((pages_root / page_meta["pageOrder"][0] / "page.json").read_text(encoding="utf-8-sig"))
    evaluation_page = json.loads((pages_root / page_meta["pageOrder"][3] / "page.json").read_text(encoding="utf-8-sig"))
    check("sales full-month page filter", "complete_month" in json.dumps(sales_page.get("filterConfig", {}))
          and '"Value": "true"' in json.dumps(sales_page.get("filterConfig", {})))
    check("evaluation 10% page filter", "capacity_label" in json.dumps(evaluation_page.get("filterConfig", {}))
          and "'10%'" in json.dumps(evaluation_page.get("filterConfig", {})))

    matrix = next((v for v in visuals_by_page["Customer retention"]
                   if v["visual"]["visualType"] == "pivotTable"), None)
    matrix_state = matrix["visual"]["query"]["queryState"] if matrix else {}
    check("cohort matrix roles and active grouping", all(
        matrix_state.get(role, {}).get("projections", [{}])[0].get("active") is True
        for role in ("Rows", "Columns")
    ) and "Values" in matrix_state)
    matrix_format = matrix["visual"].get("objects", {}).get("values", []) if matrix else []
    check("cohort heatmap leaves missing cells uncolored", any(
        item.get("selector", {}).get("metadata") == "dim_month.Cohort Retention"
        and item["properties"]["backColor"]["solid"]["color"]["expr"]["FillRule"]
        ["FillRule"]["linearGradient2"]["nullColoringStrategy"]["strategy"]
        ["Literal"]["Value"] == "'noColor'"
        for item in matrix_format
    ))

    review_visuals = visuals_by_page["Historical account review"]
    account_table = next((v for v in review_visuals if v["visual"]["visualType"] == "tableEx"), None)
    account_json = json.dumps(account_table) if account_table else ""
    forbidden = ("repeat_purchase_60d", "inactive_60d", "outcome", "label", "future")
    check("account list excludes future outcomes", account_table is not None
          and not any(term in account_json.lower() for term in forbidden))
    check("capacity-aware list filter", "Review List Flag" in account_json
          and "ComparisonKind" in account_json)
    check("review page has two selectors", sum(v["visual"]["visualType"] == "slicer"
                                               for v in review_visuals) == 2)

    sales = rows("monthly_sales")
    complete = [row for row in sales if row["complete_month"].lower() == "true"]
    total = lambda group, field: sum(Decimal(row[field]) for row in group)
    check("complete month policy", len(complete) == 24
          and next(row for row in sales if row["month_start"] == "2010-12-01")["complete_month"] == "true"
          and next(row for row in sales if row["month_start"] == "2011-12-01")["complete_month"] == "false")
    check("complete-month sales and credit signs", total(complete, "gross_sales") == Decimal("19085461.187")
          and total(complete, "credit_magnitude") == Decimal("545566.18")
          and total(complete, "net_sales") == Decimal("18539895.007")
          and total(complete, "gross_sales") - total(complete, "credit_magnitude") == total(complete, "net_sales"))
    coverage = rows("sales_coverage")
    identified = total((r for r in coverage if r["id_status"] == "Identified" and r["month_start"] != "2011-12-01"), "gross_sales")
    unidentified = total((r for r in coverage if r["id_status"] == "Unidentified" and r["month_start"] != "2011-12-01"), "gross_sales")
    check("complete-month ID coverage", identified == Decimal("16611710.567")
          and unidentified == Decimal("2473750.620")
          and identified + unidentified == total(complete, "gross_sales"))

    repeat = rows("cohort_repeat_60d")
    eligible = sum(int(r["eligible_complete_follow_up"]) for r in repeat)
    repeated = sum(int(r["repeat_customers"]) for r in repeat)
    check("complete-follow-up 60-day repeat", (eligible, repeated) == (5492, 2064))
    retention = rows("cohort_retention")
    check("future and partial retention blank", all(
        row["retention_rate"] == "" and row["active_customers"] == ""
        for row in retention if row["observation_status"] != "complete"
    ))

    reviews = rows("review_accounts")
    grouped = defaultdict(list)
    for row in reviews:
        grouped[row["scoring_month"]].append(row)
    expected_slots = {"2011-08-01": (201, 403), "2011-09-01": (191, 383),
                      "2011-10-01": (214, 429)}
    check("frozen review capacities", all(
        (sum(r["in_top_10pct"].lower() == "true" for r in group),
         sum(r["in_top_20pct"].lower() == "true" for r in group)) == expected_slots[month]
        for month, group in grouped.items()
    ))
    check("frozen review rank and tie rule", all(
        sorted(group, key=lambda r: int(r["review_rank"]))
        == sorted(group, key=lambda r: (-Decimal(r["inactivity_probability"]), r["customer_id"]))
        for group in grouped.values()
    ))

    evaluation = [r for r in rows("evaluation_review") if r["capacity_label"] == "10%"]
    precision = lambda method: sum(Decimal(r["precision"]) for r in evaluation if r["method"] == method) / 3
    selected = precision("full_logistic_c0.1")
    recency = precision("recency_rule")
    interval = rows("evaluation_interval")[0]
    check("frozen equal-month precision", f"{selected:.4%}" == "76.8666%"
          and f"{recency:.4%}" == "57.5828%"
          and f"{(selected-recency)*100:.2f}" == "19.28")
    check("frozen full-test interval", f"{Decimal(interval['bootstrap_lower'])*100:.2f}" == "14.13"
          and f"{Decimal(interval['bootstrap_upper'])*100:.2f}" == "24.23")

    result = {
        "scope": "PBIR source bindings and dashboard CSVs; Desktop rendering and slicer interactions are separate checks",
        "passed": sum(c["passed"] for c in checks),
        "failed": sum(not c["passed"] for c in checks),
        "checks": checks,
        "values": {
            "complete_month_gross_sales": str(total(complete, "gross_sales")),
            "complete_month_credit_magnitude": str(total(complete, "credit_magnitude")),
            "complete_month_net_sales": str(total(complete, "net_sales")),
            "complete_month_purchase_invoices": str(total(complete, "purchase_invoices")),
            "eligible_60d_follow_up": eligible,
            "repeat_60d_customers": repeated,
            "selected_equal_month_precision": str(selected),
            "recency_equal_month_precision": str(recency),
            "difference_percentage_points": str((selected - recency) * 100),
        },
    }
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"PBIR/source checks: {result['passed']} passed, {result['failed']} failed")
    for failed in (c for c in checks if not c["passed"]):
        print("FAIL", failed["name"], failed["detail"])
    return result


if __name__ == "__main__":
    raise SystemExit(0 if run()["failed"] == 0 else 1)
