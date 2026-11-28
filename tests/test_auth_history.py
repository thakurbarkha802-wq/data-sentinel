"""Tests for JWT authentication, SQLite persistence, and per-user audit history."""

import os
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from api.database import (
    Base,
    configure_database,
    engine,
    init_db,
    normalize_database_url,
    resolve_database_url,
)
from api.main import app


class TestAuthAndHistory(unittest.TestCase):
    """Isolated SQLite test suite for auth and audit history endpoints."""

    @classmethod
    def setUpClass(cls):
        cls._tmp_dir = tempfile.TemporaryDirectory()
        cls._db_path = os.path.join(cls._tmp_dir.name, "test_datasentinel.db")
        cls._db_url = f"sqlite:///{cls._db_path}"
        configure_database(cls._db_url)
        init_db()
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        if engine is not None:
            engine.dispose()
        configure_database()
        cls._tmp_dir.cleanup()

    def _register(self, full_name: str, email: str, password: str = "secret123"):
        return self.client.post(
            "/api/v1/auth/register",
            json={"full_name": full_name, "email": email, "password": password},
        )

    def test_01_register_and_duplicate_rejection(self):
        """POST /api/v1/auth/register creates a user and rejects duplicate emails with 400."""
        resp = self._register("Alice Tester", "alice@example.com", "strongpass1")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["token_type"], "bearer")
        self.assertEqual(data["user"]["email"], "alice@example.com")
        self.assertEqual(data["user"]["full_name"], "Alice Tester")

        # Duplicate email (case-insensitive)
        dup_resp = self._register("Alice Two", "ALICE@example.com", "strongpass1")
        self.assertEqual(dup_resp.status_code, 400)
        self.assertIn("already exists", dup_resp.json()["detail"])

    def test_02_login_and_me_endpoints(self):
        """POST /api/v1/auth/login validates credentials and /me returns current user."""
        self._register("Bob User", "bob@example.com", "mypassword")

        # Valid login
        login_resp = self.client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "mypassword"},
        )
        self.assertEqual(login_resp.status_code, 200)
        token = login_resp.json()["access_token"]

        # /me with valid token
        me_resp = self.client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(me_resp.status_code, 200)
        self.assertEqual(me_resp.json()["email"], "bob@example.com")

        # Invalid password -> 401
        bad_resp = self.client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "wrongpassword"},
        )
        self.assertEqual(bad_resp.status_code, 401)

        # /me without token -> 401
        unauth_resp = self.client.get("/api/v1/auth/me")
        self.assertEqual(unauth_resp.status_code, 401)

    def test_03_authenticated_audit_saves_history_and_isolation(self):
        """Authenticated /audit saves history; users can only access/delete their own audits."""
        user_a_resp = self._register("User A", "usera@example.com", "pass1234")
        user_b_resp = self._register("User B", "userb@example.com", "pass1234")
        token_a = user_a_resp.json()["access_token"]
        token_b = user_b_resp.json()["access_token"]

        csv_bytes = b"id,age,city\n1,25,NYC\n2,30,LA\n3,,SF\n"
        files = {"file": ("customers.csv", csv_bytes, "text/csv")}

        # Anonymous audit still works and returns history_id=None
        anon_resp = self.client.post("/api/v1/audit", files=files, data={"auto_rules": "true"})
        self.assertEqual(anon_resp.status_code, 200)
        self.assertIsNone(anon_resp.json().get("history_id"))

        # Authenticated audit saves to history
        auth_resp = self.client.post(
            "/api/v1/audit",
            files={"file": ("customers.csv", csv_bytes, "text/csv")},
            data={"auto_rules": "true"},
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertEqual(auth_resp.status_code, 200)
        history_id = auth_resp.json().get("history_id")
        self.assertIsNotNone(history_id)

        # User A sees it in GET /api/v1/history
        hist_a = self.client.get(
            "/api/v1/history",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertEqual(hist_a.status_code, 200)
        items_a = hist_a.json()
        self.assertEqual(len(items_a), 1)
        self.assertEqual(items_a[0]["id"], history_id)
        self.assertEqual(items_a[0]["filename"], "customers.csv")
        self.assertNotIn("report_json", items_a[0])

        # User B does not see User A's audit
        hist_b = self.client.get(
            "/api/v1/history",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        self.assertEqual(hist_b.status_code, 200)
        self.assertEqual(len(hist_b.json()), 0)

        # User B cannot open or delete User A's audit (404)
        detail_b = self.client.get(
            f"/api/v1/history/{history_id}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        self.assertEqual(detail_b.status_code, 404)

        del_b = self.client.delete(
            f"/api/v1/history/{history_id}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        self.assertEqual(del_b.status_code, 404)

        # User A can open detail
        detail_a = self.client.get(
            f"/api/v1/history/{history_id}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertEqual(detail_a.status_code, 200)
        detail_data = detail_a.json()
        self.assertEqual(detail_data["report"]["total_rows"], 3)
        self.assertIn("age", detail_data["profiles"])

        # User A can delete
        del_a = self.client.delete(
            f"/api/v1/history/{history_id}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertEqual(del_a.status_code, 200)

        # Verify deleted
        hist_a_after = self.client.get(
            "/api/v1/history",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertEqual(len(hist_a_after.json()), 0)

    def test_04_postgres_url_normalization_and_ddl_compilation(self):
        """DATABASE_URL normalizes postgres:// and postgresql:// -> postgresql+psycopg:// and compiles DDL."""
        neon_legacy_url = "postgres://user:pass@ep-cool.neon.tech/datasentinel?sslmode=require"
        neon_pg_url = "postgresql://user:pass@ep-cool.neon.tech/datasentinel?sslmode=require"
        expected_url = "postgresql+psycopg://user:pass@ep-cool.neon.tech/datasentinel?sslmode=require"

        self.assertEqual(normalize_database_url(neon_legacy_url), expected_url)
        self.assertEqual(normalize_database_url(neon_pg_url), expected_url)

        with patch.dict(os.environ, {"DATABASE_URL": neon_legacy_url}, clear=False):
            self.assertEqual(resolve_database_url(), expected_url)

        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(resolve_database_url(), "sqlite:///./datasentinel.db")

        # Verify SQLAlchemy loads the psycopg v3 dialect cleanly without ModuleNotFoundError
        from api.database import _create_engine
        pg_engine = _create_engine(expected_url)
        self.assertEqual(pg_engine.dialect.driver, "psycopg")
        pg_engine.dispose()

        # Verify SQLAlchemy DDL compiles cleanly for PostgreSQL (SERIAL + TIMESTAMP + FK)
        pg_dialect = postgresql.dialect()
        for table in Base.metadata.sorted_tables:
            ddl = str(CreateTable(table).compile(dialect=pg_dialect))
            self.assertIn("SERIAL", ddl.upper())

    def test_05_email_validation_and_normalization(self):
        """Auth endpoints strictly reject malformed emails and normalize valid emails."""
        invalid_emails = [
            "not-an-email",
            "@example.com",
            "user@",
            "user@domain",
            "user@.com",
            "user@domain.",
            "user@domain.c",
            "user name@example.com",
            "user@exa mple.com",
            "user@@example.com",
            "user..name@example.com",
        ]
        for bad_email in invalid_emails:
            reg_resp = self._register("Test User", bad_email, "password123")
            self.assertEqual(reg_resp.status_code, 400, msg=f"Expected 400 for {bad_email!r}")
            self.assertEqual(reg_resp.json()["detail"], "Please enter a valid email address.")

            login_resp = self.client.post(
                "/api/v1/auth/login",
                json={"email": bad_email, "password": "password123"},
            )
            self.assertEqual(login_resp.status_code, 400, msg=f"Expected 400 for {bad_email!r}")
            self.assertEqual(login_resp.json()["detail"], "Please enter a valid email address.")

        # Valid email with surrounding whitespace & mixed case is normalized
        reg_ok = self._register("Jane Doe", "  Jane.Doe+dev@Example.CO.UK  ", "password123")
        self.assertEqual(reg_ok.status_code, 200)
        self.assertEqual(reg_ok.json()["user"]["email"], "jane.doe+dev@example.co.uk")

        login_ok = self.client.post(
            "/api/v1/auth/login",
            json={"email": "JANE.DOE+DEV@example.co.uk ", "password": "password123"},
        )
        self.assertEqual(login_ok.status_code, 200)
        self.assertEqual(login_ok.json()["user"]["email"], "jane.doe+dev@example.co.uk")


if __name__ == "__main__":
    unittest.main()
