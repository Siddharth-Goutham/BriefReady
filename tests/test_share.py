from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app import create_app
from services.llm_provider import LLMProvider, ProviderEndpoint


def _sample_forks() -> list[dict]:
    return [
        {
            "rank": 1,
            "slot": "admin_editing",
            "slot_label": "Dietary & Add-On Options",
            "decision_question": "Do you want 12 cupcakes or the eggless 500g cake?",
            "matched_source": "unclear",
            "matched_topic": "Cupcakes & Eggless",
            "option_a": {
                "option": "static_code",
                "label": "Standard recipe (no add-ons)",
                "hours": 0.5,
                "cost": 500.0,
                "builders": ["lean"],
            },
            "option_b": {
                "option": "custom_dashboard",
                "label": "Cupcakes + eggless/gluten-free add-ons",
                "hours": 4.5,
                "cost": 4500.0,
                "builders": ["thorough"],
            },
            "hours_swing": 4.0,
            "cost_swing": 4000.0,
            "included": True,
        },
        {
            "rank": 2,
            "slot": "ordering_payment",
            "slot_label": "Order & Payment Flow",
            "decision_question": "How would you like to confirm payment?",
            "matched_source": "missing",
            "matched_topic": "Payment",
            "option_a": {
                "option": "enquiry_form",
                "label": "WhatsApp + 50% UPI advance",
                "hours": 1.0,
                "cost": 1000.0,
                "builders": ["lean", "typical"],
            },
            "option_b": {
                "option": "full_checkout",
                "label": "Full online checkout & UPI/card",
                "hours": 4.0,
                "cost": 4000.0,
                "builders": ["thorough"],
            },
            "hours_swing": 3.0,
            "cost_swing": 3000.0,
            "included": True,
        },
        {
            "rank": 3,
            "slot": "booking_scheduling",
            "slot_label": "Pickup & Delivery (IST)",
            "decision_question": "Excluded by freelancer",
            "matched_source": "missing",
            "matched_topic": "Delivery",
            "option_a": {
                "option": "none",
                "label": "Bakery counter pickup only",
                "hours": 0.0,
                "cost": 0.0,
                "builders": ["lean"],
            },
            "option_b": {
                "option": "live_calendar",
                "label": "Chilled van delivery & venue setup",
                "hours": 3.0,
                "cost": 3000.0,
                "builders": ["thorough"],
            },
            "hours_swing": 3.0,
            "cost_swing": 3000.0,
            "included": False,
        },
    ]


class TestShareLinksAndClientTapFlow(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self.tmpdir.name) / "test_share.db"
        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "", "", ""),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: None,
        )
        self.app = create_app(
            {"TESTING": True, "DATABASE_URL": f"sqlite:///{db_path}"},
            llm_provider=provider,
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_freelancer_ui_includes_share_button_and_previews_script(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("share-client-link-btn", html)
        self.assertIn("Share Client Link", html)
        self.assertNotIn("client-lock-banner", html)
        self.assertNotIn("forks-totals", html)
        self.assertIn("fork_previews.js", html)

    def test_create_share_link_tap_lock_and_sync_status(self):
        bad = self.client.post("/api/share", json={"project_title": "Empty"})
        self.assertEqual(bad.status_code, 400)

        create_resp = self.client.post(
            "/api/share",
            json={
                "project_title": "Aarav 30th Birthday Cake",
                "summary_text": "2 kg two-tier vanilla sponge with mango filling.",
                "domain": "product_order",
                "hourly_rate": 1000,
                "confirmed": [
                    {
                        "topic": "Cake Base",
                        "summary": "2 kg two-tier vanilla sponge",
                        "quote": "2 kg two-tier vanilla sponge",
                        "quote_verified": True,
                    }
                ],
                "forks": _sample_forks(),
                "brief_draft": "CONFIRMED SCOPE\n• Cake Base: 2 kg two-tier vanilla sponge",
            },
        )
        self.assertEqual(create_resp.status_code, 200)
        created = create_resp.get_json()
        slug = created["slug"]
        self.assertTrue(slug.startswith("aarav-30th-birthday-"))
        self.assertEqual(created["share_path"], f"/share/{slug}")
        # Excluded fork (included=False) is filtered out from the client decision page
        self.assertEqual(len(created["forks"]), 2)

        # Open /share/<slug> without login
        page_resp = self.client.get(f"/share/{slug}")
        self.assertEqual(page_resp.status_code, 200)
        page_html = page_resp.get_data(as_text=True)
        self.assertIn("Aarav 30th Birthday Cake", page_html)
        self.assertIn("Confirm &amp; Lock Choices", page_html)
        self.assertIn("fork_previews.js", page_html)
        self.assertIn("share.js", page_html)

        # Unknown slug returns 404 cleanly
        missing_resp = self.client.get("/share/does-not-exist-123")
        self.assertEqual(missing_resp.status_code, 404)

        # Invalid option value rejected
        bad_lock = self.client.post(
            f"/api/share/{slug}/lock",
            json={"choices": {"admin_editing": "option_c"}},
        )
        self.assertEqual(bad_lock.status_code, 400)

        # Client picks Option B for Dietary & Add-Ons (4.5h) and Option A for Payment (1.0h) -> 5.5h / ₹5,500
        lock_resp = self.client.post(
            f"/api/share/{slug}/lock",
            json={
                "choices": {
                    "admin_editing": "option_b",
                    "ordering_payment": "option_a",
                },
                "client_note": "Please deliver by 5:30 PM IST",
            },
        )
        self.assertEqual(lock_resp.status_code, 200)
        locked = lock_resp.get_json()
        self.assertIsNotNone(locked["locked_at"])
        self.assertEqual(locked["locked_choices"], {"admin_editing": "option_b", "ordering_payment": "option_a"})
        self.assertEqual(locked["locked_total_hours"], 5.5)
        self.assertEqual(locked["locked_total_cost"], 5500.0)
        self.assertEqual(locked["client_note"], "Please deliver by 5:30 PM IST")

        # Sync endpoint returns locked choices for freelancer workspace refresh
        sync_resp = self.client.get(f"/api/share/{slug}")
        self.assertEqual(sync_resp.status_code, 200)
        synced = sync_resp.get_json()
        self.assertEqual(synced["locked_choices"]["admin_editing"], "option_b")
        self.assertEqual(synced["locked_total_cost"], 5500.0)

        # Re-opening /share/<slug> shows Locked state
        locked_html = self.client.get(f"/share/{slug}").get_data(as_text=True)
        self.assertIn("Choices Locked", locked_html)
        self.assertIn("Confirmed &amp; Locked", locked_html)

        # Re-sharing/updating an already-locked slug is blocked cleanly (409 Conflict)
        reshare_resp = self.client.post(
            "/api/share",
            json={
                "slug": slug,
                "project_title": "Attempted Overwrite",
                "forks": _sample_forks(),
            },
        )
        self.assertEqual(reshare_resp.status_code, 409)
        reshare_data = reshare_resp.get_json()
        self.assertIn("already locked", reshare_data["error"].lower())
        self.assertEqual(reshare_data["share"]["locked_total_cost"], 5500.0)


if __name__ == "__main__":
    unittest.main()
