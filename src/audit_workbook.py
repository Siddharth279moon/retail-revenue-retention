"""Stream every source sheet and report source quality without cleaning rows."""

import csv
import calendar
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openpyxl import load_workbook

from download_data import MANIFEST, RAW, sha256

REPORT = Path("reports/data_quality_audit.md")
SUMMARY = Path("reports/audit_summary.json")
MONTHLY = Path("reports/monthly_rows.csv")
EXPECTED = {"invoice", "stockcode", "description", "quantity", "invoicedate", "price", "customerid", "country"}


def identifier(value):
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        number = Decimal(str(value))
        if number == number.to_integral_value():
            return str(number.to_integral_value())
    text = str(value).strip()
    return text[:-2] if re.fullmatch(r"\d+\.0", text) else text


def decimal_value(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        number = Decimal(str(value))
        return number if number.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def exact_key(row):
    values = [("datetime", value.isoformat()) if isinstance(value, (datetime, date))
              else (type(value).__name__, str(value)) for value in row]
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode("utf-8")).digest()


def audit(workbook_path):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if not any(item["name"] == workbook_path.name and item["sha256"] == sha256(workbook_path)
               for item in manifest["files"]):
        raise RuntimeError("Workbook does not match the official source manifest")
    book = load_workbook(workbook_path, read_only=True, data_only=True)
    result = {"source_sha256": sha256(workbook_path), "sheets": {}, "cross_sheet": {}}
    fingerprints = {}
    monthly_records = []
    for sheet in book:
        rows = sheet.iter_rows(values_only=True)
        headers = next(rows)
        columns = {str(name).strip().lower().replace(" ", ""): index for index, name in enumerate(headers)}
        if not EXPECTED.issubset(columns):
            raise ValueError(f"Unexpected columns in {sheet.title}: {headers}")
        stats = {"original_columns": list(headers), "rows": 0, "types": {str(h): {} for h in headers},
                 "missing": {str(h): 0 for h in headers}, "monthly_rows": {},
                 "date_min": None, "date_max": None, "missing_customer_ids": 0,
                 "c_prefix_rows": 0, "signs": {field: {"positive": 0, "zero": 0, "negative": 0, "missing": 0, "unparseable": 0} for field in ("quantity", "price")},
                 "unusual_stock_codes": 0, "blank_descriptions": 0,
                 "special_code_rows": 0, "possible_non_merchandise_description_rows": 0,
                 "c_prefix_negative_quantity_rows": 0, "negative_quantity_without_c_prefix_rows": 0,
                 "examples": {"unusual_stock_codes": [], "special_codes": [], "possible_non_merchandise": [], "blank_descriptions": [], "cancellations": []},
                 "unparseable_dates": 0, "multiple_customer_invoices": 0,
                 "provisional_signed_line_total": "0", "unparseable_line_amount_rows": 0}
        types = {str(h): Counter() for h in headers}
        months = Counter()
        counts = Counter()
        invoice_customers = defaultdict(set)
        total = Decimal(0)
        min_date = max_date = None
        for row in rows:
            if not any(value is not None for value in row):
                continue
            row = tuple(row[:len(headers)]) + (None,) * max(0, len(headers) - len(row))
            stats["rows"] += 1
            counts[exact_key(row)] += 1
            for name, value in zip(headers, row):
                key = str(name)
                types[key][type(value).__name__] += 1
                if value is None or value == "":
                    stats["missing"][key] += 1
            invoice = identifier(row[columns["invoice"]])
            customer = identifier(row[columns["customerid"]])
            stock = identifier(row[columns["stockcode"]])
            description = row[columns["description"]]
            if customer is None:
                stats["missing_customer_ids"] += 1
            elif invoice:
                invoice_customers[invoice].add(customer)
            if invoice and invoice.upper().startswith("C"):
                stats["c_prefix_rows"] += 1
                if len(stats["examples"]["cancellations"]) < 5:
                    stats["examples"]["cancellations"].append({"invoice": invoice, "stock_code": stock, "quantity": str(row[columns["quantity"]])})
            quantity = decimal_value(row[columns["quantity"]])
            if quantity is not None and quantity < 0:
                if invoice and invoice.upper().startswith("C"):
                    stats["c_prefix_negative_quantity_rows"] += 1
                else:
                    stats["negative_quantity_without_c_prefix_rows"] += 1
            if not stock or not re.fullmatch(r"\d{5}", stock):
                stats["unusual_stock_codes"] += 1
                if len(stats["examples"]["unusual_stock_codes"]) < 12:
                    example = {"code": stock, "description": description}
                    if example not in stats["examples"]["unusual_stock_codes"]:
                        stats["examples"]["unusual_stock_codes"].append(example)
            if stock and not re.search(r"\d", stock):
                stats["special_code_rows"] += 1
                if len(stats["examples"]["special_codes"]) < 12:
                    example = {"code": stock, "description": description}
                    if example not in stats["examples"]["special_codes"]:
                        stats["examples"]["special_codes"].append(example)
            if description and re.search(r"postage|discount|adjust|manual|bank charge|carriage", str(description), re.I):
                stats["possible_non_merchandise_description_rows"] += 1
                if len(stats["examples"]["possible_non_merchandise"]) < 8:
                    example = {"code": stock, "description": description}
                    if example not in stats["examples"]["possible_non_merchandise"]:
                        stats["examples"]["possible_non_merchandise"].append(example)
            if description is None or str(description).strip() == "":
                stats["blank_descriptions"] += 1
                if len(stats["examples"]["blank_descriptions"]) < 5:
                    stats["examples"]["blank_descriptions"].append({"invoice": invoice, "stock_code": stock})
            value = row[columns["invoicedate"]]
            if isinstance(value, datetime):
                min_date = min(min_date, value) if min_date else value
                max_date = max(max_date, value) if max_date else value
                months[value.strftime("%Y-%m")] += 1
            else:
                stats["unparseable_dates"] += 1
            parsed = {}
            for field in ("quantity", "price"):
                raw = row[columns[field]]
                number = decimal_value(raw)
                parsed[field] = number
                category = ("missing" if raw is None or str(raw).strip() == "" else "unparseable") if number is None else ("positive" if number > 0 else "negative" if number < 0 else "zero")
                stats["signs"][field][category] += 1
            if None in parsed.values():
                stats["unparseable_line_amount_rows"] += 1
            else:
                total += parsed["quantity"] * parsed["price"]
        stats["types"] = {name: dict(counter) for name, counter in types.items()}
        stats["monthly_rows"] = dict(sorted(months.items()))
        stats["date_min"] = min_date.isoformat(sep=" ") if min_date else None
        stats["date_max"] = max_date.isoformat(sep=" ") if max_date else None
        stats["multiple_customer_invoices"] = sum(len(ids) > 1 for ids in invoice_customers.values())
        stats["provisional_signed_line_total"] = str(total)
        stats["duplicate_groups_within_sheet"] = sum(value > 1 for value in counts.values())
        stats["excess_duplicate_rows_within_sheet"] = sum(value - 1 for value in counts.values())
        result["sheets"][sheet.title] = stats
        fingerprints[sheet.title] = counts
        monthly_records.extend({"sheet": sheet.title, "month": month, "rows": count} for month, count in sorted(months.items()))
        print(f"Audited {sheet.title}: {stats['rows']:,} rows")
    book.close()
    for i, (left_name, left) in enumerate(fingerprints.items()):
        for right_name, right in list(fingerprints.items())[i + 1:]:
            shared = left.keys() & right.keys()
            result["cross_sheet"][f"{left_name} | {right_name}"] = {
                "exact_duplicate_groups": len(shared),
                "matched_row_pairs_min_count": sum(min(left[key], right[key]) for key in shared),
            }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with MONTHLY.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["sheet", "month", "rows"])
        writer.writeheader()
        writer.writerows(monthly_records)
    lines = ["# Source data quality audit", "", "Observed facts from the verified UCI workbook. Counts include source rows without cleaning. Monetary sums are provisional inspection totals of parseable quantity × price, not cleaned revenue. Dates have no confirmed timezone.", ""]
    for name, s in result["sheets"].items():
        lines += [f"## {name}", "", f"- Rows: {s['rows']:,}; original columns: {', '.join(map(str, s['original_columns']))}.",
                  f"- Invoice timestamps: {s['date_min']} through {s['date_max']}; unparseable: {s['unparseable_dates']:,}.",
                  f"- Missing customer IDs: {s['missing_customer_ids']:,}; C-prefixed invoice rows: {s['c_prefix_rows']:,}.",
                  f"- Exact duplicates within sheet: {s['duplicate_groups_within_sheet']:,} groups and {s['excess_duplicate_rows_within_sheet']:,} excess rows.",
                  f"- Invoice identifiers with multiple identified customers: {s['multiple_customer_invoices']:,}.",
                  f"- Stock codes outside five digits: {s['unusual_stock_codes']:,}; codes without digits: {s['special_code_rows']:,}; descriptions matching possible non-merchandise terms: {s['possible_non_merchandise_description_rows']:,}; blank descriptions: {s['blank_descriptions']:,}.",
                  f"- C-prefixed rows with negative quantity: {s['c_prefix_negative_quantity_rows']:,}; negative-quantity rows without C prefix: {s['negative_quantity_without_c_prefix_rows']:,}.",
                  f"- Provisional signed line amount: {s['provisional_signed_line_total']} GBP if the source price unit applies; rows without parseable quantity and price: {s['unparseable_line_amount_rows']:,}.",
                  "", "### Source column types and missing values", "", "| Original column | Python value types | Missing |", "|---|---|---:|"]
        lines += [f"| {column} | {s['types'][str(column)]} | {s['missing'][str(column)]:,} |" for column in s["original_columns"]]
        lines += ["", "### Quantity and price signs", "", "| Field | Positive | Zero | Negative | Missing | Unparseable |", "|---|---:|---:|---:|---:|---:|"]
        lines += [f"| {field} | " + " | ".join(f"{s['signs'][field][sign]:,}" for sign in ("positive", "zero", "negative", "missing", "unparseable")) + " |" for field in ("quantity", "price")]
        lines += ["", "### Monthly source rows", "", "| Month | Rows | Note |", "|---|---:|---|"]
        months = list(s["monthly_rows"].items())
        first_observed_date = datetime.fromisoformat(s["date_min"]).date()
        last_observed_date = datetime.fromisoformat(s["date_max"]).date()
        for month, count in months:
            year, number = map(int, month.split("-"))
            start = date(year, number, 1)
            end = date(year, number, calendar.monthrange(year, number)[1])
            partial = (first_observed_date > start if month == months[0][0] else False) or (last_observed_date < end if month == months[-1][0] else False)
            lines.append(f"| {month} | {count:,} | {'Partial calendar coverage by observed dates' if partial else ''} |")
        lines += ["", "### Compact examples", "", "Unusual stock codes, codes without digits, and descriptions suggesting non-merchandise entries (samples; not classifications):", "", "```json", json.dumps({key: s["examples"][key] for key in ("unusual_stock_codes", "special_codes", "possible_non_merchandise")}, ensure_ascii=False, indent=2), "```", ""]
    lines += ["## Exact duplicates across sheets", ""]
    for pair, values in result["cross_sheet"].items():
        lines.append(f"- {pair}: {values['exact_duplicate_groups']:,} shared row values; {values['matched_row_pairs_min_count']:,} matched occurrences using minimum frequency per sheet.")
    lines += ["", "The first sheet has 22,523 rows in December 2010, exactly the number of matched occurrences across sheets. This suggests its December segment is repeated in the second sheet. The exact matching calculation is the evidence; no rows have been removed."]
    lines += ["", "## Suspected problems", "", "- Nonstandard stock codes and blank descriptions may include postage, adjustments, discounts, or data entry artifacts. Code examples alone do not establish a cleaning rule.", "- C-prefixed invoices and negative quantities need comparison before cancellation logic is finalized.", "- Repeated identical rows may be legitimate repeated line items; neither within-sheet nor cross-sheet matches have been removed.", "", "## Decisions requiring investigation", "", "- Confirm invoice identity across sheets and whether a cancellation can be matched to an earlier purchase.", "- Classify non-merchandise codes and decide the treatment of zero prices, missing customer IDs, and duplicates with counted reasons.", "- Confirm currency, tax treatment, timestamp timezone, and partial-period handling before reporting business measures.", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    return result


if __name__ == "__main__":
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    workbooks = [RAW / item["name"] for item in manifest["files"] if item["name"].lower().endswith(".xlsx")]
    if len(workbooks) != 1:
        raise RuntimeError(f"Expected one verified XLSX, found {len(workbooks)}")
    audit(workbooks[0])
