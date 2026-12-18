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

    def test_template_id_end_to_end_routing_gating_and_cache_isolation(self):
        from services.decision_slots import TEMPLATE_PROFILES
        from services.fork_engine import ForkEngine
        from services.scope_cache import (
            compute_extract_cache_key,
            compute_forks_cache_key,
        )

        # Cache keys isolate distinct template_ids for identical message inputs
        k_default = compute_extract_cache_key("Need custom project in 2 weeks", model_signature="m")
        k_design = compute_extract_cache_key(
            "Need custom project in 2 weeks", model_signature="m", template_id="design_branding"
        )
        k_consult = compute_extract_cache_key(
            "Need custom project in 2 weeks", model_signature="m", template_id="consulting"
        )
        self.assertEqual(len({k_default, k_design, k_consult}), 3)

        fk_web = compute_forks_cache_key(
            "Scope text",
            confirmed=[],
            unclear=[],
            missing=[],
            hourly_rate=1000.0,
            template_id="web_app",
        )
        fk_custom = compute_forks_cache_key(
            "Scope text",
            confirmed=[],
            unclear=[],
            missing=[],
            hourly_rate=1000.0,
            template_id="custom_orders",
        )
        self.assertNotEqual(fk_web, fk_custom)

        # Deterministic fork fallback applies template-aware labels and product_order pinning
        engine = ForkEngine(top_n=3)
        custom_forks = engine.analyze_deterministic_fallback(
            sanitized_text="Need a custom gift hamper delivered next Saturday.",
            hourly_rate=800.0,
            template_id="custom_orders",
        )
        self.assertEqual(custom_forks.domain, "product_order")

        consult_forks = engine.analyze_deterministic_fallback(
            sanitized_text="Need GTM advisory sprint over 3 weeks.",
            hourly_rate=2000.0,
            template_id="consulting",
        )
        consult_slots = {f.slot: f.slot_label for f in consult_forks.forks}
        for slot_name, expected_label in TEMPLATE_PROFILES["consulting"]["slot_labels"].items():
            if slot_name in consult_slots:
                self.assertEqual(consult_slots[slot_name], expected_label)

        # Extractor injects template-specific guidance for design_branding
        from services.extractor import QuoteLockedExtractor
        from services.input_guard import InputGuard
        from services.quote_gate import QuoteGate
        from types import SimpleNamespace

        captured_messages = []

        class _CapturingExtractClient:
            def __init__(self):
                self.chat = SimpleNamespace(
                    completions=SimpleNamespace(create=self._create)
                )

            def _create(self, **kwargs):
                captured_messages.append(kwargs["messages"])
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(
                                content=json.dumps(
                                    {
                                        "project_title": "Brand Identity Refresh",
                                        "confirmed": [
                                            {
                                                "topic": "Logo & Palette",
                                                "summary": "Need logo redesign and color system",
                                                "quote": "Need logo redesign and color system",
                                                "is_deliverable": True,
                                            }
                                        ],
                                        "unclear": [],
                                        "missing": [],
                                    }
                                )
                            )
                        )
                    ]
                )

        capturing_provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: _CapturingExtractClient(),
        )
        extractor = QuoteLockedExtractor(
            provider=capturing_provider,
            input_guard=InputGuard(),
            quote_gate=QuoteGate(),
        )
        ext_res = extractor.extract(
            "Need logo redesign and color system in 2 weeks.",
            template_id="design_branding",
        )
        self.assertEqual(
            ext_res.gate_result.extraction.project_title, "Brand Identity Refresh"
        )
        self.assertIn(
            TEMPLATE_PROFILES["design_branding"]["extractor_hint"],
            captured_messages[0][0]["content"],
        )

        # /api/forks enforces Studio gating for template_id
        self._login()
        starter_forks_resp = self.client.post(
            "/api/forks",
            json={
                "sanitized_text": "Need custom project delivered next week.",
                "confirmed": [],
                "unclear": [],
                "missing": [],
                "hourly_rate": 1000,
                "template_id": "custom_orders",
            },
        )
        self.assertEqual(starter_forks_resp.status_code, 200)
        starter_data = starter_forks_resp.get_json()
        self.assertIsNone(starter_data.get("template_id"))
        self.assertEqual(starter_data["domain"], "digital_web")

        self._upgrade("studio")
        studio_forks_resp = self.client.post(
            "/api/forks",
            json={
                "sanitized_text": "Need custom project delivered next week.",
                "confirmed": [],
                "unclear": [],
                "missing": [],
                "hourly_rate": 800,
                "template_id": "custom_orders",
            },
        )
        self.assertEqual(studio_forks_resp.status_code, 200)
        studio_data = studio_forks_resp.get_json()
        self.assertEqual(studio_data["template_id"], "custom_orders")
        self.assertEqual(studio_data["domain"], "product_order")


if __name__ == "__main__":
    unittest.main()
