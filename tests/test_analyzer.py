"""Unit and integration tests for DataSentinel Analyzer and CLI
"""

import tempfile
import unittest
from pathlib import Path

from core.analyzer import DataSentinel
from core.rules import ColumnRule
import main


class TestDataSentinelAnalyzer(unittest.TestCase):
    """End-to-end tests for analyzer with existing sample and synthetic datasets."""

    def test_existing_sample_csv_audit(self):
        """Audits the existing sample.csv and verifies exact findings and scores."""
        sample_path = Path(__file__).resolve().parent.parent / "sample.csv"
        self.assertTrue(sample_path.exists(), "sample.csv must exist in the project")

        analyzer = DataSentinel(
            rules={"age": ColumnRule(column="age", data_type="int", min_value=0, max_value=120)}
        )
        report = analyzer.analyze_file(sample_path)

        # Dataset metrics
        self.assertEqual(report.total_rows, 5)
        self.assertEqual(report.total_columns, 3)
        self.assertEqual(report.column_names, ["name", "age", "city"])

        # Quality findings
        self.assertEqual(report.missing_values_count, 0)
        self.assertEqual(report.duplicate_rows_count, 1)
        self.assertEqual(report.duplicate_row_numbers, [4])  # Line 4 is identical to Line 2
        self.assertEqual(report.invalid_values_count, 1)     # Line 5 has age = -5

        # Scores
        # Total cells = 15. Missing = 0 -> 100.0%
        # Total rows = 5. Duplicates = 1 -> 80.0%
        # Evaluated cells in 'age' = 5. Invalid = 1 -> 80.0%
        # Overall = 0.35*100.0 + 0.35*80.0 + 0.30*80.0 = 35.0 + 28.0 + 24.0 = 87.0
        self.assertEqual(report.scores.completeness, 100.0)
        self.assertEqual(report.scores.validity, 80.0)
        self.assertEqual(report.scores.uniqueness, 80.0)
        self.assertEqual(report.scores.overall, 87.0)

    def test_dataset_with_different_column_names(self):
        """Verifies that the engine generalizes to arbitrary domains and schemas."""
        headers = ["sku", "category", "price", "stock_qty"]
        rows = [
            ["SKU-001", "Electronics", "299.99", "15"],
            ["SKU-002", "Books", "19.50", "120"],
            ["SKU-003", "Clothing", "invalid_price", "0"],
        ]
        analyzer = DataSentinel(
            rules={
                "price": ColumnRule(column="price", data_type="float", min_value=0.01),
                "stock_qty": ColumnRule(column="stock_qty", data_type="int", min_value=0),
            }
        )
        report = analyzer.analyze_data(headers, rows)

        self.assertEqual(report.total_rows, 3)
        self.assertEqual(report.total_columns, 4)
        self.assertEqual(report.invalid_values_count, 1)
        # Invalid value is in 'price' at row 3 (line 4)
        invalid_issues = [i for i in report.issues if i.issue_type == "invalid_value"]
        self.assertEqual(len(invalid_issues), 1)
        self.assertEqual(invalid_issues[0].column, "price")
        self.assertEqual(invalid_issues[0].row_number, 4)

    def test_whitespace_cells_detected_across_all_columns(self):
        """Verifies that blank or whitespace-only cells in ANY column are flagged as missing."""
        headers = ["name", "email", "phone"]
        rows = [
            ["Alice", "alice@example.com", "1234567890"],
            ["  ", "bob@example.com", "0987654321"],
            ["Charlie", "", "5555555555"],
            ["Diana", "diana@example.com", "   "],
        ]
        analyzer = DataSentinel()
        report = analyzer.analyze_data(headers, rows)

        self.assertEqual(report.missing_values_count, 3)
        missing_columns = [i.column for i in report.issues if i.issue_type == "missing_value"]
        self.assertIn("name", missing_columns)
        self.assertIn("email", missing_columns)
        self.assertIn("phone", missing_columns)

    def test_cli_main_execution(self):
        """Verifies main.py CLI execution returns status code 0 on existing sample."""
        sample_path = Path(__file__).resolve().parent.parent / "sample.csv"
        exit_code = main.main(str(sample_path))
        self.assertEqual(exit_code, 0)

    def test_cli_main_non_existent_file(self):
        """Verifies main.py handles missing files cleanly without crashing."""
        exit_code = main.main("non_existent_dataset_random.csv")
        self.assertEqual(exit_code, 1)

    def test_cli_print_report_unconstrained_validity_none(self):
        """Verifies CLI print_cli_report prints N/A and does not crash when validity is None."""
        import io
        import sys
        analyzer = DataSentinel()
        report = analyzer.analyze_data(headers=["name", "city"], rows=[["Aman", "Delhi"]])
        self.assertIsNone(report.scores.validity)

        captured = io.StringIO()
        old_stdout = sys.stdout
        try:
            sys.stdout = captured
            main.print_cli_report(report)
        finally:
            sys.stdout = old_stdout

        output = captured.getvalue()
        self.assertIn("N/A", output)
        self.assertIn("No validation rules evaluated", output)
        self.assertIn("Weighted: 53.8% Comp | 46.2% Uniq | Val: N/A", output)

    def test_empty_and_header_only_files_via_analyzer(self):
        """Verifies analyze_file returns 0.0 scores for empty files and header-only files."""
        # 1. 0-byte file
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".csv") as tmp:
            p_empty = Path(tmp.name)
        try:
            analyzer = DataSentinel()
            report_empty = analyzer.analyze_file(p_empty)
            self.assertEqual(report_empty.total_rows, 0)
            self.assertEqual(report_empty.scores.overall, 0.0)
            self.assertTrue(any(i.issue_type == "schema_warning" for i in report_empty.issues))
        finally:
            p_empty.unlink(missing_ok=True)

        # 2. Header-only file
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".csv", encoding="utf-8") as tmp:
            tmp.write("col_x,col_y\n")
            p_headers = Path(tmp.name)
        try:
            analyzer = DataSentinel()
            report_headers = analyzer.analyze_file(p_headers)
            self.assertEqual(report_headers.total_rows, 0)
            self.assertEqual(report_headers.total_columns, 2)
            self.assertEqual(report_headers.scores.overall, 0.0)
            self.assertTrue(any(i.issue_type == "schema_warning" for i in report_headers.issues))
        finally:
            p_headers.unlink(missing_ok=True)

    def test_csv_with_blank_lines_preserves_expected_metrics(self):
        """CSV with blank lines between records should not count blank lines as rows or missing cells."""
        content = "name,age\nAlice,25\n\nBob,30\n\n\nCharlie,35\n\n"
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".csv", encoding="utf-8") as tmp:
            tmp.write(content)
            p = Path(tmp.name)
        try:
            analyzer = DataSentinel(
                rules={"age": ColumnRule(column="age", data_type="int", min_value=0, max_value=120)}
            )
            report = analyzer.analyze_file(p)
            self.assertEqual(report.total_rows, 3)
            self.assertEqual(report.missing_values_count, 0)
            self.assertEqual(report.scores.completeness, 100.0)
            self.assertEqual(report.scores.validity, 100.0)
            self.assertEqual(report.scores.uniqueness, 100.0)
            self.assertEqual(report.scores.overall, 100.0)
        finally:
            p.unlink(missing_ok=True)

    def test_string_length_violation_in_analyzer_preserves_full_issue_value(self):
        """String length violations create invalid_value issues with truncated preview in message but full value preserved."""
        long_name = "A" * 60
        headers = ["username"]
        rows = [
            ["alice"],
            [long_name],  # exceeds max_length=10
        ]
        analyzer = DataSentinel(
            rules={"username": ColumnRule(column="username", data_type="str", max_length=10)}
        )
        report = analyzer.analyze_data(headers, rows)

        self.assertEqual(report.invalid_values_count, 1)
        self.assertEqual(len(report.issues), 1)
        issue = report.issues[0]
        self.assertEqual(issue.issue_type, "invalid_value")
        self.assertEqual(issue.column, "username")
        self.assertEqual(issue.row_number, 3)
        # Message has 50-char preview with ellipsis
        self.assertIn("A" * 50 + "...", issue.message)
        # QualityIssue.value preserves full 60-character original value intact
        self.assertEqual(issue.value, long_name)

    def test_max_issues_capping_and_exact_metric_counts(self):
        """Bounded issue collection caps detailed findings while preserving 100% exact scores and metrics."""
        headers = ["id", "val"]
        # Generate 20 rows of missing values in 'val'
        rows = [[str(i), "   "] for i in range(1, 21)]

        analyzer = DataSentinel(max_issues=5)
        report = analyzer.analyze_data(headers, rows)

        # Issues collection bounded
        self.assertEqual(len(report.issues), 5)
        self.assertEqual(report.total_issues_count, 20)
        self.assertTrue(report.issues_truncated)
        self.assertEqual(report.max_issues, 5)

        # Aggregate metrics remain 100% exact
        self.assertEqual(report.total_rows, 20)
        self.assertEqual(report.missing_values_count, 20)
        self.assertEqual(report.column_summaries["val"].missing_count, 20)
        self.assertEqual(report.scores.completeness, 50.0)  # 20 present out of 40 total cells

    def test_max_issues_constructor_validation(self):
        """DataSentinel constructor validates max_issues types and positive boundaries."""
        with self.assertRaises(ValueError):
            DataSentinel(max_issues=0)
        with self.assertRaises(ValueError):
            DataSentinel(max_issues=-5)
        with self.assertRaises(TypeError):
            DataSentinel(max_issues="100")
        with self.assertRaises(TypeError):
            DataSentinel(max_issues=True)
        with self.assertRaises(TypeError):
            DataSentinel(max_issues=50.5)

    def test_cli_print_report_sanitizes_file_path(self):
        """CLI report output displays only sanitized basename, protecting directory hierarchies."""
        import io
        import sys

        analyzer = DataSentinel()
        report = analyzer.analyze_data(headers=["col"], rows=[["1"]])
        report.file_path = r"C:\Sensitive\User\Projects\DataSentinel\secret_data.csv"

        captured = io.StringIO()
        old_stdout = sys.stdout
        try:
            sys.stdout = captured
            main.print_cli_report(report)
        finally:
            sys.stdout = old_stdout

        output = captured.getvalue()
        self.assertIn("Target File:        secret_data.csv", output)
        self.assertNotIn(r"C:\Sensitive", output)

    def test_cli_print_report_truncation_notice(self):
        """CLI report output displays truncation warning when findings are capped."""
        import io
        import sys

        headers = ["x"]
        rows = [[""] for _ in range(15)]
        analyzer = DataSentinel(max_issues=3)
        report = analyzer.analyze_data(headers, rows)
        self.assertTrue(report.issues_truncated)

        captured = io.StringIO()
        old_stdout = sys.stdout
        try:
            sys.stdout = captured
            main.print_cli_report(report)
        finally:
            sys.stdout = old_stdout

        output = captured.getvalue()
        self.assertIn(f"Detailed findings capped at 3 of {report.total_issues_count} total issues.", output)

    def test_cli_main_with_auto_rules_flag(self):
        """Verifies CLI execution with --auto-rules flag profiles dataset and succeeds."""
        import io
        import sys

        sample_path = Path(__file__).resolve().parent.parent / "sample.csv"
        captured = io.StringIO()
        old_stdout = sys.stdout
        try:
            sys.stdout = captured
            exit_code = main.main(str(sample_path), auto_rules=True)
        finally:
            sys.stdout = old_stdout

        self.assertEqual(exit_code, 0)
        output = captured.getvalue()
        self.assertIn("[DataSentinel Profiler] Auto-inferred", output)
        self.assertIn("DATA SENTINEL -- DATA QUALITY AUDIT", output)

    def test_cli_main_min_score_pass(self):
        """Verifies CLI execution passes with exit code 0 when score meets threshold."""
        import io
        import sys

        sample_path = Path(__file__).resolve().parent.parent / "sample.csv"
        captured_out = io.StringIO()
        old_stdout = sys.stdout
        try:
            sys.stdout = captured_out
            # sample.csv default rule score is 87.0%
            exit_code = main.main(str(sample_path), min_score=80.0)
        finally:
            sys.stdout = old_stdout

        self.assertEqual(exit_code, 0)
        output = captured_out.getvalue()
        self.assertIn("[QUALITY GATE PASSED]", output)
        self.assertIn("meets threshold 80.00%", output)

    def test_cli_main_min_score_fail(self):
        """Verifies CLI execution fails with exit code 2 when score is below threshold."""
        import io
        import sys

        sample_path = Path(__file__).resolve().parent.parent / "sample.csv"
        captured_out = io.StringIO()
        captured_err = io.StringIO()
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        try:
            sys.stdout = captured_out
            sys.stderr = captured_err
            # sample.csv default rule score is 87.0% (< 95.0%)
            exit_code = main.main(str(sample_path), min_score=95.0)
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

        self.assertEqual(exit_code, 2)
        err_output = captured_err.getvalue()
        self.assertIn("[QUALITY GATE FAILED]", err_output)
        self.assertIn("is below required threshold 95.00%", err_output)

    def test_cli_main_min_score_invalid_threshold(self):
        """Verifies CLI execution rejects invalid threshold with exit code 1."""
        import io
        import sys

        sample_path = Path(__file__).resolve().parent.parent / "sample.csv"
        captured_err = io.StringIO()
        old_stderr = sys.stderr
        try:
            sys.stderr = captured_err
            exit_code = main.main(str(sample_path), min_score=150.0)
        finally:
            sys.stderr = old_stderr

        self.assertEqual(exit_code, 1)
        err_output = captured_err.getvalue()
        self.assertIn("--min-score must be a numeric value between 0.0 and 100.0", err_output)


if __name__ == "__main__":
    unittest.main()
