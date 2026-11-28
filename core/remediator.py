"""DataSentinel Actionable Data Remediation

Splits audited tabular CSV datasets into production-ready clean datasets
and quarantined failure rows with diagnostic CSV line numbers and reasons.
"""

import csv
from dataclasses import dataclass
import io
from typing import Any, Dict, List, Optional, Tuple, Union

from .rules import ColumnRule


@dataclass
class RemediationResult:
    """Represents the outcome of a clean vs. quarantine dataset split."""
    total_rows: int
    clean_rows_count: int
    quarantined_rows_count: int
    clean_csv: str
    quarantine_csv: str

    def to_dict(self) -> Dict[str, Any]:
        """Serializes remediation metrics to dictionary."""
        return {
            "total_rows": self.total_rows,
            "clean_rows_count": self.clean_rows_count,
            "quarantined_rows_count": self.quarantined_rows_count,
        }


def _escape_formula_cell(val: Any) -> str:
    """Neutralizes spreadsheet formula triggers for safe CSV exportation."""
    if val is None:
        return ""
    s = str(val)
    if not s:
        return ""
    if s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s


def _render_csv_string(headers: List[str], rows: List[List[str]]) -> str:
    """Renders headers and rows to a safe RFC-4180 CSV string using standard library."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(headers)
    for r in rows:
        writer.writerow(r)
    return buffer.getvalue()


def split_clean_and_quarantine(
    column_names: List[str],
    rows: Union[List[Dict[str, Any]], List[List[Any]], List[Tuple[Any, ...]]],
    rules: Optional[Dict[str, ColumnRule]] = None,
    line_numbers: Optional[List[int]] = None,
    neutralize_formulas: bool = False,
) -> RemediationResult:
    """Splits tabular records into clean and quarantined datasets.

    Evaluates rows using the exact same missing-value, rule-violation, and
    duplicate-row semantics as DataSentinel:
      - First duplicate row is preserved as clean (if otherwise valid).
      - Subsequent identical records are quarantined with reasons.
      - Missing or whitespace-only cells are flagged and quarantined.
      - Rule violations are flagged and quarantined.

    Args:
        column_names: List of column names in the dataset.
        rows: Tabular data rows (list of dicts or list of lists/tuples).
        rules: Optional dictionary of active ColumnRules.
        line_numbers: Optional 1-indexed CSV physical line numbers per row.
        neutralize_formulas: When True, prepends single quote to formula triggers.

    Returns:
        RemediationResult containing row counts and CSV strings.
    """
    active_rules = rules or {}

    # Handle empty datasets gracefully
    if not rows or not column_names:
        clean_csv = _render_csv_string(column_names, [])
        quarantine_csv = _render_csv_string(column_names + ["_quarantine_line", "_quarantine_reasons"], [])
        return RemediationResult(
            total_rows=0,
            clean_rows_count=0,
            quarantined_rows_count=0,
            clean_csv=clean_csv,
            quarantine_csv=quarantine_csv,
        )

    clean_records: List[List[str]] = []
    quarantine_records: List[List[str]] = []

    # Uniqueness tracking: record_tuple -> first seen CSV line number
    seen_records: Dict[Tuple[str, ...], int] = {}

    for idx, row in enumerate(rows):
        line_num = line_numbers[idx] if (line_numbers and idx < len(line_numbers)) else (idx + 2)

        # Standardize row as list of string values matching column_names order
        if isinstance(row, dict):
            raw_values = [str(row.get(col, "") if row.get(col) is not None else "") for col in column_names]
        elif isinstance(row, (list, tuple)):
            # If row is a (line_num, vals) pair
            if len(row) == 2 and isinstance(row[0], int) and isinstance(row[1], (list, tuple)):
                vals = row[1]
            else:
                vals = row
            raw_values = [str(vals[i] if i < len(vals) and vals[i] is not None else "") for i in range(len(column_names))]
        else:
            raw_values = ["" for _ in column_names]

        row_issues: List[str] = []

        # 1. Uniqueness check
        record_tuple = tuple(raw_values)
        if record_tuple in seen_records:
            first_line = seen_records[record_tuple]
            row_issues.append(f"Duplicate record: identical to row {first_line}")
        else:
            seen_records[record_tuple] = line_num

        # 2. Completeness & Validity checks (cell-by-cell)
        for c_idx, col in enumerate(column_names):
            cell_val = raw_values[c_idx]

            # Missing or whitespace-only
            if cell_val is None or cell_val.strip() == "":
                row_issues.append(f"Column '{col}' has a missing or blank value")
            else:
                # Rule constraint validation
                if col in active_rules:
                    rule = active_rules[col]
                    if getattr(rule, "is_constrained", True):
                        is_valid, reason = rule.validate(cell_val)
                        if not is_valid:
                            row_issues.append(reason or f"Invalid value in '{col}'")

        # 3. Formula neutralization if requested
        if neutralize_formulas:
            export_values = [_escape_formula_cell(v) for v in raw_values]
        else:
            export_values = list(raw_values)

        # 4. Partition row into clean or quarantine
        if not row_issues:
            clean_records.append(export_values)
        else:
            reasons_summary = "; ".join(row_issues)
            if neutralize_formulas:
                reasons_summary = _escape_formula_cell(reasons_summary)
            quarantine_records.append(export_values + [str(line_num), reasons_summary])

    clean_csv_str = _render_csv_string(column_names, clean_records)
    quarantine_headers = column_names + ["_quarantine_line", "_quarantine_reasons"]
    quarantine_csv_str = _render_csv_string(quarantine_headers, quarantine_records)

    return RemediationResult(
        total_rows=len(rows),
        clean_rows_count=len(clean_records),
        quarantined_rows_count=len(quarantine_records),
        clean_csv=clean_csv_str,
        quarantine_csv=quarantine_csv_str,
    )
