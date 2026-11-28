"""Unit and integration tests for DataSentinel FastAPI REST Backend.
"""

import json
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

from api.main import app


class TestDataSentinelAPI(unittest.TestCase):
    """Test suite for DataSentinel REST API endpoints."""

    def setUp(self):
        self.client = TestClient(app)

    def test_health_check(self):
        """GET /api/v1/health returns 200 OK and expected engine metadata."""
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["engine"], "DataSentinel")
        self.assertEqual(data["version"], "1.0.0")

    def test_demo_endpoint(self):
        """GET /api/v1/demo audits sample.csv and returns structured scores and remediation."""
        response = self.client.get("/api/v1/demo")
        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Report checks
        self.assertIn("report", data)
        report = data["report"]
        self.assertEqual(report["file_path"], "sample.csv")
        self.assertEqual(report["total_rows"], 5)
        self.assertEqual(report["total_columns"], 3)
        self.assertEqual(report["scores"]["completeness"], 100.0)
        self.assertEqual(report["scores"]["validity"], 80.0)
        self.assertEqual(report["scores"]["uniqueness"], 80.0)
        self.assertEqual(report["scores"]["overall"], 87.0)

        # Profiles and suggested rules checks
        self.assertIn("profiles", data)
        self.assertIn("age", data["profiles"])
        self.assertIn("suggested_rules", data)

        # Remediation checks
        self.assertIn("remediation", data)
        remediation = data["remediation"]
        self.assertEqual(remediation["total_rows"], 5)
        self.assertEqual(remediation["clean_rows_count"], 3)
        self.assertEqual(remediation["quarantined_rows_count"], 2)
        self.assertIn("clean_csv", remediation)
        self.assertIn("quarantine_csv", remediation)

    def test_profile_endpoint_valid_csv(self):
        """POST /api/v1/profile extracts column profiles and rule recommendations."""
        csv_content = (
            "user_id,email,age,signup_date\n"
            "1,alice@example.com,25,2023-01-15\n"
            "2,bob@example.com,30,2023-02-20\n"
            "3,charlie@example.com,35,2023-03-25\n"
        )
        files = {"file": ("users.csv", csv_content.encode("utf-8"), "text/csv")}
        response = self.client.post("/api/v1/profile", files=files)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertIn("profiles", data)
        self.assertIn("suggested_rules", data)
        profiles = data["profiles"]
        self.assertEqual(profiles["age"]["inferred_type"], "int")
        self.assertEqual(profiles["email"]["semantic_pattern"], "email")
        self.assertEqual(profiles["signup_date"]["semantic_pattern"], "iso_date")

    def test_audit_unconstrained_validity_none(self):
        """POST /api/v1/audit without rules leaves validity as None and normalizes score."""
        csv_content = (
            "id,name,city\n"
            "1,Alice,NYC\n"
            "2,Bob,LA\n"
            "3,,SF\n"
        )
        files = {"file": ("dataset.csv", csv_content.encode("utf-8"), "text/csv")}
        response = self.client.post("/api/v1/audit", files=files)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        report = data["report"]
        self.assertIsNone(report["scores"]["validity"])
        self.assertEqual(report["missing_values_count"], 1)
        self.assertEqual(len(data["active_rules"]), 0)

    def test_audit_custom_rules_json_dict(self):
        """POST /api/v1/audit applies custom rules passed as a JSON dict."""
        csv_content = (
            "name,score\n"
            "Alice,95\n"
            "Bob,150\n"
        )
        rules_dict = {
            "score": {
                "column": "score",
                "data_type": "int",
                "min_value": 0,
                "max_value": 100,
            }
        }
        files = {"file": ("scores.csv", csv_content.encode("utf-8"), "text/csv")}
        data_payload = {"rules_json": json.dumps(rules_dict)}
        response = self.client.post("/api/v1/audit", files=files, data=data_payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        report = data["report"]
        self.assertEqual(report["invalid_values_count"], 1)
        self.assertIsNotNone(report["scores"]["validity"])
        self.assertIn("score", data["active_rules"])

    def test_audit_custom_rules_json_list(self):
        """POST /api/v1/audit applies custom rules passed as a JSON list."""
        csv_content = (
            "code,qty\n"
            "ABCDE,5\n"
            "TOOLONG,10\n"
        )
        rules_list = [
            {"column": "code", "data_type": "str", "max_length": 5},
            {"column": "qty", "data_type": "int", "min_value": 0},
        ]
        files = {"file": ("inventory.csv", csv_content.encode("utf-8"), "text/csv")}
        data_payload = {"rules_json": json.dumps(rules_list)}
        response = self.client.post("/api/v1/audit", files=files, data=data_payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        report = data["report"]
        self.assertEqual(report["invalid_values_count"], 1)
        self.assertIn("code", data["active_rules"])
        self.assertIn("qty", data["active_rules"])

    def test_audit_auto_rules_flag(self):
        """POST /api/v1/audit with auto_rules=True automatically applies inferred rules."""
        csv_content = (
            "val\n"
            "10\n"
            "20\n"
            "30\n"
            "40\n"
        )
        files = {"file": ("auto.csv", csv_content.encode("utf-8"), "text/csv")}
        data_payload = {"auto_rules": "true"}
        response = self.client.post("/api/v1/audit", files=files, data=data_payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertIn("val", data["active_rules"])
        self.assertEqual(data["active_rules"]["val"]["data_type"], "int")

    def test_audit_invalid_rules_json_syntax(self):
        """POST /api/v1/audit returns HTTP 400 when rules_json is malformed."""
        csv_content = "id,val\n1,10\n"
        files = {"file": ("data.csv", csv_content.encode("utf-8"), "text/csv")}
        data_payload = {"rules_json": "{invalid_json: 123"}
        response = self.client.post("/api/v1/audit", files=files, data=data_payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Invalid rules_json syntax", response.json()["detail"])

    def test_audit_invalid_rule_spec_bounds(self):
        """POST /api/v1/audit returns HTTP 400 when ColumnRule bounds are invalid."""
        csv_content = "code\nABC\n"
        # Contradictory length constraints: min_length > max_length
        rules_dict = {
            "code": {
                "column": "code",
                "data_type": "str",
                "min_length": 10,
                "max_length": 5,
            }
        }
        files = {"file": ("data.csv", csv_content.encode("utf-8"), "text/csv")}
        data_payload = {"rules_json": json.dumps(rules_dict)}
        response = self.client.post("/api/v1/audit", files=files, data=data_payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Invalid rule specification", response.json()["detail"])

    def test_remediate_endpoint(self):
        """POST /api/v1/remediate splits rows into clean and quarantined CSVs with formula escaping."""
        csv_content = (
            "title,score\n"
            "Clean Task,100\n"
            "=cmd|'calc'!A0,50\n"
            "Bad Task,invalid_num\n"
        )
        rules_dict = {
            "score": {
                "column": "score",
                "data_type": "int",
                "min_value": 0,
            }
        }
        files = {"file": ("tasks.csv", csv_content.encode("utf-8"), "text/csv")}
        data_payload = {
            "rules_json": json.dumps(rules_dict),
            "neutralize_formulas": "true",
        }
        response = self.client.post("/api/v1/remediate", files=files, data=data_payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["total_rows"], 3)
        self.assertEqual(data["clean_rows_count"], 2)
        self.assertEqual(data["quarantined_rows_count"], 1)

        # Check formula neutralization in clean CSV
        self.assertIn("'=cmd|'calc'!A0", data["clean_csv"])
        # Check quarantine CSV has reason
        self.assertIn("_quarantine_reasons", data["quarantine_csv"])

    def test_upload_non_csv_extension_rejected(self):
        """POST endpoints reject non-.csv filenames with HTTP 400."""
        files = {"file": ("notes.txt", b"a,b\n1,2\n", "text/plain")}
        response = self.client.post("/api/v1/audit", files=files)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "Only .csv files are supported.")

    def test_upload_size_limit_exceeded(self):
        """POST endpoints reject files exceeding MAX_UPLOAD_BYTES with HTTP 413."""
        with patch("api.main.MAX_UPLOAD_BYTES", 1024):
            oversized_bytes = b"x" * 2048
            files = {"file": ("huge.csv", oversized_bytes, "text/csv")}
            response = self.client.post("/api/v1/audit", files=files)
            self.assertEqual(response.status_code, 413)
            self.assertEqual(
                response.json()["detail"],
                "File too large. Maximum allowed size is 15 MB.",
            )

    def test_upload_invalid_utf8_binary(self):
        """POST endpoints reject non-UTF-8 binary .csv files with HTTP 400."""
        invalid_binary = b"\x80\x81\xff\xfe\x00\x01\x02"
        files = {"file": ("binary.csv", invalid_binary, "text/csv")}
        response = self.client.post("/api/v1/audit", files=files)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Invalid file encoding", response.json()["detail"])

    def test_cors_preflight_headers(self):
        """OPTIONS preflight requests from allowed dev origin return proper CORS headers."""
        headers = {
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        }
        response = self.client.options("/api/v1/audit", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("access-control-allow-origin"), "http://localhost:5173")


if __name__ == "__main__":
    unittest.main()
