from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import create_app
from services.demo_store import DEMO_ACCOUNT
from services.llm_provider import LLMProvider, ProviderEndpoint


def _sample_fork() -> dict:
    return {
        "rank": 1,
        "slot": "booking_scheduling",
        "slot_label": "Booking & Scheduling",
        "decision_question": "Callback form or live booking calendar?",
        "matched_source": "unclear",
        "matched_topic": "Booking",
        "option_a": {
            "option": "request_callback",
            "label": "Preferred IST callback slot",
            "hours": 3.0,
            "cost": 3000.0,
            "builders": ["lean", "typical"],
        },
        "option_b": {
            "option": "live_calendar",
            "label": "Live calendar & slot booking",
            "hours": 12.0,
            "cost": 12000.0,
            "builders": ["thorough"],
        },
        "hours_swing": 9.0,
        "cost_swing": 9000.0,
        "included": True,
    }


class TestWorkspaceDrawerAndLifecycle(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_drawer.db"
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

    def test_workspace_api_requires_session_and_drawer_renders_when_signed_in(self):
        unauth = self.client.get("/api/workspace/briefs")
        self.assertEqual(unauth.status_code, 401)
        unauth_post = self.client.post("/api/workspace/briefs", json={"project_title": "Test"})
        self.assertEqual(unauth_post.status_code, 401)

        login = self.client.post("/api/auth/login", json=DEMO_ACCOUNT)
        self.assertEqual(login.status_code, 200)

        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('id="workspace-drawer-btn"', html)
        self.assertIn('id="workspace-drawer"', html)
        self.assertIn('id="workspace-drawer-backdrop"', html)
        self.assertIn('id="new-client-brief-btn"', html)
        self.assertIn("+ New Client Brief", html)
        self.assertIn("Manage Clients", html)
        self.assertIn('id="manage-clients-list"', html)
        self.assertIn('id="drawer-cancel-btn"', html)
        self.assertIn('id="mark-done-btn"', html)
        self.assertNotIn("active-brief-status-pill", html)
        self.assertIn('id="confirm-done-modal"', html)
        self.assertIn("Are you sure you want to mark this brief as done?", html)
        self.assertIn("Yes, Mark as Done", html)
        self.assertIn('id="sign-out-btn"', html)
        # No email pill in header
        self.assertNotIn("topbar-user-tag", html)
        self.assertNotIn(DEMO_ACCOUNT["email"], html.split('<script id="demo-bootstrap-data"')[0])
        # Verify Phase 1C Pricing modal & button are present while header stays minimal
        self.assertIn('id="pricing-btn"', html)
        self.assertNotIn("plan-status-pill", html)
        self.assertIn('id="pricing-modal"', html)

        with self.client.get("/static/js/app.js") as js_resp:
            self.assertEqual(js_resp.status_code, 200)
            js_text = js_resp.get_data(as_text=True)
        self.assertNotIn("client-drawer-share-pill", js_text)
        self.assertNotIn('"Client Link"', js_text)
        self.assertIn('`${title} (${validItems.length})`', js_text)
        self.assertIn('renderSection("Missing", missing, "missing")', js_text)
        self.assertNotIn("`${renderedConfirmed} Confirmed`", js_text)
        self.assertNotIn("`${renderedUnclear} Unclear`", js_text)
        self.assertNotIn("`${renderedMissing} Missing`", js_text)

    def test_creating_switching_sharing_and_locking_brief_updates_sqlite_status(self):
        self.client.post("/api/auth/login", json=DEMO_ACCOUNT)

        # Create a brand-new Draft brief (starts at 0 -> 1 total)
        create_resp = self.client.post(
            "/api/workspace/briefs",
            json={
                "project_title": "Indiranagar Yoga Studio Site",
                "client_message": "Need a 4-page yoga studio site with class schedule in IST.",
                "brief_draft": "CONFIRMED SCOPE\n• 4-page yoga studio site",
                "hourly_rate": 1000,
                "domain": "digital_web",
                "fork_analysis": {
                    "domain": "digital_web",
                    "hourly_rate": 1000.0,
                    "forks": [_sample_fork()],
                },
            },
        )
        self.assertEqual(create_resp.status_code, 200)
        created_data = create_resp.get_json()
        brief = created_data["brief"]
        brief_key = brief["brief_key"]
        self.assertEqual(brief["status"], "draft")
        self.assertEqual(brief["pricing_summary"]["mode"], "range")
        self.assertEqual(brief["pricing_summary"]["min_cost"], 3000.0)
        self.assertEqual(brief["pricing_summary"]["max_cost"], 12000.0)
        self.assertEqual(len(created_data["briefs"]), 1)
        self.assertEqual(created_data["billing"]["monthly_used"], 1)

        # Creating a /share/<slug> link transitions the brief in SQLite from Draft -> Sent to Client
        share_resp = self.client.post(
            "/api/share",
            json={
                "brief_key": brief_key,
                "project_title": "Indiranagar Yoga Studio Site",
                "summary_text": "Need a 4-page yoga studio site with class schedule in IST.",
                "forks": [_sample_fork()],
                "hourly_rate": 1000,
                "domain": "digital_web",
                "brief_draft": "CONFIRMED SCOPE\n• 4-page yoga studio site",
            },
        )
        self.assertEqual(share_resp.status_code, 200)
        share_data = share_resp.get_json()
        slug = share_data["slug"]
        self.assertEqual(share_data["brief"]["status"], "sent")
        self.assertEqual(share_data["brief"]["share_slug"], slug)

        # Verify SQLite row directly reflects 'sent'
        conn = sqlite3.connect(self.db_path)
        try:
            row_status = conn.execute(
                "SELECT status, share_slug FROM workspace_briefs WHERE brief_key = ?",
                (brief_key,),
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(row_status[0], "sent")
        self.assertEqual(row_status[1], slug)

        # Public incognito client opens and locks /share/<slug> -> SQLite status transitions to 'locked'
        incognito = self.app.test_client()
        lock_resp = incognito.post(
            f"/api/share/{slug}/lock",
            json={"choices": {"booking_scheduling": "option_b"}, "client_note": "Live calendar please"},
        )
        self.assertEqual(lock_resp.status_code, 200)

        # Refresh workspace briefs list: brief is now Client Locked with exact ₹12,000 / 12h summary
        list_resp = self.client.get("/api/workspace/briefs")
        self.assertEqual(list_resp.status_code, 200)
        all_briefs = list_resp.get_json()["briefs"]
        self.assertEqual(len(all_briefs), 1)
        updated = next(b for b in all_briefs if b["brief_key"] == brief_key)
        self.assertEqual(updated["status"], "locked")
        self.assertEqual(updated["pricing_summary"]["mode"], "locked")
        self.assertEqual(updated["pricing_summary"]["min_hours"], 12.0)
        self.assertEqual(updated["pricing_summary"]["min_cost"], 12000.0)
        self.assertEqual(updated["share_data"]["locked_choices"], {"booking_scheduling": "option_b"})

        # Verify SQLite status column was updated to 'locked'
        conn = sqlite3.connect(self.db_path)
        try:
            locked_col = conn.execute(
                "SELECT status FROM workspace_briefs WHERE brief_key = ?",
                (brief_key,),
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(locked_col, "locked")

        # Mark as Done via backend completion route -> persists 'done' in SQLite across refreshes
        unauth_done = incognito.post(f"/api/workspace/briefs/{brief_key}/complete")
        self.assertEqual(unauth_done.status_code, 401)

        done_resp = self.client.post(f"/api/workspace/briefs/{brief_key}/complete")
        self.assertEqual(done_resp.status_code, 200)
        done_data = done_resp.get_json()
        self.assertEqual(done_data["brief"]["status"], "done")
        self.assertEqual(done_data["brief"]["pricing_summary"]["min_cost"], 12000.0)

        # Repeated complete call or alias route /api/briefs/<key>/complete is idempotent
        done_alias = self.client.post(f"/api/briefs/{brief_key}/complete")
        self.assertEqual(done_alias.status_code, 200)
        self.assertEqual(done_alias.get_json()["brief"]["status"], "done")

        # Refreshing /api/workspace/briefs and GET / keeps status='done' and still counts toward monthly usage (1)
        refreshed_list = self.client.get("/api/workspace/briefs").get_json()
        self.assertEqual(len(refreshed_list["briefs"]), 1)
        self.assertEqual(refreshed_list["billing"]["monthly_used"], 1)
        refreshed_brief = next(b for b in refreshed_list["briefs"] if b["brief_key"] == brief_key)
        self.assertEqual(refreshed_brief["status"], "done")

        # Reopening single brief endpoint keeps status='done'
        reopened = self.client.get(f"/api/workspace/briefs/{brief_key}").get_json()["brief"]
        self.assertEqual(reopened["status"], "done")

        conn = sqlite3.connect(self.db_path)
        try:
            done_col = conn.execute(
                "SELECT status FROM workspace_briefs WHERE brief_key = ?",
                (brief_key,),
            ).fetchone()[0]
            total_rows = conn.execute("SELECT COUNT(*) FROM workspace_briefs").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(done_col, "done")
        self.assertEqual(total_rows, 1)


if __name__ == "__main__":
    unittest.main()
