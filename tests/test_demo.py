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
        self.assertIn("Create Account", html)
        self.assertIn('id="auth-tab-signin"', html)
        self.assertIn('id="auth-tab-register"', html)
        self.assertIn('id="login-form"', html)
        self.assertIn('id="login-email"', html)
        self.assertIn('id="login-password"', html)
        self.assertIn('id="login-confirm-password"', html)
        self.assertIn('id="login-submit-btn"', html)
        self.assertIn('id="autofill-demo-btn"', html)
        self.assertIn("Auto-fill Demo Credentials", html)
        self.assertIn('id="instant-demo-btn"', html)
        self.assertIn("Open Demo Workspace", html)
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

    def test_create_account_registers_isolated_workspace_and_persists_login(self):
        # Invalid email, short password, and mismatched confirm password -> 400
        bad_email = self.client.post(
            "/api/auth/register",
            json={"email": "not-an-email", "password": "Password123"},
        )
        self.assertEqual(bad_email.status_code, 400)

        short_pw = self.client.post(
            "/api/auth/register",
            json={"email": "alice@studio.in", "password": "123"},
        )
        self.assertEqual(short_pw.status_code, 400)

        mismatch = self.client.post(
            "/api/auth/register",
            json={
                "email": "alice@studio.in",
                "password": "Password123",
                "confirm_password": "Password456",
            },
        )
        self.assertEqual(mismatch.status_code, 400)

        # Duplicate demo email -> 409
        dup_demo = self.client.post(
            "/api/auth/register",
            json={"email": "DEMO@briefready.in", "password": "Password123"},
        )
        self.assertEqual(dup_demo.status_code, 409)

        # Valid registration -> 201, isolated Starter workspace (0/3), no plaintext password stored
        reg = self.client.post(
            "/api/auth/register",
            json={
                "email": "  Alice@Studio.IN ",
                "password": "SecretPass123",
                "confirm_password": "SecretPass123",
            },
        )
        self.assertEqual(reg.status_code, 201)
        reg_data = reg.get_json()
        self.assertTrue(reg_data["authenticated"])
        self.assertEqual(reg_data["email"], "alice@studio.in")
        self.assertTrue(reg_data["workspace_token"].startswith("ws_"))
        self.assertNotEqual(reg_data["workspace_token"], DEMO_WORKSPACE_TOKEN)
        self.assertEqual(reg_data["billing"]["plan_tier"], "starter")
        self.assertEqual(reg_data["billing"]["monthly_used"], 0)
        self.assertEqual(reg_data["billing"]["monthly_limit"], 3)
        self.assertEqual(reg_data["billing"]["company_name"], "")

        # Duplicate registered email -> 409
        dup_user = self.client.post(
            "/api/auth/register",
            json={"email": "alice@studio.in", "password": "AnotherPassword123"},
        )
        self.assertEqual(dup_user.status_code, 409)

        # Password stored as salted hash, never plaintext
        conn = sqlite3.connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT email, password_hash, workspace_token FROM auth_users WHERE email = ?",
                ("alice@studio.in",),
            ).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(row)
        self.assertNotEqual(row[1], "SecretPass123")
        self.assertIn(":", row[1])

        # Authenticated GET / loads new user's workspace
        ws_resp = self.client.get("/")
        self.assertEqual(ws_resp.status_code, 200)
        match = re.search(
            r'<script id="demo-bootstrap-data" type="application/json">(.*?)</script>',
            ws_resp.get_data(as_text=True),
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        bootstrap = json.loads(match.group(1))
        self.assertTrue(bootstrap["active"])
        self.assertEqual(bootstrap["user_email"], "alice@studio.in")
        self.assertEqual(bootstrap["workspace_token"], reg_data["workspace_token"])

        # Save a brief and upgrade Alice to Pro
        save_res = self.client.post(
            "/api/workspace/briefs",
            json={
                "project_title": "Alice Studio Brief",
                "client_message": "Need a brand site.",
                "brief_draft": "CONFIRMED SCOPE\n• Brand site",
            },
        )
        self.assertEqual(save_res.status_code, 200)
        self.client.post("/api/billing/reset-plan", json={"plan_tier": "pro"})

        # Sign out, reject wrong password, then sign back in cleanly
        self.client.post("/api/auth/logout")
        bad_login = self.client.post(
            "/api/auth/login",
            json={"email": "alice@studio.in", "password": "WrongPassword"},
        )
        self.assertEqual(bad_login.status_code, 401)

        ok_login = self.client.post(
            "/api/auth/login",
            json={"email": "ALICE@studio.in", "password": "SecretPass123"},
        )
        self.assertEqual(ok_login.status_code, 200)
        ok_data = ok_login.get_json()
        self.assertEqual(len(ok_data["briefs"]), 1)
        self.assertEqual(ok_data["briefs"][0]["project_title"], "Alice Studio Brief")
        self.assertEqual(ok_data["billing"]["plan_tier"], "pro")

        # Switch to demo account in a clean client -> completely isolated (0 briefs, Starter 0/3)
        demo_client = self.app.test_client()
        demo_login = demo_client.post("/api/auth/login", json=DEMO_ACCOUNT).get_json()
        self.assertEqual(demo_login["workspace_token"], DEMO_WORKSPACE_TOKEN)
        self.assertEqual(demo_login["briefs"], [])
        self.assertEqual(demo_login["billing"]["plan_tier"], "starter")
        self.assertEqual(demo_login["billing"]["monthly_used"], 0)

    def test_profile_updates_and_password_change_flow(self):
        # Profile and change-password routes require authentication
        self.assertEqual(self.client.get("/api/profile").status_code, 401)
        self.assertEqual(
            self.client.put("/api/profile", json={"display_name": "Nope"}).status_code, 401
        )
        self.assertEqual(
            self.client.post("/api/auth/change-password", json={}).status_code, 401
        )

        # Demo account: Profile renders cleanly, display_name updates, company_name gated on Starter, password change -> 403
        self.client.post("/api/auth/login", json=DEMO_ACCOUNT)
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('id="profile-btn"', html)
        self.assertIn('id="profile-modal"', html)
        self.assertNotIn(DEMO_ACCOUNT["email"], html.split('<script id="demo-bootstrap-data"')[0])

        demo_profile = self.client.get("/api/profile").get_json()
        self.assertEqual(demo_profile["email"], DEMO_ACCOUNT["email"])
        self.assertTrue(demo_profile["is_demo"])
        self.assertEqual(demo_profile["plan_tier"], "starter")

        upd_demo = self.client.put(
            "/api/profile", json={"display_name": "Judge Evaluator"}
        )
        self.assertEqual(upd_demo.status_code, 200)
        self.assertEqual(upd_demo.get_json()["profile"]["display_name"], "Judge Evaluator")

        gated_company = self.client.put(
            "/api/profile", json={"company_name": "Not Studio Yet"}
        )
        self.assertEqual(gated_company.status_code, 403)

        demo_pw = self.client.post(
            "/api/auth/change-password",
            json={
                "current_password": DEMO_ACCOUNT["password"],
                "new_password": "NewDemoPassword123",
                "confirm_password": "NewDemoPassword123",
            },
        )
        self.assertEqual(demo_pw.status_code, 403)
        self.assertIn("shared demo account", demo_pw.get_json()["error"])

        # Newly registered user: update display_name, Studio company_name, and change password
        user_client = self.app.test_client()
        user_client.post(
            "/api/auth/register",
            json={
                "email": "rohan@craftstudio.in",
                "password": "OldPassword123",
                "confirm_password": "OldPassword123",
            },
        )
        user_prof = user_client.get("/api/profile").get_json()
        self.assertFalse(user_prof["is_demo"])
        self.assertEqual(user_prof["email"], "rohan@craftstudio.in")

        user_client.post("/api/billing/reset-plan", json={"plan_tier": "studio"})
        saved_prof = user_client.put(
            "/api/profile",
            json={"display_name": "Rohan Kulkarni", "company_name": "Craft Studio Pune"},
        )
        self.assertEqual(saved_prof.status_code, 200)
        prof_body = saved_prof.get_json()
        self.assertEqual(prof_body["profile"]["display_name"], "Rohan Kulkarni")
        self.assertEqual(prof_body["profile"]["company_name"], "Craft Studio Pune")
        self.assertEqual(prof_body["billing"]["company_name"], "Craft Studio Pune")

        # Validation failures on change-password -> 400
        wrong_cur = user_client.post(
            "/api/auth/change-password",
            json={
                "current_password": "WrongPassword",
                "new_password": "NewPassword456",
                "confirm_password": "NewPassword456",
            },
        )
        self.assertEqual(wrong_cur.status_code, 400)

        mismatch_new = user_client.post(
            "/api/auth/change-password",
            json={
                "current_password": "OldPassword123",
                "new_password": "NewPassword456",
                "confirm_password": "Mismatch789",
            },
        )
        self.assertEqual(mismatch_new.status_code, 400)

        # Successful password change -> old password rejected, new password signs in cleanly
        ok_pw = user_client.post(
            "/api/auth/change-password",
            json={
                "current_password": "OldPassword123",
                "new_password": "NewPassword456",
                "confirm_password": "NewPassword456",
            },
        )
        self.assertEqual(ok_pw.status_code, 200)

        user_client.post("/api/auth/logout")
        self.assertEqual(
            user_client.post(
                "/api/auth/login",
                json={"email": "rohan@craftstudio.in", "password": "OldPassword123"},
            ).status_code,
            401,
        )
        relogin = user_client.post(
            "/api/auth/login",
            json={"email": "rohan@craftstudio.in", "password": "NewPassword456"},
        )
        self.assertEqual(relogin.status_code, 200)
        persisted = user_client.get("/api/profile").get_json()
        self.assertEqual(persisted["display_name"], "Rohan Kulkarni")
        self.assertEqual(persisted["company_name"], "Craft Studio Pune")


if __name__ == "__main__":
    unittest.main()
