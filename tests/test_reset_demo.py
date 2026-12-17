from __future__ import annotations

import os
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import create_app
from reset_demo import reset_demo_target, resolve_reset_targets
from services.demo_store import DEMO_ACCOUNT
from services.llm_provider import LLMProvider, ProviderEndpoint
from tests.test_exports import _sample_extraction, _sample_forks


class TestDemoReset(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_reset.db"
        self.db_url = f"sqlite:///{self.db_path}"
        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "", "", ""),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: None,
        )
        self.app = create_app(
            {"TESTING": True, "DATABASE_URL": self.db_url},
            llm_provider=provider,
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_reset_demo_target_clears_briefs_shares_cache_and_resets_to_starter(self):
        # Log in, upgrade to Studio, save company name, create a brief, share, and cache entry
        login_res = self.client.post("/api/auth/login", json=DEMO_ACCOUNT)
        self.assertEqual(login_res.status_code, 200)

        order = self.client.post(
            "/api/billing/create-order", json={"plan_tier": "studio"}
        ).get_json()
        self.client.post(
            "/api/billing/verify",
            json={"mode": "simulated", "plan_tier": "studio", "order_id": order["order_id"]},
        )
        self.client.post(
            "/api/billing/company", json={"company_name": "ShuGo Studio"}
        )

        saved = self.client.post(
            "/api/workspace/briefs",
            json={
                "project_title": "Test Studio Brief",
                "client_message": "Need a site.",
                "brief_draft": "CONFIRMED SCOPE\n• 4-page site",
                "extraction_payload": _sample_extraction(),
                "fork_analysis": _sample_forks(),
                "hourly_rate": 1500,
                "domain": "digital_web",
            },
        )
        self.assertEqual(saved.status_code, 200)
        brief_key = saved.get_json()["brief"]["brief_key"]

        share_res = self.client.post(
            "/api/share",
            json={
                "brief_key": brief_key,
                "project_title": "Test Studio Brief",
                "summary_text": "Need a site.",
                "confirmed": _sample_extraction()["extraction"]["confirmed"],
                "forks": _sample_forks()["forks"],
                "hourly_rate": 1500,
                "domain": "digital_web",
                "brief_draft": "CONFIRMED SCOPE",
            },
        )
        self.assertEqual(share_res.status_code, 200)
        slug = share_res.get_json()["slug"]

        scope_cache = self.app.extensions["scope_cache"]
        scope_cache.set_extraction("k1", {"ok": True})
        scope_cache.set_forks("k2", {"ok": True})

        # Perform full reset
        summary = reset_demo_target(str(self.db_path))
        self.assertEqual(summary["plan_tier"], "starter")
        self.assertEqual(summary["monthly_used"], 0)
        self.assertEqual(summary["monthly_limit"], 3)
        self.assertEqual(summary["company_name"], "")
        self.assertEqual(summary["brief_count"], 0)

        # Verify raw SQLite tables are empty (except starter workspace_accounts) and schema intact
        conn = sqlite3.connect(str(self.db_path))
        for table in ("workspace_briefs", "shared_briefs", "extraction_cache", "forks_cache"):
            cnt = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            self.assertEqual(cnt, 0, f"Expected 0 rows in {table}")
        acc_rows = conn.execute(
            "SELECT plan_tier, company_name, razorpay_order_id, razorpay_payment_id, upgraded_at FROM workspace_accounts"
        ).fetchall()
        conn.close()
        self.assertEqual(len(acc_rows), 1)
        self.assertEqual(acc_rows[0], ("starter", None, None, None, None))

        # Old /share/<slug> is gone
        self.assertEqual(self.client.get(f"/share/{slug}").status_code, 404)

        # Re-create fresh app against same reset DB and sign in -> 0 briefs, starter 0/3, Domain Template hidden
        fresh_client = create_app({"TESTING": True, "DATABASE_URL": self.db_url}).test_client()
        fresh_login = fresh_client.post("/api/auth/login", json=DEMO_ACCOUNT).get_json()
        self.assertEqual(fresh_login["briefs"], [])
        self.assertEqual(fresh_login["billing"]["plan_tier"], "starter")
        self.assertEqual(fresh_login["billing"]["monthly_used"], 0)
        self.assertEqual(fresh_login["billing"]["company_name"], "")

        html = fresh_client.get("/").get_data(as_text=True)
        row_match = re.search(r'<div[^>]*id="template-selector-row"[^>]*>', html, re.DOTALL)
        self.assertIsNotNone(row_match)
        self.assertIn("hidden", row_match.group(0))

    def test_briefready_db_path_resolution_for_reset_and_app(self):
        custom_db = Path(self.tmpdir.name) / "volume_data" / "briefready.db"
        with patch.dict(
            os.environ,
            {"DATABASE_URL": "", "BRIEFREADY_DB_PATH": str(custom_db)},
            clear=False,
        ):
            targets = resolve_reset_targets()
            self.assertIn(str(custom_db), targets)
            app = create_app()
            client = app.test_client()
            client.post("/api/auth/login", json=DEMO_ACCOUNT)
            client.post(
                "/api/billing/reset-plan", json={"plan_tier": "studio"}
            )
            client.post(
                "/api/billing/company", json={"company_name": "Volume Studio"}
            )

            summary = reset_demo_target(str(custom_db))
            self.assertEqual(summary["plan_tier"], "starter")
            self.assertEqual(summary["company_name"], "")
            self.assertEqual(summary["brief_count"], 0)


if __name__ == "__main__":
    unittest.main()
