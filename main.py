"""DataSentinel CLI Entry Point

Executes data quality audits on CSV files and renders clean, structured terminal reports.
"""

import sys
from pathlib import Path
from typing import Optional

from core.analyzer import DataSentinel
from core.export import sanitize_file_path
from core.loader import DataSentinelError, load_csv
from core.models import QualityReport
from core.profiler import infer_rules_from_profiles, profile_columns
from core.rules import ColumnRule


def render_score_bar(score: Optional[float], width: int = 20) -> str:
    """Renders a visual ASCII progress bar for scores between 0 and 100."""
    if score is None:
        return f"[{' ' * width}]   N/A"
    filled = int(round((score / 100.0) * width))
    filled = max(0, min(width, filled))
    bar = "=" * filled + " " * (width - filled)
    return f"[{bar}] {score:5.1f}%"


def print_cli_report(report: QualityReport) -> None:
    """Prints a structured, user-friendly quality report to stdout."""
    print("=" * 64)
    print("            DATA SENTINEL -- DATA QUALITY AUDIT")
    print("=" * 64)
    print(f"Target File:        {sanitize_file_path(report.file_path)}")
    print(f"Total Rows:         {report.total_rows}")
    print(f"Total Columns:      {report.total_columns}")
    if report.column_names:
        print(f"Columns:            {', '.join(report.column_names)}")
    print("-" * 64)
    if report.scores.validity is not None:
        print("DIMENSION SCORES (Weighted: 35% Comp | 35% Val | 30% Uniq)")
    else:
        print("DIMENSION SCORES (Weighted: 53.8% Comp | 46.2% Uniq | Val: N/A)")
    print("-" * 64)
    print(f"Completeness:       {render_score_bar(report.scores.completeness)} ({report.missing_values_count} missing cells)")
    if report.scores.validity is not None:
        print(f"Validity:           {render_score_bar(report.scores.validity)} ({report.invalid_values_count} invalid values)")
    else:
        print(f"Validity:           {render_score_bar(None)} (No validation rules evaluated)")
    print(f"Uniqueness:         {render_score_bar(report.scores.uniqueness)} ({report.duplicate_rows_count} duplicate rows)")
    print("-" * 64)
    overall_bar = render_score_bar(report.scores.overall)
    print(f"OVERALL DQ SCORE:   {overall_bar.replace('%', ' / 100')}")
    print("=" * 64)

    # Column breakdown
    if report.column_summaries:
        print("\nCOLUMN-LEVEL METRICS:")
        print("-" * 64)
        for col_name, summary in report.column_summaries.items():
            rule_text = f"Rule: {summary.rule_description}" if summary.rule_description else "Unconstrained"
            status_text = f"invalid: {summary.invalid_count}" if summary.invalid_count > 0 else "valid"
            print(
                f"- {col_name:<15} | {summary.total_cells} cells | "
                f"missing: {summary.missing_count} ({summary.completeness_score}% complete) | "
                f"{status_text} | {rule_text}"
            )

    # Issues breakdown
    print("\nFINDINGS & ISSUES DETECTED:")
    print("-" * 64)
    if not report.issues:
        print("[OK] No quality issues found. All records meet configured criteria.")
    else:
        for idx, issue in enumerate(report.issues, 1):
            row_str = f"Row {issue.row_number}" if issue.row_number is not None else "Dataset"
            col_str = f" [{issue.column}]" if issue.column else ""
            print(f"{idx:2d}. [{row_str}]{col_str} ({issue.issue_type.upper()}): {issue.message}")
        if getattr(report, "issues_truncated", False):
            total_count = getattr(report, "total_issues_count", len(report.issues))
            print(f"\n[!] Note: Detailed findings capped at {len(report.issues)} of {total_count} total issues.")
    print("=" * 64)


