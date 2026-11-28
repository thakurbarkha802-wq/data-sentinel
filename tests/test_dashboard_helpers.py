"""Unit tests for DataSentinel Dashboard Helpers and In-Memory Analysis
"""

import unittest
from core.dashboard_helpers import (
    MAX_UPLOAD_SIZE_BYTES,
    build_download_filename,
    clear_all_rule_widget_states,
    clear_column_widget_state,
    extract_column_names,
    get_score_color,
    neutralize_csv_formula,
    parse_rule_form_inputs,
    sanitize_markdown_text,
    validate_upload_size,
)
from core.rules import ColumnRule
import app


class TestDashboardHelpers(unittest.TestCase):
    """Tests lightweight header extraction, form validation, widget isolation, and in-memory auditing."""

    def test_extract_column_names_valid(self):
        csv_bytes = b"id,name,department\n1,Alice,Engineering\n2,Bob,Product\n"
        cols = extract_column_names(csv_bytes)
        self.assertEqual(cols, ["id", "name", "department"])

    def test_extract_column_names_duplicate_and_empty(self):
        csv_bytes = b"id,name,email,name,\n1,Alice,alice@example.com,Alice2,extra\n"
        cols = extract_column_names(csv_bytes)
        self.assertEqual(cols, ["id", "name", "email", "name_2", "Unnamed_5"])

    def test_extract_column_names_empty_and_whitespace(self):
        self.assertEqual(extract_column_names(b""), [])
        self.assertEqual(extract_column_names(b"   \n\n\t\n"), [])

    def test_extract_column_names_utf8_bom(self):
        csv_bytes = "sku,price,qty\nSKU-1,10.5,100\n".encode("utf-8-sig")
        cols = extract_column_names(csv_bytes)
        self.assertEqual(cols, ["sku", "price", "qty"])

    def test_parse_rule_form_inputs_valid_int(self):
        rule, err = parse_rule_form_inputs(
            selected_col="age",
            rule_type="Integer (int)",
            has_min=True,
            min_val=18.0,
            has_max=True,
            max_val=65.0,
        )
        self.assertIsNone(err)
        self.assertIsNotNone(rule)
        self.assertEqual(rule.column, "age")
        self.assertEqual(rule.data_type, "int")
        self.assertEqual(rule.min_value, 18.0)
        self.assertEqual(rule.max_value, 65.0)

    def test_parse_rule_form_inputs_unconstrained(self):
        rule, err = parse_rule_form_inputs(
            selected_col="notes",
            rule_type="None (Unconstrained)",
            has_min=False,
            min_val=None,
            has_max=False,
            max_val=None,
        )
        self.assertIsNone(err)
        self.assertIsNone(rule)

    def test_parse_rule_form_inputs_contradictory_range(self):
        rule, err = parse_rule_form_inputs(
            selected_col="score",
            rule_type="Integer (int)",
            has_min=True,
            min_val=100.0,
            has_max=True,
            max_val=50.0,
        )
        self.assertIsNone(rule)
        self.assertIsNotNone(err)
        self.assertIn("cannot exceed maximum", err.lower())

    def test_parse_rule_form_inputs_type_mapping(self):
        # Float
        r_float, _ = parse_rule_form_inputs("price", "Decimal (float)", False, None, False, None)
        self.assertEqual(r_float.data_type, "float")

        # String
        r_str, _ = parse_rule_form_inputs("city", "Text (str)", False, None, False, None)
        self.assertEqual(r_str.data_type, "str")

    def test_parse_rule_form_inputs_string_lengths(self):
        # Valid string lengths
        rule, err = parse_rule_form_inputs(
            selected_col="code",
            rule_type="Text (str)",
            has_min=False,
            min_val=None,
            has_max=False,
            max_val=None,
            has_min_len=True,
            min_len=2,
            has_max_len=True,
            max_len=10,
        )
        self.assertIsNone(err)
        self.assertIsNotNone(rule)
        self.assertEqual(rule.data_type, "str")
        self.assertEqual(rule.min_length, 2)
        self.assertEqual(rule.max_length, 10)

        # Contradictory string lengths
        rule_bad, err_bad = parse_rule_form_inputs(
            selected_col="code",
            rule_type="Text (str)",
            has_min=False,
            min_val=None,
            has_max=False,
            max_val=None,
            has_min_len=True,
            min_len=10,
            has_max_len=True,
            max_len=2,
        )
        self.assertIsNone(rule_bad)
        self.assertIsNotNone(err_bad)
        self.assertIn("cannot exceed maximum length", err_bad.lower())

    def test_parse_rule_form_inputs_rejects_float_and_bool_lengths(self):
        """Verifies parse_rule_form_inputs rejects non-integer floats and bools for both min_len and max_len."""
        # 1. Float min_len
        r, err = parse_rule_form_inputs("code", "Text (str)", False, None, False, None, has_min_len=True, min_len=3.5)
        self.assertIsNone(r)
        self.assertIn("minimum length must be an integer, found float", err.lower())

        # 2. Bool min_len (True and False)
        for bool_val in (True, False):
            r, err = parse_rule_form_inputs("code", "Text (str)", False, None, False, None, has_min_len=True, min_len=bool_val)
            self.assertIsNone(r)
            self.assertIn("minimum length must be an integer, found bool", err.lower())

        # 3. Float max_len
        r, err = parse_rule_form_inputs("code", "Text (str)", False, None, False, None, has_max_len=True, max_len=10.5)
        self.assertIsNone(r)
        self.assertIn("maximum length must be an integer, found float", err.lower())

        # 4. Bool max_len (True and False)
        for bool_val in (True, False):
            r, err = parse_rule_form_inputs("code", "Text (str)", False, None, False, None, has_max_len=True, max_len=bool_val)
            self.assertIsNone(r)
            self.assertIn("maximum length must be an integer, found bool", err.lower())

        # 5. Non-negative zero accepted
        r_zero, err_zero = parse_rule_form_inputs(
            "code", "Text (str)", False, None, False, None, has_min_len=True, min_len=0, has_max_len=True, max_len=0
        )
        self.assertIsNone(err_zero)
        self.assertIsNotNone(r_zero)
        self.assertEqual(r_zero.min_length, 0)
        self.assertEqual(r_zero.max_length, 0)

    def test_clear_column_widget_state(self):
        state = {
            "rule_type_age": "Integer (int)",
            "rule_has_min_age": True,
            "rule_min_val_age": 0.0,
            "rule_has_min_len_age": True,
            "rule_max_len_age": 10,
            "rule_type_city": "Text (str)",
            "other_key": 123,
        }
        clear_column_widget_state(state, "age")
        self.assertNotIn("rule_type_age", state)
        self.assertNotIn("rule_has_min_age", state)
        self.assertNotIn("rule_min_val_age", state)
        self.assertNotIn("rule_has_min_len_age", state)
        self.assertNotIn("rule_max_len_age", state)
        # Other column and unrelated keys preserved
        self.assertEqual(state["rule_type_city"], "Text (str)")
        self.assertEqual(state["other_key"], 123)

    def test_clear_all_rule_widget_states(self):
        state = {
            "rule_type_age": "Integer (int)",
            "rule_type_city": "Text (str)",
            "rule_min_val_salary": 50000.0,
            "rule_min_len_code": 3,
            "rule_has_max_len_code": True,
            "unrelated_session_var": "keep_me",
        }
        clear_all_rule_widget_states(state)
        self.assertNotIn("rule_type_age", state)
        self.assertNotIn("rule_type_city", state)
        self.assertNotIn("rule_min_val_salary", state)
        self.assertNotIn("rule_min_len_code", state)
        self.assertNotIn("rule_has_max_len_code", state)
        self.assertEqual(state["unrelated_session_var"], "keep_me")

    def test_build_download_filename(self):
        self.assertEqual(build_download_filename("customer data.csv"), "datasentinel_report_customer_data.json")
        self.assertEqual(build_download_filename(r"C:\Secret\sales.csv"), "datasentinel_report_sales.json")
        self.assertEqual(build_download_filename("/var/log/data/metrics.csv"), "datasentinel_report_metrics.json")

    def test_get_score_color(self):
        self.assertEqual(get_score_color(95.0), "#28a745")
        self.assertEqual(get_score_color(80.0), "#28a745")
        self.assertEqual(get_score_color(79.9), "#ffc107")
        self.assertEqual(get_score_color(60.0), "#ffc107")
        self.assertEqual(get_score_color(59.9), "#dc3545")
        self.assertEqual(get_score_color(0.0), "#dc3545")
        # None score returns neutral gray
        self.assertEqual(get_score_color(None), "#6c757d")

    def test_run_audit_in_memory_direct(self):
        """Verifies run_audit analyzes CSV bytes in-memory and outputs expected report without disk writes."""
        csv_bytes = b"name,age,city\nAman,20,Delhi\nKabir,-5,Agra\n"
        rules = {"age": ColumnRule(column="age", data_type="int", min_value=0, max_value=120)}
        report = app.run_audit(csv_bytes, "in_memory_test.csv", rules)

        self.assertIsNotNone(report)
        self.assertEqual(report.file_path, "in_memory_test.csv")
        self.assertEqual(report.total_rows, 2)
        self.assertEqual(report.total_columns, 3)
        self.assertEqual(report.invalid_values_count, 1)  # -5
        self.assertEqual(report.missing_values_count, 0)
        self.assertEqual(report.scores.completeness, 100.0)
        self.assertEqual(report.scores.validity, 50.0)
        self.assertTrue(report.scores.validity_evaluated)

    def test_run_audit_in_memory_without_rules(self):
        """Verifies run_audit without rules results in validity=None and reweighted overall score."""
        csv_bytes = b"name,city\nAman,Delhi\nKabir,Agra\n"
        report = app.run_audit(csv_bytes, "unconstrained.csv", {})

        self.assertIsNotNone(report)
        self.assertIsNone(report.scores.validity)
        self.assertFalse(report.scores.validity_evaluated)
        self.assertEqual(report.scores.completeness, 100.0)
        self.assertEqual(report.scores.uniqueness, 100.0)
        self.assertEqual(report.scores.overall, 100.0)

    def test_validate_upload_size(self):
        """Validates file upload size boundary checks."""
        # Valid sizes
        self.assertIsNone(validate_upload_size(0))
        self.assertIsNone(validate_upload_size(1024 * 1024))
        self.assertIsNone(validate_upload_size(MAX_UPLOAD_SIZE_BYTES))

        # Oversized
        err = validate_upload_size(MAX_UPLOAD_SIZE_BYTES + 1)
        self.assertIsNotNone(err)
        self.assertIn("exceeds maximum allowed limit of 25 MB", err)

        # Custom max_bytes
        self.assertIsNone(validate_upload_size(500, max_bytes=1000))
        err_custom = validate_upload_size(1500, max_bytes=1000)
        self.assertIsNotNone(err_custom)

        # Negative size
        self.assertIn("negative", validate_upload_size(-1).lower())

    def test_neutralize_csv_formula(self):
        """Prepends single quote to leading formula triggers to prevent spreadsheet execution."""
        # Formula triggers
        self.assertEqual(neutralize_csv_formula("=SUM(A1:A10)"), "'=SUM(A1:A10)")
        self.assertEqual(neutralize_csv_formula("+12345"), "'+12345")
        self.assertEqual(neutralize_csv_formula("-50"), "'-50")
        self.assertEqual(neutralize_csv_formula("@cmd"), "'@cmd")
        self.assertEqual(neutralize_csv_formula("\tdata"), "'\tdata")
        self.assertEqual(neutralize_csv_formula("\rdata"), "'\rdata")

        # Non-formula values
        self.assertEqual(neutralize_csv_formula("Normal Text"), "Normal Text")
        self.assertEqual(neutralize_csv_formula(100), "100")
        self.assertEqual(neutralize_csv_formula(None), "—")
        self.assertEqual(neutralize_csv_formula(""), "")

    def test_sanitize_markdown_text(self):
        """Escapes HTML entities and neutralizes Markdown syntax."""
        self.assertEqual(sanitize_markdown_text(""), "")
        self.assertEqual(sanitize_markdown_text("<script>alert(1)</script>"), "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertEqual(sanitize_markdown_text("[Link](http://malicious.com)"), "&#91;Link&#93;(http://malicious.com)")
        self.assertEqual(sanitize_markdown_text("code`block`test"), "code'block'test")
        self.assertEqual(sanitize_markdown_text("safe_text"), "safe_text")


if __name__ == "__main__":
    unittest.main()
