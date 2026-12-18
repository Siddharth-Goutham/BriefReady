from __future__ import annotations

import tempfile
import unittest
import zlib
from pathlib import Path

from app import create_app
from services.demo_store import DEMO_ACCOUNT
from services.llm_provider import LLMProvider, ProviderEndpoint


def _sample_extraction() -> dict:
    sanitized = (
        "Need a 4-page clinic website live in 3 weeks. "
        "Maybe add live booking later if budget stays under ₹35,000."
    )
    return {
        "project_title": "Koramangala Dental Clinic",
        "brief_markdown": "CONFIRMED SCOPE\n• 4-page clinic website",
        "sanitized_text": sanitized,
        "extraction": {
            "project_title": "Koramangala Dental Clinic",
            "confirmed": [
                {
                    "topic": "Website Scope",
                    "summary": "4-page clinic website",
                    "quote": "4-page clinic website",
                    "quote_verified": True,
                    "is_deliverable": True,
                }
            ],
            "unclear": [
                {
                    "topic": "Live Booking",
                    "summary": "Booking calendar tentative",
                    "question": "Should Phase 1 use callback requests or live booking?",
                    "quote": "Maybe add live booking later",
                    "quote_verified": True,
                }
            ],
            "missing": [
                {
                    "topic": "Hosting Access",
                    "summary": "Domain & hosting owner missing",
                    "question": "Do you own a domain and hosting account?",
                    "quote": None,
                    "quote_verified": False,
                }
            ],
        },
        "quote_gate": {
            "verified_count": 2,
            "downgraded_count": 0,
            "rejected_count": 0,
            "events": [],
        },
        "guard": {
            "original_length": len(sanitized),
            "sanitized_length": len(sanitized),
            "emails_masked": 0,
            "phones_masked": 0,
        },
    }


