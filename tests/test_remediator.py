"""Unit tests for DataSentinel Remediation Module (Clean vs. Quarantine CSV Split)
"""

import csv
import io
import unittest

from core.dashboard_helpers import generate_remediation_exports
from core.remediator import RemediationResult, split_clean_and_quarantine
from core.rules import ColumnRule


class TestRemediator(unittest.TestCase):
    """Tests for split_clean_and_quarantine and remediation helpers."""

    def test_clean_dataset_all_pass(self):
        """Verifies dataset with zero defects results in 100% clean rows."""
        headers = ["id", "name", "score"]
        rows = [
            {"id": "1", "name": "Alice", "score": "95"},
            {"id": "2", "name": "Bob", "score": "88"},
            {"id": "3", "name": "Charlie", "score": "72"},
        ]
        rules = {"score": ColumnRule(column="score", data_type="int", min_value=0, max_value=100)}

        result = split_clean_and_quarantine(headers, rows, rules=rules)
        self.assertEqual(result.total_rows, 3)
        self.assertEqual(result.clean_rows_count, 3)
        self.assertEqual(result.quarantined_rows_count, 0)

        # Parse clean CSV
        clean_reader = list(csv.DictReader(io.StringIO(result.clean_csv)))
        self.assertEqual(len(clean_reader), 3)
        self.assertEqual(clean_reader[0]["name"], "Alice")
        self.assertNotIn("_quarantine_reasons", clean_reader[0])

        # Quarantine CSV should only have headers
        quar_reader = list(csv.reader(io.StringIO(result.quarantine_csv)))
        self.assertEqual(len(quar_reader), 1)  # Only header
        self.assertEqual(quar_reader[0], ["id", "name", "score", "_quarantine_line", "_quarantine_reasons"])

    def test_quarantine_missing_values(self):
        """Rows with blank or whitespace-only cells are partitioned to quarantine."""
        headers = ["id", "name", "city"]
        rows = [
            {"id": "1", "name": "Alice", "city": "NYC"},
            {"id": "2", "name": "", "city": "SF"},
            {"id": "3", "name": "Charlie", "city": "   "},
        ]

        result = split_clean_and_quarantine(headers, rows)
        self.assertEqual(result.total_rows, 3)
        self.assertEqual(result.clean_rows_count, 1)
        self.assertEqual(result.quarantined_rows_count, 2)

        quar_rows = list(csv.DictReader(io.StringIO(result.quarantine_csv)))
        self.assertEqual(len(quar_rows), 2)
        self.assertEqual(quar_rows[0]["id"], "2")
        self.assertIn("Column 'name' has a missing or blank value", quar_rows[0]["_quarantine_reasons"])
        self.assertEqual(quar_rows[1]["id"], "3")
        self.assertIn("Column 'city' has a missing or blank value", quar_rows[1]["_quarantine_reasons"])

    def test_quarantine_rule_violations(self):
        """Rows violating ColumnRule constraints are quarantined with specific explanations."""
        headers = ["sku", "price", "code"]
        rows = [
            {"sku": "A1", "price": "19.99", "code": "US-1"},
            {"sku": "A2", "price": "invalid_num", "code": "US-2"},
            {"sku": "A3", "price": "-5.00", "code": "US-3"},
            {"sku": "A4", "price": "25.00", "code": "TOOLONGCODE"},
        ]
        rules = {
            "price": ColumnRule(column="price", data_type="float", min_value=0.01),
            "code": ColumnRule(column="code", data_type="str", max_length=5),
        }

        result = split_clean_and_quarantine(headers, rows, rules=rules)
        self.assertEqual(result.clean_rows_count, 1)
        self.assertEqual(result.quarantined_rows_count, 3)

        quar_rows = list(csv.DictReader(io.StringIO(result.quarantine_csv)))
        self.assertEqual(quar_rows[0]["sku"], "A2")
        self.assertIn("Expected float, found non-numeric value", quar_rows[0]["_quarantine_reasons"])
        self.assertEqual(quar_rows[1]["sku"], "A3")
        self.assertIn("is below minimum allowed", quar_rows[1]["_quarantine_reasons"])
        self.assertEqual(quar_rows[2]["sku"], "A4")
        self.assertIn("exceeds maximum allowed", quar_rows[2]["_quarantine_reasons"])

    def test_quarantine_duplicate_rows(self):
        """First occurrence of identical row is clean; subsequent duplicates are quarantined."""
        headers = ["id", "val"]
        rows = [
            {"id": "1", "val": "A"},
            {"id": "2", "val": "B"},
            {"id": "1", "val": "A"},  # Duplicate of line 2
            {"id": "1", "val": "A"},  # Triplicate
        ]

        result = split_clean_and_quarantine(headers, rows)
        self.assertEqual(result.total_rows, 4)
        self.assertEqual(result.clean_rows_count, 2)
        self.assertEqual(result.quarantined_rows_count, 2)

        clean_rows = list(csv.DictReader(io.StringIO(result.clean_csv)))
        self.assertEqual(len(clean_rows), 2)
        self.assertEqual(clean_rows[0]["id"], "1")
        self.assertEqual(clean_rows[1]["id"], "2")

        quar_rows = list(csv.DictReader(io.StringIO(result.quarantine_csv)))
        self.assertEqual(len(quar_rows), 2)
        self.assertEqual(quar_rows[0]["_quarantine_line"], "4")
        self.assertIn("Duplicate record: identical to row 2", quar_rows[0]["_quarantine_reasons"])
        self.assertEqual(quar_rows[1]["_quarantine_line"], "5")
        self.assertIn("Duplicate record: identical to row 2", quar_rows[1]["_quarantine_reasons"])

    def test_multiple_reasons_in_single_quarantined_row(self):
        """A row with multiple issues lists all reasons separated by semicolons."""
        headers = ["id", "age", "status"]
        rows = [
            {"id": "1", "age": "-5", "status": ""},
        ]
        rules = {"age": ColumnRule(column="age", data_type="int", min_value=0)}

        result = split_clean_and_quarantine(headers, rows, rules=rules)
        self.assertEqual(result.quarantined_rows_count, 1)

        quar_rows = list(csv.DictReader(io.StringIO(result.quarantine_csv)))
        reasons = quar_rows[0]["_quarantine_reasons"]
        self.assertIn("Column 'status' has a missing or blank value", reasons)
        self.assertIn("is below minimum allowed", reasons)
        self.assertIn("; ", reasons)

    def test_custom_line_numbers(self):
        """Custom line numbers provided from parsed input are correctly reflected."""
        headers = ["name"]
        rows = [{"name": ""}]
        line_numbers = [42]

        result = split_clean_and_quarantine(headers, rows, line_numbers=line_numbers)
        quar_rows = list(csv.DictReader(io.StringIO(result.quarantine_csv)))
        self.assertEqual(quar_rows[0]["_quarantine_line"], "42")

    def test_formula_neutralization_enabled(self):
        """Formulas in cells are prepended with single-quote when neutralization is active."""
        headers = ["title", "calc"]
        rows = [
            {"title": "=cmd|' /C calc'!A0", "calc": "+100"},
            {"title": "@SUM(1,2)", "calc": "-50"},
            {"title": "\tTabbed", "calc": "\rReturn"},
        ]

        result = split_clean_and_quarantine(headers, rows, neutralize_formulas=True)
        self.assertEqual(result.clean_rows_count, 3)

        clean_reader = list(csv.DictReader(io.StringIO(result.clean_csv)))
        self.assertTrue(clean_reader[0]["title"].startswith("'="))
        self.assertTrue(clean_reader[0]["calc"].startswith("'+"))
        self.assertTrue(clean_reader[1]["title"].startswith("'@"))
        self.assertTrue(clean_reader[1]["calc"].startswith("'-"))
        self.assertTrue(clean_reader[2]["title"].startswith("'\t"))
        self.assertTrue(clean_reader[2]["calc"].startswith("'\r"))

    def test_formula_neutralization_disabled(self):
        """Formulas remain untouched when neutralize_formulas=False."""
        headers = ["calc"]
        rows = [{"calc": "=SUM(A1:B1)"}]

        result = split_clean_and_quarantine(headers, rows, neutralize_formulas=False)
        clean_reader = list(csv.DictReader(io.StringIO(result.clean_csv)))
        self.assertEqual(clean_reader[0]["calc"], "=SUM(A1:B1)")

    def test_empty_dataset_handling(self):
        """Empty rows list outputs clean and quarantine CSVs with headers only and 0 counts."""
        headers = ["col_a", "col_b"]
        rows = []

        result = split_clean_and_quarantine(headers, rows)
        self.assertEqual(result.total_rows, 0)
        self.assertEqual(result.clean_rows_count, 0)
        self.assertEqual(result.quarantined_rows_count, 0)

        clean_lines = result.clean_csv.strip().splitlines()
        self.assertEqual(len(clean_lines), 1)
        self.assertEqual(clean_lines[0], "col_a,col_b")

        quar_lines = result.quarantine_csv.strip().splitlines()
        self.assertEqual(len(quar_lines), 1)
        self.assertEqual(quar_lines[0], "col_a,col_b,_quarantine_line,_quarantine_reasons")

    def test_generate_remediation_exports_from_bytes(self):
        """End-to-end test of generate_remediation_exports helper with CSV bytes."""
        csv_data = b"name,age,city\nAlice,30,NYC\nBob,-10,SF\nAlice,30,NYC\nCharlie,,Chicago\n"
        rules = {"age": ColumnRule(column="age", data_type="int", min_value=0, max_value=120)}

        result = generate_remediation_exports(csv_data, rules=rules, neutralize_formulas=True)
        self.assertEqual(result.total_rows, 4)
        # Alice row 2 is clean
        # Bob row 3 is invalid age -> quarantine
        # Alice row 4 is duplicate -> quarantine
        # Charlie row 5 has missing age -> quarantine
        self.assertEqual(result.clean_rows_count, 1)
        self.assertEqual(result.quarantined_rows_count, 3)

    def test_generate_remediation_exports_empty_bytes(self):
        """Handles empty bytes gracefully without crashing."""
        result = generate_remediation_exports(b"", rules=None)
        self.assertEqual(result.total_rows, 0)
        self.assertEqual(result.clean_rows_count, 0)
        self.assertEqual(result.quarantined_rows_count, 0)


if __name__ == "__main__":
    unittest.main()
