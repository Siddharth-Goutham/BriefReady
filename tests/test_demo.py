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
    DEMO_LOCKED_SLUG,
    DEMO_SENT_SLUG,
    DEMO_WORKSPACE_TOKEN,
)
from services.llm_provider import LLMProvider, ProviderEndpoint
from services.quote_gate import QuoteGate
from services.schemas import ExtractionResult, ForkAnalysisResult


class TestDedicatedLoginAndDemoWorkspace(unittest.TestCase):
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

    def test_login_seeds_idempotently_renders_clean_workspace_and_signs_out(self):
        # Sign in with demo credentials -> seeds 3 sample briefs (Draft, Sent, Client Locked)
        resp1 = self.client.post("/api/auth/login", json=DEMO_ACCOUNT)
        self.assertEqual(resp1.status_code, 200)
        data1 = resp1.get_json()
        self.assertTrue(data1["authenticated"])
        self.assertEqual(data1["workspace_token"], DEMO_WORKSPACE_TOKEN)
        self.assertEqual(data1["redirect_url"], "/")
        self.assertEqual(len(data1["briefs"]), 3)
        self.assertEqual([b["status"] for b in data1["briefs"]], ["draft", "sent", "locked"])

        # Validate every seeded extraction & fork payload against Pydantic + QuoteGate
        gate = QuoteGate()
        for brief in data1["briefs"]:
            ext = ExtractionResult.model_validate(brief["extraction_payload"]["extraction"])
            gate_res = gate.verify(ext, brief["extraction_payload"]["sanitized_text"])
            self.assertEqual(gate_res.downgraded_count, 0)
            self.assertEqual(gate_res.rejected_count, 0)
            ForkAnalysisResult.model_validate(
                {
                    **brief["fork_analysis"],
                    "builders": {
                        "lean": {
                            "ordering_payment": "none",
                            "user_accounts": "none",
                            "admin_editing": "static_code",
                            "page_count": "one_pager",
                            "booking_scheduling": "none",
                            "content_owner": "client_supplied",
                            "languages": "single_language",
                            "hosting_domain": "client_managed",
                            "revisions": "one_round",
                            "acceptance_criteria": "visual_signoff",
                        }
                    },
                    "builder_totals": {"lean": {"hours": 10.0, "cost": 10000.0}},
                }
            )

        # Repeated login calls must never duplicate rows in SQLite
        for _ in range(3):
            resp_repeat = self.client.post("/api/auth/login", json=DEMO_ACCOUNT)
            self.assertEqual(resp_repeat.status_code, 200)
            self.assertEqual(len(resp_repeat.get_json()["briefs"]), 3)

        conn = sqlite3.connect(self.db_path)
        try:
            wb_count = conn.execute("SELECT COUNT(*) FROM workspace_briefs").fetchone()[0]
            share_count = conn.execute("SELECT COUNT(*) FROM shared_briefs").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(wb_count, 3)
        self.assertEqual(share_count, 2)

        # Authenticated GET / renders clean workspace (no inline DEMO ACCOUNT banner or Workspace Briefs switcher, has Sign Out)
        ws_resp = self.client.get("/")
        self.assertEqual(ws_resp.status_code, 200)
        ws_html = ws_resp.get_data(as_text=True)
        self.assertNotIn("demo-account-bar", ws_html)
        self.assertNotIn("demo-workspace-bar", ws_html)
        self.assertNotIn("demo-briefs-list", ws_html)
        self.assertNotIn("Workspace Briefs", ws_html)
        self.assertNotIn(DEMO_ACCOUNT["password"], ws_html)
        self.assertIn('id="sign-out-btn"', ws_html)
        self.assertIn("Sign Out", ws_html)

        match = re.search(
            r'<script id="demo-bootstrap-data" type="application/json">(.*?)</script>',
            ws_html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        bootstrap = json.loads(match.group(1))
        self.assertTrue(bootstrap["active"])
        self.assertEqual(len(bootstrap["briefs"]), 3)

        # Authenticated GET /login redirects to /
        already_in = self.client.get("/login")
        self.assertEqual(already_in.status_code, 302)
        self.assertTrue(already_in.headers["Location"].endswith("/"))

        # Fresh unauthenticated "incognito" client can still open, tap, and lock /share/<slug>
        incognito_client = self.app.test_client()
        sent_page = incognito_client.get(f"/share/{DEMO_SENT_SLUG}")
        self.assertEqual(sent_page.status_code, 200)
        self.assertIn("Confirm &amp; Lock Choices", sent_page.get_data(as_text=True))

        locked_page = incognito_client.get(f"/share/{DEMO_LOCKED_SLUG}")
        self.assertEqual(locked_page.status_code, 200)
        self.assertIn("Confirmed &amp; Locked", locked_page.get_data(as_text=True))

        lock_resp = incognito_client.post(
            f"/api/share/{DEMO_SENT_SLUG}/lock",
            json={"choices": {"user_accounts": "option_a", "admin_editing": "option_b"}},
        )
        self.assertEqual(lock_resp.status_code, 200)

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
