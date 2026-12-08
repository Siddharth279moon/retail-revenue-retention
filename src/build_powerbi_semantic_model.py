"""Populate the Desktop-created PBIP semantic model from checked-in M and DAX.

Run only while Power BI Desktop has closed this project. The generated TMDL is
loaded and checked by Desktop when the PBIP is reopened. No source data or
preserved model evaluation artifacts are changed.
"""

from __future__ import annotations

import re
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "dashboard" / "Retail Revenue & Retention Intelligence.SemanticModel" / "definition"
QUERY_DIR = ROOT / "dashboard" / "power_query"
EXPORT_DIR = ROOT / "data" / "processed" / "dashboard"

TYPE_MAP = {
    "type date": "dateTime",
    "type logical": "boolean",
    "type text": "string",
    "type number": "double",
    "Int64.Type": "int64",
    "Currency.Type": "decimal",
}

RELATIONSHIPS = [
    ("dim_month", "month_start", "monthly_sales", "month_start"),
    ("dim_month", "month_start", "sales_coverage", "month_start"),
    ("dim_month", "month_start", "customer_concentration", "month_start"),
    ("cohort_sizes", "cohort_month", "cohort_retention", "cohort_month"),
    ("cohort_sizes", "cohort_month", "cohort_repeat_60d", "cohort_month"),
]


def indent_expression(expression: str, levels: int) -> str:
    prefix = "\t" * levels
    return "\n".join(prefix + line if line else "" for line in expression.splitlines())


def replace_text(path: Path, content: str) -> None:
    """Replace Desktop-owned files through the writable project directory."""
    temporary = path.with_name(path.name + ".new")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)


def render_measures() -> str:
    source = (ROOT / "dashboard" / "measures.dax").read_text(encoding="utf-8")
    matches = list(re.finditer(r"(?m)^([^/\n][^=\n]+?) =\s*\n", source))
    if len(matches) != 40:
        raise ValueError(f"Expected 40 governed DAX measures, found {len(matches)}")
    rendered = []
    for index, match in enumerate(matches):
        name = match.group(1).strip()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(source)
        expression_lines = [
            line for line in source[match.end():end].splitlines()
            if line.strip() and not line.lstrip().startswith("//")
        ]
        if not expression_lines:
            raise ValueError(f"Missing DAX expression: {name}")
        rendered.append(f"\tmeasure '{name}' =")
        rendered.extend("\t\t\t" + line for line in expression_lines)
        if name in {
            "Gross Merchandise Sales", "Posted Credit Magnitude", "Net Merchandise Sales",
            "Average Purchase Invoice Value", "Identified Gross Sales", "Unidentified Gross Sales",
        }:
            format_string = "£#,0.00"
        elif name in {
            "Identified Sales Coverage", "Monthly Top 10 Share", "Monthly Top 1 Percent Share",
            "Cohort Retention", "First-Purchase 60-Day Repeat Share",
            "Monthly Review Precision", "Monthly Background Prevalence",
            "Selected Equal-Month Precision", "Recency Equal-Month Precision",
            "Selected Pooled Precision", "Recency Pooled Precision",
            "Background Inactivity Prevalence", "Selected Mean Predicted Repeat", "Observed Test Repeat",
        }:
            format_string = "0.00%"
        elif name in {"Equal-Month Difference pp", "Interval Lower pp", "Interval Upper pp"}:
            format_string = "+0.00;-0.00;0.00"
        elif name in {"Selected Brier Score", "Selected Log Loss"}:
            format_string = "0.0000"
        elif name != "Refresh Timestamp UTC":
            format_string = "#,0"
        else:
            format_string = None
        if format_string:
            rendered.append(f"\t\tformatString: {format_string}")
        rendered.append("")
    return "\n".join(rendered)


