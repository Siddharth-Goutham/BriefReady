from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from app import create_app
from services.demo_store import DEMO_ACCOUNT
from services.llm_provider import LLMProvider, ProviderEndpoint
from tests.test_exports import _extract_pdf_text_chunks, _sample_extraction, _sample_forks


class TestPhase3TemplatesForkEditorAndStudioBranding(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_phase3.db"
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

    def _login(self):
        res = self.client.post("/api/auth/login", json=DEMO_ACCOUNT)
        self.assertEqual(res.status_code, 200)
        return res.get_json()

    def _upgrade(self, tier: str):
        order = self.client.post(
            "/api/billing/create-order", json={"plan_tier": tier}
        ).get_json()
        verify = self.client.post(
            "/api/billing/verify",
            json={
                "mode": "simulated",
                "plan_tier": tier,
                "order_id": order["order_id"],
            },
        )
        self.assertEqual(verify.status_code, 200)
        return verify.get_json()["billing"]

    def _create_sample_brief(self) -> dict:
        res = self.client.post(
            "/api/workspace/briefs",
            json={
                "project_title": "Bengaluru Clinic Web Refresh",
                "client_message": "Need a 4-page clinic website in 3 weeks.",
                "brief_draft": "CONFIRMED SCOPE\n• 4-page clinic website",
                "extraction_payload": _sample_extraction(),
                "fork_analysis": _sample_forks(),
                "hourly_rate": 1000,
                "domain": "digital_web",
            },
        )
        self.assertEqual(res.status_code, 200)
        return res.get_json()["brief"]

    def test_domain_templates_ui_and_studio_gating(self):
        self.assertEqual(self.client.get("/api/templates").status_code, 401)
        self._login()

        html = self.client.get("/").get_data(as_text=True)
        for label in (
            "Web / App Development",
            "Design / Branding",
            "Custom Orders / Events",
            "Consulting",
            'id="add-fork-btn"',
            'id="studio-company-input"',
            'id="save-company-btn"',
        ):
            self.assertIn(label, html)
        self.assertNotIn("🔒", html)
        # Hidden on Starter plan (both Domain Template block and Studio Brand header control)
        row_match_starter = re.search(r'<div[^>]*id="template-selector-row"[^>]*>', html, re.DOTALL)
        self.assertIsNotNone(row_match_starter)
        self.assertIn("hidden", row_match_starter.group(0))
        brand_match_starter = re.search(r'<div[^>]*id="studio-brand-wrap"[^>]*>', html, re.DOTALL)
        self.assertIsNotNone(brand_match_starter)
        self.assertIn("hidden", brand_match_starter.group(0))
        self.assertNotIn('id="studio-branding-box"', html)

        # Starter -> templates listed, allowed=False
        starter_tmpl = self.client.get("/api/templates").get_json()
        self.assertFalse(starter_tmpl["allowed"])
        self.assertEqual(len(starter_tmpl["templates"]), 4)
        self.assertTrue(all(t.get("helper_text") for t in starter_tmpl["templates"]))

        # Pro -> still locked & hidden in UI
        self._upgrade("pro")
        pro_tmpl = self.client.get("/api/templates").get_json()
        self.assertFalse(pro_tmpl["allowed"])
        pro_html = self.client.get("/").get_data(as_text=True)
        row_match_pro = re.search(r'<div[^>]*id="template-selector-row"[^>]*>', pro_html, re.DOTALL)
        self.assertIsNotNone(row_match_pro)
        self.assertIn("hidden", row_match_pro.group(0))
        brand_match_pro = re.search(r'<div[^>]*id="studio-brand-wrap"[^>]*>', pro_html, re.DOTALL)
        self.assertIsNotNone(brand_match_pro)
        self.assertIn("hidden", brand_match_pro.group(0))

        # Studio -> unlocked & visible in UI
        self._upgrade("studio")
        studio_tmpl = self.client.get("/api/templates").get_json()
        self.assertTrue(studio_tmpl["allowed"])
        ids = {t["id"] for t in studio_tmpl["templates"]}
        self.assertEqual(
            ids, {"web_app", "design_branding", "custom_orders", "consulting"}
        )
        studio_html = self.client.get("/").get_data(as_text=True)
        row_match_studio = re.search(r'<div[^>]*id="template-selector-row"[^>]*>', studio_html, re.DOTALL)
        self.assertIsNotNone(row_match_studio)
        self.assertNotIn("hidden", row_match_studio.group(0))
        brand_match_studio = re.search(r'<div[^>]*id="studio-brand-wrap"[^>]*>', studio_html, re.DOTALL)
        self.assertIsNotNone(brand_match_studio)
        self.assertNotIn("hidden", brand_match_studio.group(0))

    def test_inline_fork_editor_gating_persistence_share_and_exports(self):
        self.assertEqual(
            self.client.put(
                "/api/briefs/missing/forks", json={"forks": []}
            ).status_code,
            401,
        )
        self._login()
        brief = self._create_sample_brief()
        brief_key = brief["brief_key"]

        # Create share link first (brief becomes 'sent') so we verify share sync too
        share_res = self.client.post(
            "/api/share",
            json={
                "brief_key": brief_key,
                "project_title": brief["project_title"],
                "summary_text": brief["client_message"],
                "confirmed": _sample_extraction()["extraction"]["confirmed"],
                "forks": brief["fork_analysis"]["forks"],
                "hourly_rate": 1000,
                "domain": "digital_web",
                "brief_draft": brief["brief_draft"],
            },
        )
        self.assertEqual(share_res.status_code, 200)
        slug = share_res.get_json()["slug"]

        # Starter cannot edit forks inline -> 403
        starter_put = self.client.put(
            f"/api/briefs/{brief_key}/forks",
            json={"forks": [], "hourly_rate": 1000},
        )
        self.assertEqual(starter_put.status_code, 403)
        self.assertIn("Pro", starter_put.get_json()["error"])

        # Upgrade to Pro -> inline edit, add fork, delete original fork
        self._upgrade("pro")
        edited_forks = [
            {
                "slot": "custom_payment_flow",
                "title": "Razorpay & UPI Checkout",
                "included": True,
                "option_a": {
                    "label": "Static UPI QR Code",
                    "description": "Zero gateway setup, manual confirmation",
                    "hours": 2,
                },
                "option_b": {
                    "label": "Automated Razorpay Checkout",
                    "description": "Instant webhook receipts and GST invoice PDF",
                    "hours": 6,
                },
            }
        ]
        put_res = self.client.put(
            f"/api/briefs/{brief_key}/forks",
            json={"forks": edited_forks, "hourly_rate": 1500, "domain": "digital_web"},
        )
        self.assertEqual(put_res.status_code, 200)
        updated_brief = put_res.get_json()["brief"]
        saved_forks = updated_brief["fork_analysis"]["forks"]
        self.assertEqual(len(saved_forks), 1)
        self.assertEqual(saved_forks[0]["title"], "Razorpay & UPI Checkout")
        self.assertEqual(saved_forks[0]["option_a"]["cost"], 3000.0)
        self.assertEqual(saved_forks[0]["option_b"]["cost"], 9000.0)
        self.assertEqual(saved_forks[0]["cost_swing"], 6000.0)

        # Persists across fresh GET & reflects on /share/<slug>
        fetched = self.client.get(f"/api/workspace/briefs/{brief_key}").get_json()["brief"]
        self.assertEqual(
            fetched["fork_analysis"]["forks"][0]["option_b"]["description"],
            "Instant webhook receipts and GST invoice PDF",
        )
        share_html = self.client.get(f"/share/{slug}").get_data(as_text=True)
        match = re.search(
            r'<script id="share-bootstrap-data" type="application/json">(.*?)</script>',
            share_html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        share_payload = json.loads(match.group(1))
        self.assertEqual(share_payload["forks"][0]["title"], "Razorpay & UPI Checkout")
        self.assertEqual(share_payload["forks"][0]["slot_label"], "Razorpay & UPI Checkout")
        self.assertEqual(
            share_payload["forks"][0]["option_b"]["description"],
            "Instant webhook receipts and GST invoice PDF",
        )

        # Reflects in Pro WhatsApp Summary & PDF export with standard BriefReady header
        wa_data = self.client.get(f"/api/briefs/{brief_key}/export/whatsapp").get_json()
        self.assertTrue(wa_data["summary"].startswith("*BriefReady — Scope Summary*"))
        self.assertIn("Razorpay & UPI Checkout", wa_data["summary"])
        self.assertIn("Instant webhook receipts and GST invoice PDF", wa_data["summary"])

        pdf_res = self.client.get(f"/api/briefs/{brief_key}/export/pdf")
        self.assertEqual(pdf_res.status_code, 200)
        pdf_text = _extract_pdf_text_chunks(pdf_res.get_data())
        self.assertIn("BRIEFREADY  |  CLIENT SCOPE AGREEMENT", pdf_text)
        self.assertIn("Razorpay & UPI Checkout", pdf_text)
        self.assertIn("Automated Razorpay Checkout", pdf_text)

        # Marking brief as Done freezes inline fork editing & share modifications -> 409
        done_res = self.client.post(f"/api/briefs/{brief_key}/complete")
        self.assertEqual(done_res.status_code, 200)
        frozen_put = self.client.put(
            f"/api/briefs/{brief_key}/forks",
            json={"forks": [], "hourly_rate": 1500},
        )
        self.assertEqual(frozen_put.status_code, 409)
        frozen_share = self.client.post(
            "/api/share",
            json={
                "brief_key": brief_key,
                "slug": slug,
                "project_title": brief["project_title"],
                "brief_draft": brief["brief_draft"],
            },
        )
        self.assertEqual(frozen_share.status_code, 409)

    def test_studio_company_name_branding_in_pdf_and_whatsapp_exports(self):
        self.assertEqual(
            self.client.post("/api/billing/company", json={"company_name": "Test"}).status_code,
            401,
        )
        self._login()
        brief = self._create_sample_brief()
        brief_key = brief["brief_key"]

        # Starter & Pro blocked from saving studio company branding -> 403
        self.assertEqual(
            self.client.post("/api/billing/company", json={"company_name": "Acme"}).status_code,
            403,
        )
        self._upgrade("pro")
        self.assertEqual(
            self.client.post("/api/billing/company", json={"company_name": "Acme"}).status_code,
            403,
        )

        # Upgrade to Studio -> save company name & confirm persistence across status check
        self._upgrade("studio")
        save_res = self.client.post(
            "/api/billing/company",
            json={"company_name": "PixelCraft Studio Bengaluru"},
        )
        self.assertEqual(save_res.status_code, 200)
        self.assertEqual(
            save_res.get_json()["company_name"], "PixelCraft Studio Bengaluru"
        )

        status_res = self.client.get("/api/billing/status").get_json()
        self.assertEqual(status_res["company_name"], "PixelCraft Studio Bengaluru")

        # Studio WhatsApp export prepends custom company name cleanly
        wa_data = self.client.get(f"/api/briefs/{brief_key}/export/whatsapp").get_json()
        self.assertTrue(
            wa_data["summary"].startswith("*PixelCraft Studio Bengaluru — Project Scope*")
        )

        # Studio PDF export uses custom company name in header/issuer instead of generic BriefReady
        pdf_res = self.client.get(f"/api/briefs/{brief_key}/export/pdf")
        self.assertEqual(pdf_res.status_code, 200)
        pdf_text = _extract_pdf_text_chunks(pdf_res.get_data())
        self.assertIn("PixelCraft Studio Bengaluru  |  CLIENT SCOPE AGREEMENT", pdf_text)
        self.assertIn("Issued by PixelCraft Studio Bengaluru", pdf_text)
        self.assertNotIn("BRIEFREADY  |  CLIENT SCOPE AGREEMENT", pdf_text)


if __name__ == "__main__":
    unittest.main()