def _sample_forks() -> dict:
    return {
        "domain": "digital_web",
        "hourly_rate": 1000.0,
        "forks": [
            {
                "rank": 1,
                "slot": "booking_scheduling",
                "slot_label": "Booking & Scheduling",
                "decision_question": "Callback form or live booking calendar?",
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
        ],
    }


def _extract_pdf_text_chunks(pdf_bytes: bytes) -> str:
    """Decompress FlateDecode streams inside an fpdf2 PDF so assertions can inspect text."""
    parts = [pdf_bytes.decode("latin-1", errors="ignore")]
    idx = 0
    while True:
        start = pdf_bytes.find(b"stream", idx)
        if start == -1:
            break
        start += len(b"stream")
        if pdf_bytes[start : start + 2] == b"\r\n":
            start += 2
        elif pdf_bytes[start : start + 1] in (b"\r", b"\n"):
            start += 1
        end = pdf_bytes.find(b"endstream", start)
        if end == -1:
            break
        chunk = pdf_bytes[start:end].strip(b"\r\n")
        try:
            parts.append(zlib.decompress(chunk).decode("latin-1", errors="ignore"))
        except zlib.error:
            pass
        idx = end + len(b"endstream")
    return "\n".join(parts)


class TestPhase2ExportsAndPlanGating(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_exports.db"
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

    def test_step2_ui_buttons_and_starter_plan_403_gating(self):
        # Unauthenticated export requests rejected with 401
        self.assertEqual(
            self.client.get("/api/briefs/any-key/export/pdf").status_code, 401
        )
        self.assertEqual(
            self.client.get("/api/briefs/any-key/export/whatsapp").status_code, 401
        )

        self.client.post("/api/auth/login", json=DEMO_ACCOUNT)

        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('id="export-pdf-btn"', html)
        self.assertIn("Export PDF", html)
        self.assertIn('id="whatsapp-summary-btn"', html)
        self.assertIn("WhatsApp Summary", html)

        # Save a brief on Starter plan
        saved = self.client.post(
            "/api/workspace/briefs",
            json={
                "project_title": "Koramangala Dental Clinic",
                "client_message": "Need a 4-page clinic website live in 3 weeks.",
                "brief_draft": "CONFIRMED SCOPE\n• 4-page clinic website",
                "extraction_payload": _sample_extraction(),
                "fork_analysis": _sample_forks(),
                "hourly_rate": 1000.0,
            },
        ).get_json()["brief"]
        brief_key = saved["brief_key"]

        # Starter plan is blocked with 403 on both PDF and WhatsApp exports
        pdf_403 = self.client.get(f"/api/briefs/{brief_key}/export/pdf")
        self.assertEqual(pdf_403.status_code, 403)
        self.assertIn("Upgrade to Pro (₹199/mo)", pdf_403.get_json()["error"])

        wa_403 = self.client.get(f"/api/briefs/{brief_key}/export/whatsapp")
        self.assertEqual(wa_403.status_code, 403)
        self.assertIn("Upgrade to Pro (₹199/mo)", wa_403.get_json()["error"])

    def test_pro_and_studio_pdf_and_whatsapp_exports(self):
        self.client.post("/api/auth/login", json=DEMO_ACCOUNT)

        saved = self.client.post(
            "/api/workspace/briefs",
            json={
                "project_title": "Koramangala Dental Clinic",
                "client_message": "Need a 4-page clinic website live in 3 weeks.",
                "brief_draft": "CONFIRMED SCOPE\n• 4-page clinic website",
                "extraction_payload": _sample_extraction(),
                "fork_analysis": _sample_forks(),
                "hourly_rate": 1000.0,
            },
        ).get_json()["brief"]
        brief_key = saved["brief_key"]

        # Share & lock choices via public /api/share/<slug>/lock
        share_resp = self.client.post(
            "/api/share",
            json={
                "brief_key": brief_key,
                "project_title": "Koramangala Dental Clinic",
                "summary_text": "Need a 4-page clinic website live in 3 weeks.",
                "confirmed": _sample_extraction()["extraction"]["confirmed"],
                "forks": _sample_forks()["forks"],
                "hourly_rate": 1000.0,
                "brief_draft": "CONFIRMED SCOPE\n• 4-page clinic website",
            },
        )
        self.assertEqual(share_resp.status_code, 200)
        slug = share_resp.get_json()["slug"]

        incognito = self.app.test_client()
        lock_resp = incognito.post(
            f"/api/share/{slug}/lock",
            json={
                "choices": {"booking_scheduling": "option_b"},
                "client_note": "Include morning IST slots",
            },
        )
        self.assertEqual(lock_resp.status_code, 200)

        # Upgrade workspace to Pro (simulated test mode)
        up_pro = self.client.post(
            "/api/billing/verify",
            json={"mode": "simulated", "plan_tier": "pro"},
        )
        self.assertEqual(up_pro.status_code, 200)

        # Pro WhatsApp export
        wa_resp = self.client.get(f"/api/briefs/{brief_key}/export/whatsapp")
        self.assertEqual(wa_resp.status_code, 200)
        wa_data = wa_resp.get_json()
        summary = wa_data["summary"]
        self.assertIn("*Project:* Koramangala Dental Clinic", summary)
        self.assertIn("*Status:* Client Locked", summary)
        self.assertIn("*Confirmed Scope:*", summary)
        self.assertIn("*Open Questions (To Confirm):*", summary)
        self.assertIn("Live calendar & slot booking", summary)
        self.assertIn("[Chosen]", summary)
        self.assertIn("₹12,000", summary)
        self.assertIn("*Locked Total:* 12h · ₹12,000", summary)
        self.assertIn(f"/share/{slug}", summary)
        self.assertTrue(wa_data["wa_me_url"].startswith("https://wa.me/?text="))

        # Pro PDF export
        pdf_resp = self.client.get(f"/api/briefs/{brief_key}/export/pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp.mimetype, "application/pdf")
        self.assertIn(
            "koramangala-dental-clinic-scope-agreement.pdf",
            pdf_resp.headers.get("Content-Disposition", ""),
        )
        pdf_bytes = pdf_resp.data
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        pdf_text = _extract_pdf_text_chunks(pdf_bytes)
        self.assertIn("BRIEFREADY  |  CLIENT SCOPE AGREEMENT", pdf_text)
        self.assertNotIn("BRIEFREADY STUDIO", pdf_text)
        self.assertIn("Koramangala Dental Clinic", pdf_text)
        self.assertIn("Status: Client Locked", pdf_text)
        self.assertIn("4-page clinic website", pdf_text)
        self.assertIn("Hosting Access", pdf_text)
        self.assertIn("[CHOSEN]", pdf_text)
        self.assertIn("INR 12,000", pdf_text)
        self.assertIn("Include morning IST slots", pdf_text)

        # Upgrade to Studio -> PDF includes Studio branding header and WhatsApp includes Studio title
        up_studio = self.client.post(
            "/api/billing/verify",
            json={"mode": "simulated", "plan_tier": "studio"},
        )
        self.assertEqual(up_studio.status_code, 200)

        studio_pdf = self.client.get(f"/api/briefs/{brief_key}/export/pdf")
        self.assertEqual(studio_pdf.status_code, 200)
        studio_pdf_text = _extract_pdf_text_chunks(studio_pdf.data)
        self.assertIn("BRIEFREADY STUDIO  |  CLIENT SCOPE AGREEMENT", studio_pdf_text)
        self.assertIn("Studio Agency Branding", studio_pdf_text)

        studio_wa = self.client.get(f"/api/briefs/{brief_key}/export/whatsapp")
        self.assertEqual(studio_wa.status_code, 200)
        self.assertIn("*BriefReady Studio", studio_wa.get_json()["summary"])

        # Setting profile display_name renders "Prepared by:" in PDF exports
        profile_resp = self.client.put(
            "/api/profile",
            json={"display_name": "Siddharth Goutham"},
        )
        self.assertEqual(profile_resp.status_code, 200)
        named_pdf = self.client.get(f"/api/briefs/{brief_key}/export/pdf")
        self.assertEqual(named_pdf.status_code, 200)
        named_pdf_text = _extract_pdf_text_chunks(named_pdf.data)
        self.assertIn("Prepared by: Siddharth Goutham", named_pdf_text)


if __name__ == "__main__":
    unittest.main()
