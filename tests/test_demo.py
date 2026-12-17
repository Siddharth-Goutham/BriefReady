from __future__ import annotations

import json
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app
from services.demo_store import (
    DEMO_ACCOUNT,
    DEMO_WORKSPACE_TOKEN,
)
from services.llm_provider import LLMProvider, ProviderEndpoint


class TestDedicatedLoginAndFreshWorkspace(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_demo.db"
        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "", "", ""),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: None,
        )
        self.app = create_app(
            {"TESTING": True, "DATABASE_URL": f"sqlite:///{self.db_path}"},
            llm_provider=provider,
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_unauthenticated_root_redirects_to_dedicated_login_page(self):
        root_resp = self.client.get("/")
        self.assertEqual(root_resp.status_code, 302)
        self.assertTrue(root_resp.headers["Location"].endswith("/login"))

        login_resp = self.client.get("/login")
        self.assertEqual(login_resp.status_code, 200)
        html = login_resp.get_data(as_text=True)

        self.assertIn("Sign In", html)
        self.assertIn('id="login-form"', html)
        self.assertIn('id="login-email"', html)
        self.assertIn('id="login-password"', html)
        self.assertIn('id="login-submit-btn"', html)
        self.assertIn('id="autofill-demo-btn"', html)
        self.assertIn("Auto-fill Demo Credentials", html)
        self.assertIn("Demo Account", html)
        self.assertIn(DEMO_ACCOUNT["email"], html)
        self.assertIn(DEMO_ACCOUNT["password"], html)
        self.assertIn("login.js", html)

    def test_invalid_credentials_rejected_cleanly(self):
        missing = self.client.post("/api/auth/login", json={"email": "", "password": ""})
        self.assertEqual(missing.status_code, 400)
        self.assertIn("error", missing.get_json())

        wrong = self.client.post(
            "/api/auth/login",
            json={"email": DEMO_ACCOUNT["email"], "password": "WrongPassword999"},
        )
        self.assertEqual(wrong.status_code, 401)
        self.assertIn("Invalid email or password", wrong.get_json()["error"])

        # Still unauthenticated after failed attempt
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_login_starts_fresh_with_zero_briefs_and_keeps_public_share_open(self):
        # Sign in with demo credentials -> starts completely empty (0 pre-seeded briefs)
        resp1 = self.client.post("/api/auth/login", json=DEMO_ACCOUNT)
        self.assertEqual(resp1.status_code, 200)
        data1 = resp1.get_json()
        self.assertTrue(data1["authenticated"])
        self.assertEqual(data1["workspace_token"], DEMO_WORKSPACE_TOKEN)
        self.assertEqual(data1["redirect_url"], "/")
        self.assertEqual(data1["briefs"], [])
        self.assertEqual(data1["billing"]["plan_tier"], "starter")
        self.assertEqual(data1["billing"]["monthly_used"], 0)
        self.assertEqual(data1["billing"]["monthly_limit"], 3)

        # Repeated login calls also keep 0 rows in workspace_briefs
        resp_repeat = self.client.post("/api/auth/login", json=DEMO_ACCOUNT)
        self.assertEqual(resp_repeat.status_code, 200)
        self.assertEqual(resp_repeat.get_json()["briefs"], [])

        conn = sqlite3.connect(self.db_path)
        try:
            wb_count = conn.execute("SELECT COUNT(*) FROM workspace_briefs").fetchone()[0]
            acc_count = conn.execute("SELECT COUNT(*) FROM workspace_accounts").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(wb_count, 0)
        self.assertEqual(acc_count, 1)

        # Authenticated GET / renders clean workspace with Starter 0/3 status and Pricing modal
        ws_resp = self.client.get("/")
        self.assertEqual(ws_resp.status_code, 200)
        ws_html = ws_resp.get_data(as_text=True)
        self.assertIn('id="sign-out-btn"', ws_html)
        self.assertIn('id="pricing-btn"', ws_html)
        self.assertNotIn("plan-status-pill", ws_html)
        self.assertIn('id="pricing-modal"', ws_html)

        match = re.search(
            r'<script id="demo-bootstrap-data" type="application/json">(.*?)</script>',
            ws_html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        bootstrap = json.loads(match.group(1))
        self.assertTrue(bootstrap["active"])
        self.assertEqual(bootstrap["briefs"], [])
        self.assertEqual(bootstrap["billing"]["plan_tier"], "starter")
        self.assertEqual(bootstrap["billing"]["monthly_used"], 0)

        # Authenticated GET /login redirects to /
        already_in = self.client.get("/login")
        self.assertEqual(already_in.status_code, 302)
        self.assertTrue(already_in.headers["Location"].endswith("/"))

        # Fresh unauthenticated "incognito" client can create/open/lock /share/<slug> without login
        share_resp = self.client.post(
            "/api/share",
            json={
                "project_title": "Public Incognito Test Brief",
                "brief_draft": "CONFIRMED SCOPE\n• Launch site",
            },
        )
        self.assertEqual(share_resp.status_code, 200)
        slug = share_resp.get_json()["slug"]

        incognito_client = self.app.test_client()
        share_page = incognito_client.get(f"/share/{slug}")
        self.assertEqual(share_page.status_code, 200)
        self.assertIn("Confirm &amp; Lock Choices", share_page.get_data(as_text=True))

        # Sign Out clears session and redirects / back to /login
        logout_resp = self.client.post("/api/auth/logout")
        self.assertEqual(logout_resp.status_code, 200)
        self.assertFalse(logout_resp.get_json()["authenticated"])
        self.assertEqual(logout_resp.get_json()["redirect_url"], "/login")

        after_logout = self.client.get("/")
        self.assertEqual(after_logout.status_code, 302)
        self.assertTrue(after_logout.headers["Location"].endswith("/login"))


if __name__ == "__main__":
    unittest.main()