def main(
    file_arg: Optional[str] = None,
    auto_rules: bool = False,
    min_score: Optional[float] = None,
) -> int:
    """Main CLI execution flow."""
    # Check if file_arg itself was passed as the flag
    if file_arg == "--auto-rules":
        file_arg = None
        auto_rules = True

    # Validate min_score threshold if provided
    if min_score is not None:
        try:
            min_score = float(min_score)
            if not (0.0 <= min_score <= 100.0):
                raise ValueError("Out of range")
        except (ValueError, TypeError):
            print(
                f"\n[DataSentinel Error] --min-score must be a numeric value between 0.0 and 100.0 (received: {min_score}).\n",
                file=sys.stderr,
            )
            return 1

    # Determine target file path
    if file_arg:
        target_path = Path(file_arg)
    else:
        # Default to sample.csv in current directory or script's directory
        default_file = Path("sample.csv")
        if default_file.exists():
            target_path = default_file
        else:
            target_path = Path(__file__).resolve().parent / "sample.csv"

    # Configure validation rules
    if auto_rules:
        try:
            parsed = load_csv(target_path)
            dict_rows = [dict(zip(parsed.headers, row)) for _, row in parsed.rows]
            profiles = profile_columns(parsed.headers, dict_rows)
            rules = infer_rules_from_profiles(profiles)
            print(f"[DataSentinel Profiler] Auto-inferred {len(rules)} rule(s) from dataset.")
        except DataSentinelError as e:
            print(f"\n[DataSentinel Error] {e}\n", file=sys.stderr)
            return 1
        except Exception as e:
            print(f"\n[DataSentinel Profiler Error] Failed to profile dataset: {e}\n", file=sys.stderr)
            return 1
    else:
        # Default age rule for sample dataset
        rules = {
            "age": ColumnRule(
                column="age",
                data_type="int",
                min_value=0,
                max_value=120,
            )
        }

    analyzer = DataSentinel(rules=rules)

    try:
        report = analyzer.analyze_file(target_path)
        print_cli_report(report)

        if min_score is not None:
            if report.scores.overall < min_score:
                print(
                    f"\n[QUALITY GATE FAILED] Overall score {report.scores.overall:.2f}% is below required threshold {min_score:.2f}%.\n",
                    file=sys.stderr,
                )
                return 2
            else:
                print(
                    f"\n[QUALITY GATE PASSED] Overall score {report.scores.overall:.2f}% meets threshold {min_score:.2f}%.\n"
                )
                return 0

        return 0
    except DataSentinelError as e:
        print(f"\n[DataSentinel Error] {e}\n", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"\n[Unexpected Error] An error occurred while processing: {e}\n", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raw_args = sys.argv[1:]
    parsed_file = None
    is_auto = False
    parsed_min_score = None
    parse_error = None

    idx = 0
    while idx < len(raw_args):
        arg = raw_args[idx]
        if arg == "--auto-rules":
            is_auto = True
            idx += 1
        elif arg.startswith("--min-score="):
            val_str = arg.split("=", 1)[1]
            try:
                score_val = float(val_str)
                if not (0.0 <= score_val <= 100.0):
                    parse_error = f"--min-score must be a numeric value between 0.0 and 100.0 (received: {val_str})."
                else:
                    parsed_min_score = score_val
            except ValueError:
                parse_error = f"--min-score must be a numeric value between 0.0 and 100.0 (received: {val_str})."
            idx += 1
        elif arg == "--min-score":
            if idx + 1 < len(raw_args):
                val_str = raw_args[idx + 1]
                try:
                    score_val = float(val_str)
                    if not (0.0 <= score_val <= 100.0):
                        parse_error = f"--min-score must be a numeric value between 0.0 and 100.0 (received: {val_str})."
                    else:
                        parsed_min_score = score_val
                except ValueError:
                    parse_error = f"--min-score must be a numeric value between 0.0 and 100.0 (received: {val_str})."
                idx += 2
            else:
                parse_error = "--min-score requires a numeric threshold value (e.g. --min-score 85.0)."
                idx += 1
        else:
            if parsed_file is None and not arg.startswith("-"):
                parsed_file = arg
            idx += 1

    if parse_error:
        print(f"\n[DataSentinel Error] {parse_error}\n", file=sys.stderr)
        sys.exit(1)

    sys.exit(main(parsed_file, auto_rules=is_auto, min_score=parsed_min_score))
