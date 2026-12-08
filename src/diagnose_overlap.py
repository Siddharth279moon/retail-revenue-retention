"""Compare December 2010 source rows across the two workbook sheets as multisets."""

import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

from audit_workbook import identifier
from load_raw import fingerprint, source_contract

REPORT = Path("reports/december_2010_overlap.md")
DETAIL = Path("reports/december_2010_overlap.json")


def analyze():
    workbook, source_sha, _ = source_contract()
    book = load_workbook(workbook, read_only=True, data_only=True)
    names = ("Year 2009-2010", "Year 2010-2011")
    counts = {}
    dates = {}
    apparent = {}
    examples = {}
    try:
        for name in names:
            sheet = book[name]
            rows = sheet.iter_rows(values_only=True)
            next(rows)
            count = Counter()
            by_key = defaultdict(Counter)
            sample = {}
            minimum = maximum = None
            for row in rows:
                when = row[4]
                if not isinstance(when, datetime) or when.year != 2010 or when.month != 12:
                    continue
                minimum = min(minimum, when) if minimum else when
                maximum = max(maximum, when) if maximum else when
                full = fingerprint(row)
                count[full] += 1
                key = (identifier(row[0]), identifier(row[1]), when.isoformat(), identifier(row[6]))
                by_key[key][full] += 1
                if len(sample) < 100:
                    sample.setdefault(full, {"invoice": key[0], "stock_code": key[1], "timestamp": key[2],
                                             "customer_id": key[3], "quantity": str(row[3]), "price": str(row[5]),
                                             "description": row[2], "country": row[7]})
            counts[name], apparent[name], examples[name] = count, by_key, sample
            dates[name] = {"minimum": minimum.isoformat(sep=" "), "maximum": maximum.isoformat(sep=" ")}
    finally:
        book.close()
    left, right = (counts[name] for name in names)
    shared = left.keys() & right.keys()
    matched = sum(min(left[key], right[key]) for key in shared)
    differing = []
    for key in apparent[names[0]].keys() & apparent[names[1]].keys():
        if apparent[names[0]][key] != apparent[names[1]][key]:
            differing.append({"invoice": key[0], "stock_code": key[1], "timestamp": key[2], "customer_id": key[3],
                              "first_rows": sum(apparent[names[0]][key].values()),
                              "second_rows": sum(apparent[names[1]][key].values()),
                              "first_full_values": len(apparent[names[0]][key]),
                              "second_full_values": len(apparent[names[1]][key])})
    result = {"source_sha256": source_sha, "month": "2010-12", "coverage": dates,
              "rows": {name: sum(counts[name].values()) for name in names},
              "distinct_row_values": {name: len(counts[name]) for name in names},
              "multiplicity_distribution": {name: dict(sorted(Counter(counts[name].values()).items())) for name in names},
              "shared_row_values": len(shared), "matched_occurrences": matched,
              "first_excess_occurrences": sum(left.values()) - matched,
              "second_excess_occurrences": sum(right.values()) - matched,
              "first_unique_row_values": len(left.keys() - right.keys()),
              "second_unique_row_values": len(right.keys() - left.keys()),
              "first_fully_contained_as_multiset": all(left[key] <= right[key] for key in left),
              "apparent_transaction_keys_with_different_full_multisets": len(differing),
              "differing_key_examples": differing[:10]}
    DETAIL.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    lines = ["# December 2010 source overlap", "", "This comparison uses the unchanged UCI workbook. It treats identical full source rows as a multiset: a row appearing three times in one sheet and twice in the other contributes two matched occurrences and one excess occurrence in the first sheet.", ""]
    for name in names:
        lines += [f"- {name}: {result['rows'][name]:,} rows, {result['distinct_row_values'][name]:,} distinct full row values, {dates[name]['minimum']} through {dates[name]['maximum']}."]
    lines += [f"- Shared full row values: {len(shared):,}; matched occurrences: {matched:,}.",
              f"- Unmatched occurrences: {result['first_excess_occurrences']:,} in the first sheet; {result['second_excess_occurrences']:,} in the second.",
              f"- Row values found only in one sheet: {result['first_unique_row_values']:,} first; {result['second_unique_row_values']:,} second.",
              f"- First sheet fully contained in the second as a multiset: {result['first_fully_contained_as_multiset']}.",
              f"- Apparent transaction keys with differing full row multisets: {len(differing):,}. The key is invoice, stock code, timestamp, and customer ID; differences can reflect extra occurrences or changes in other fields.", "", "## Multiplicity by sheet", "", "| Sheet | Copies of a full row | Distinct row values |", "|---|---:|---:|"]
    for name in names:
        for copies, number in result["multiplicity_distribution"][name].items():
            lines.append(f"| {name} | {copies} | {number:,} |")
    lines += ["", "## Decision for the next phase", "", "Keep both raw sheets intact. For a later canonical transaction view, prefer the second sheet for its complete December 2010 segment and exclude the first sheet's December 2010 occurrences from that view only after reconciling the full multiset. This is a proposed source-precedence rule, not a raw-data change.", ""]
    if differing:
        lines += ["Sample apparent transaction keys with differing full row multisets:", "", "```json", json.dumps(differing[:5], indent=2), "```", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"December overlap: {matched:,} matched occurrences; first contained: {result['first_fully_contained_as_multiset']}")
    return result


if __name__ == "__main__":
    analyze()