def build() -> None:
    if not (MODEL / "model.tmdl").is_file():
        raise FileNotFoundError("Open and save a Desktop PBIP project first")
    if not EXPORT_DIR.is_dir():
        raise FileNotFoundError("Run src/export_dashboard.py first")

    query_names = sorted(
        file.stem for file in QUERY_DIR.glob("*.m") if file.stem != "ImportCsv"
    )
    model_path = MODEL / "model.tmdl"
    model_text = model_path.read_text(encoding="utf-8-sig")
    if "ref table dim_month" not in model_text:
        raise ValueError("Unexpected Desktop model; refusing to replace it")
    before_refs, after_refs = model_text.split("ref table dim_month", 1)
    # Preserve Desktop's culture reference and replace its generated date tables.
    other_refs = "ref table dim_month" + after_refs
    # The initial CSV import created an automatic date hierarchy. Replacing
    # dim_month removes its variation, so the orphan generated tables go too.
    other_refs = "\n".join(
        line for line in other_refs.splitlines()
        if not line.startswith(("ref table DateTableTemplate_", "ref table LocalDateTable_"))
    ) + "\n"
    for name in query_names:
        if name != "dim_month" and f"ref table {name}\n" not in other_refs:
            other_refs += f"\nref table {name}\n"
    for name in ("ExportFolder", "ImportCsv"):
        if f"ref expression {name}" not in other_refs:
            other_refs += f"ref expression {name}\n"
    before_refs = re.sub(
        r'annotation PBI_QueryOrder = \[[^\n]+\]',
        'annotation PBI_QueryOrder = ['
        + ", ".join(f'"{name}"' for name in query_names)
        + "]",
        before_refs,
    )
    replace_text(model_path, before_refs + other_refs)

    expression_file = MODEL / "expressions.tmdl"
    folder_m = str(EXPORT_DIR).replace('"', '""')
    helper = (QUERY_DIR / "ImportCsv.m").read_text(encoding="utf-8").strip()
    replace_text(expression_file,
        f'expression ExportFolder = "{folder_m}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\n'
        + "expression ImportCsv =\n"
        + indent_expression(helper, 1)
        + "\n",
    )

    for name in query_names:
        query = (QUERY_DIR / f"{name}.m").read_text(encoding="utf-8").strip()
        columns = re.findall(r'\{"([^"]+)",\s*([^}]+)\}', query)
        if not columns:
            raise ValueError(f"No typed columns found in {name}.m")
        lines = [f"table {name}", ""]
        for column, m_type in columns:
            m_type = m_type.strip()
            if m_type not in TYPE_MAP:
                raise ValueError(f"Unknown M type {m_type} in {name}")
            lines += [
                f"\tcolumn {column}",
                f"\t\tdataType: {TYPE_MAP[m_type]}",
                "\t\tsummarizeBy: none",
                f"\t\tsourceColumn: {column}",
                "",
            ]
        lines += [
            f"\tpartition {name} = m",
            "\t\tmode: import",
            "\t\tsource =",
            indent_expression(query, 3),
            "",
        ]
        if name == "dim_month":
            lines.append(render_measures())
        replace_text(MODEL / "tables" / f"{name}.tmdl", "\n".join(lines))

    relationship_path = MODEL / "relationships.tmdl"
    relation_lines = []
    for one_table, one_column, many_table, many_column in RELATIONSHIPS:
        relation_lines += [
            f"relationship {one_table}_{many_table}",
            f"\tfromColumn: {many_table}.{many_column}",
            f"\ttoColumn: {one_table}.{one_column}",
            "",
        ]
    replace_text(relationship_path, "\n".join(relation_lines))

    for prefix in ("DateTableTemplate_", "LocalDateTable_"):
        for generated_table in (MODEL / "tables").glob(prefix + "*.tmdl"):
            generated_table.unlink()

    # Desktop's ignored data cache contains the older one-table metadata.
    cache_path = MODEL.parent / ".pbi" / "cache.abf"
    cache_path.unlink(missing_ok=True)

    print(f"Wrote {len(query_names)} import tables, 40 measures, and {len(RELATIONSHIPS)} relationships")


if __name__ == "__main__":
    build()
