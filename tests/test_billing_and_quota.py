from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app import create_app
from services.demo_store import DEMO_ACCOUNT
from services.llm_provider import LLMProvider, ProviderEndpoint


class _MockExtractCompletions:
    def create(self, **kwargs):
        payload = json.dumps(
            {
                "project_title": "Clinic Redesign",
                "confirmed": [
                    {
                        "topic": "Scope",
                        "summary": "4-page clinic website",
                        "quote": "4-page clinic website",
                        "is_deliverable": True,
                    }
                ],
                "unclear": [],
                "missing": [],
            }
        )
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=payload))]
        )


class _MockExtractClient:
    def __init__(self):
        self.chat = SimpleNamespace(completions=_MockExtractCompletions())


class TestBillingQuotaAndTestUpgrades(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_billing.db"
        self.provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: _MockExtractClient(),
        )
        self.app = create_app(
            {"TESTING": True, "DATABASE_URL": f"sqlite:///{self.db_path}"},
            llm_provider=self.provider,
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_starter_three_brief_cap_counts_done_briefs_and_blocks_fourth_until_upgrade(self):
        # Billing endpoints require authentication
        self.assertEqual(self.client.get("/api/billing/status").status_code, 401)
        self.assertEqual(
            self.client.post("/api/billing/create-order", json={"plan_tier": "pro"}).status_code,
            401,
        )

        # Sign in -> starts on Starter with 0/3 used
        login = self.client.post("/api/auth/login", json=DEMO_ACCOUNT).get_json()
        self.assertEqual(login["briefs"], [])
        self.assertEqual(login["billing"]["plan_tier"], "starter")
        self.assertEqual(login["billing"]["monthly_used"], 0)
        self.assertEqual(login["billing"]["monthly_limit"], 3)
        self.assertFalse(login["billing"]["quota_exceeded"])

        # Create 3 briefs; mark the 1st one as Done -> still counts toward Starter 3/3 cap!
        created_keys = []
        for idx in range(1, 4):
            r = self.client.post(
                "/api/workspace/briefs",
                json={
                    "project_title": f"Client Project {idx}",
                    "client_message": f"Need 4-page clinic website #{idx}.",
                    "brief_draft": f"CONFIRMED SCOPE\n• Project {idx}",
                },
            )
            self.assertEqual(r.status_code, 200)
            body = r.get_json()
            created_keys.append(body["brief"]["brief_key"])
            self.assertEqual(body["billing"]["monthly_used"], idx)

        done_resp = self.client.post(f"/api/workspace/briefs/{created_keys[0]}/complete")
        self.assertEqual(done_resp.status_code, 200)
        done_billing = done_resp.get_json()["billing"]
        self.assertEqual(done_billing["monthly_used"], 3)
        self.assertTrue(done_billing["quota_exceeded"])

        # Updating an existing brief on Starter at 3/3 is still permitted
        update_existing = self.client.post(
            "/api/workspace/briefs",
            json={
                "brief_key": created_keys[1],
                "project_title": "Client Project 2 (Updated)",
                "client_message": "Updated message",
                "brief_draft": "Updated draft",
            },
        )
        self.assertEqual(update_existing.status_code, 200)

        # Creating a 4th new brief is blocked with 402 QUOTA_EXCEEDED
        fourth_save = self.client.post(
            "/api/workspace/briefs",
            json={
                "project_title": "Blocked 4th Brief",
                "client_message": "Need a 4-page clinic website",
                "brief_draft": "Blocked",
            },
        )
        self.assertEqual(fourth_save.status_code, 402)
        self.assertEqual(fourth_save.get_json()["code"], "QUOTA_EXCEEDED")
        self.assertIn("Upgrade to Pro", fourth_save.get_json()["error"])

        # /api/extract for a new brief is also blocked at 3/3 before calling LLM
        fourth_extract = self.client.post(
            "/api/extract",
            json={"message": "Need a 4-page clinic website"},
        )
        self.assertEqual(fourth_extract.status_code, 402)
        self.assertEqual(fourth_extract.get_json()["code"], "QUOTA_EXCEEDED")

        # Simulated test-mode upgrade (no Razorpay keys set)
        with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "", "RAZORPAY_KEY_SECRET": ""}, clear=False):
            order_resp = self.client.post("/api/billing/create-order", json={"plan_tier": "pro"})
            self.assertEqual(order_resp.status_code, 200)
            order_data = order_resp.get_json()
            self.assertEqual(order_data["mode"], "simulated")
            self.assertEqual(order_data["amount"], 19900)
            self.assertTrue(order_data["order_id"].startswith("order_test_"))

            verify_resp = self.client.post(
                "/api/billing/verify",
                json={
                    "mode": "simulated",
                    "plan_tier": "pro",
                    "order_id": order_data["order_id"],
                },
            )
            self.assertEqual(verify_resp.status_code, 200)
            verified = verify_resp.get_json()
            self.assertTrue(verified["upgraded"])
            self.assertEqual(verified["billing"]["plan_tier"], "pro")
            self.assertIsNone(verified["billing"]["monthly_limit"])
            self.assertFalse(verified["billing"]["quota_exceeded"])

        # Verify plan persists in SQLite across page refreshes and allows 4th brief creation!
        refresh_html = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("plan-status-pill", refresh_html)
        self.assertIn('"plan_tier": "pro"', refresh_html)

        fourth_extract_ok = self.client.post(
            "/api/extract",
            json={"message": "Need a 4-page clinic website"},
        )
        self.assertEqual(fourth_extract_ok.status_code, 200)

        fourth_save_ok = self.client.post(
            "/api/workspace/briefs",
            json={
                "project_title": "Unlocked 4th Brief",
                "client_message": "Need a 4-page clinic website",
                "brief_draft": "CONFIRMED SCOPE\n• 4-page clinic website",
            },
        )
        self.assertEqual(fourth_save_ok.status_code, 200)
        self.assertEqual(len(fourth_save_ok.get_json()["briefs"]), 4)

        conn = sqlite3.connect(self.db_path)
        try:
            plan_row = conn.execute(
                "SELECT plan_tier FROM workspace_accounts"
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(plan_row[0], "pro")

    def test_razorpay_test_keys_order_and_hmac_signature_verification_to_studio(self):
        env = {
            "RAZORPAY_KEY_ID": "rzp_test_key123",
            "RAZORPAY_KEY_SECRET": "rzp_test_secret456",
        }
        with patch.dict(os.environ, env, clear=False):
            self.app.extensions["razorpay_order_creator"] = (
                lambda key_id, secret, amount, tier, receipt: {
                    "id": "order_rzp_mock_999",
                    "amount": amount,
                    "currency": "INR",
                }
            )
            self.client.post("/api/auth/login", json=DEMO_ACCOUNT)

            order_resp = self.client.post("/api/billing/create-order", json={"plan_tier": "studio"})
            self.assertEqual(order_resp.status_code, 200)
            order = order_resp.get_json()
            self.assertEqual(order["mode"], "razorpay")
            self.assertEqual(order["key_id"], "rzp_test_key123")
            self.assertEqual(order["order_id"], "order_rzp_mock_999")
            self.assertEqual(order["amount"], 49900)

            # Invalid signature rejected cleanly
            bad_verify = self.client.post(
                "/api/billing/verify",
                json={
                    "mode": "razorpay",
                    "plan_tier": "studio",
                    "razorpay_order_id": "order_rzp_mock_999",
                    "razorpay_payment_id": "pay_rzp_mock_777",
                    "razorpay_signature": "tampered_sig",
                },
            )
            self.assertEqual(bad_verify.status_code, 400)

            # Valid HMAC-SHA256 signature upgrades workspace to Studio in SQLite
            valid_sig = hmac.new(
                b"rzp_test_secret456",
                b"order_rzp_mock_999|pay_rzp_mock_777",
                hashlib.sha256,
            ).hexdigest()
            ok_verify = self.client.post(
                "/api/billing/verify",
                json={
                    "mode": "razorpay",
                    "plan_tier": "studio",
                    "razorpay_order_id": "order_rzp_mock_999",
                    "razorpay_payment_id": "pay_rzp_mock_777",
                    "razorpay_signature": valid_sig,
                },
            )
            self.assertEqual(ok_verify.status_code, 200)
            billing = ok_verify.get_json()["billing"]
            self.assertEqual(billing["plan_tier"], "studio")
            self.assertEqual(billing["plan_name"], "Studio")
            self.assertTrue(billing["razorpay_configured"])

            # Refresh preserves Studio tier
            ws_html = self.client.get("/").get_data(as_text=True)
            self.assertNotIn("plan-status-pill", ws_html)
            self.assertIn('"plan_tier": "studio"', ws_html)

    def test_judge_evaluation_mode_reset_to_starter_preserves_briefs_and_gates_features(self):
        self.assertEqual(
            self.client.post("/api/billing/reset-plan", json={"plan_tier": "starter"}).status_code,
            401,
        )
        self.client.post("/api/auth/login", json=DEMO_ACCOUNT)

        # Create 1 brief, upgrade to Studio, save studio branding
        saved = self.client.post(
            "/api/workspace/briefs",
            json={
                "project_title": "Judge Tier Evaluation Project",
                "client_message": "Need a 4-page clinic website.",
                "brief_draft": "CONFIRMED SCOPE\n• 4-page clinic website",
            },
        )
        self.assertEqual(saved.status_code, 200)
        brief_key = saved.get_json()["brief"]["brief_key"]

        order = self.client.post(
            "/api/billing/create-order", json={"plan_tier": "studio"}
        ).get_json()
        self.client.post(
            "/api/billing/verify",
            json={"mode": "simulated", "plan_tier": "studio", "order_id": order["order_id"]},
        )
        self.client.post(
            "/api/billing/company", json={"company_name": "Eval Studio"}
        )

        studio_html = self.client.get("/").get_data(as_text=True)
        self.assertIn("Judge Evaluation Mode", studio_html)
        self.assertIn('id="reset-starter-btn"', studio_html)
        self.assertEqual(
            self.client.get(f"/api/briefs/{brief_key}/export/pdf").status_code, 200
        )

        # Switch to Pro directly -> brief preserved, Studio templates hidden, Pro export stays open
        pro_res = self.client.post("/api/billing/reset-plan", json={"plan_tier": "pro"})
        self.assertEqual(pro_res.status_code, 200)
        self.assertEqual(pro_res.get_json()["billing"]["plan_tier"], "pro")
        self.assertFalse(self.client.get("/api/templates").get_json()["allowed"])
        self.assertEqual(
            self.client.get(f"/api/briefs/{brief_key}/export/whatsapp").status_code, 200
        )

        # Reset back to Starter -> brief stays intact in SQLite, Studio/Pro features gated (403), and persists across refresh
        reset_res = self.client.post("/api/billing/reset-plan", json={"plan_tier": "starter"})
        self.assertEqual(reset_res.status_code, 200)
        reset_data = reset_res.get_json()
        self.assertTrue(reset_data["reset"])
        self.assertEqual(reset_data["billing"]["plan_tier"], "starter")
        self.assertEqual(reset_data["billing"]["monthly_used"], 1)

        # Verify SQLite persisted 'starter' and kept the brief intact
        conn = sqlite3.connect(self.db_path)
        try:
            plan_tier = conn.execute("SELECT plan_tier FROM workspace_accounts").fetchone()[0]
            brief_cnt = conn.execute("SELECT COUNT(*) FROM workspace_briefs").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(plan_tier, "starter")
        self.assertEqual(brief_cnt, 1)

        # Exports & inline fork edits return 403 on Starter, and refresh renders hidden template block
        self.assertEqual(
            self.client.get(f"/api/briefs/{brief_key}/export/pdf").status_code, 403
        )
        self.assertEqual(
            self.client.put(f"/api/briefs/{brief_key}/forks", json={"forks": []}).status_code,
            403,
        )
        starter_html = self.client.get("/").get_data(as_text=True)
        self.assertIn('"plan_tier": "starter"', starter_html)
        self.assertFalse(self.client.get("/api/templates").get_json()["allowed"])


if __name__ == "__main__":
    unittest.main()
