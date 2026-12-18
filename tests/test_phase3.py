from __future__ import annotations

import json
import re
import shutil
import subprocess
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

    def test_fork_delete_confirmation_modal_ui_and_share_sync(self):
        # 1. Flask HTML + backend /share/<slug> sync & Client Locked protection
        self._login()
        self._upgrade("pro")

        brief = self._create_sample_brief()
        brief_key = brief["brief_key"]

        # Seed two forks so deleting one leaves the other synced to /share/<slug>
        two_forks = [
            _sample_forks()["forks"][0],
            {
                "slot": "custom_payment_flow",
                "title": "Razorpay & UPI Checkout",
                "included": True,
                "option_a": {
                    "label": "Static UPI QR Code",
                    "description": "Manual verification",
                    "hours": 2,
                },
                "option_b": {
                    "label": "Automated Razorpay Checkout",
                    "description": "Instant receipts",
                    "hours": 6,
                },
            },
        ]
        seed_res = self.client.put(
            f"/api/briefs/{brief_key}/forks",
            json={"forks": two_forks, "hourly_rate": 1000, "domain": "digital_web"},
        )
        self.assertEqual(seed_res.status_code, 200)

        share_res = self.client.post(
            "/api/share",
            json={
                "brief_key": brief_key,
                "project_title": brief["project_title"],
                "confirmed": _sample_extraction()["extraction"]["confirmed"],
                "forks": seed_res.get_json()["brief"]["fork_analysis"]["forks"],
                "hourly_rate": 1000,
                "brief_draft": brief["brief_draft"],
            },
        )
        self.assertEqual(share_res.status_code, 200)
        slug = share_res.get_json()["slug"]

        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('id="confirm-delete-fork-modal"', html)
        self.assertIn('id="confirm-delete-fork-cancel-btn"', html)
        self.assertIn('id="confirm-delete-fork-submit-btn"', html)
        self.assertIn("btn-danger", html)
        self.assertIn(
            "Deleting this fork removes it from your workspace and updates the shared client link if already sent.",
            html,
        )
        self.assertNotIn("/share/&lt;slug&gt;", html)
        self.assertNotIn("/share/<slug>", html)

        # Delete first fork -> server brief and /share/<slug> both drop it cleanly
        remaining_only = [two_forks[1]]
        del_res = self.client.put(
            f"/api/briefs/{brief_key}/forks",
            json={"forks": remaining_only, "hourly_rate": 1000, "domain": "digital_web"},
        )
        self.assertEqual(del_res.status_code, 200)
        self.assertEqual(len(del_res.get_json()["brief"]["fork_analysis"]["forks"]), 1)

        share_html = self.client.get(f"/share/{slug}").get_data(as_text=True)
        match = re.search(
            r'<script id="share-bootstrap-data" type="application/json">(.*?)</script>',
            share_html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        share_payload = json.loads(match.group(1))
        self.assertEqual(len(share_payload["forks"]), 1)
        self.assertEqual(share_payload["forks"][0]["slot"], "custom_payment_flow")

        # Once client locks /share/<slug>, deleting remaining fork returns 409 BRIEF_IMMUTABLE
        lock_res = self.app.test_client().post(
            f"/api/share/{slug}/lock",
            json={"choices": {"custom_payment_flow": "option_a"}},
        )
        self.assertEqual(lock_res.status_code, 200)

        blocked_res = self.client.put(
            f"/api/briefs/{brief_key}/forks",
            json={"forks": [], "hourly_rate": 1000, "domain": "digital_web"},
        )
        self.assertEqual(blocked_res.status_code, 409)
        self.assertEqual(blocked_res.get_json()["code"], "BRIEF_IMMUTABLE")

        after_blocked = self.client.get(f"/api/workspace/briefs/{brief_key}").get_json()["brief"]
        self.assertEqual(len(after_blocked["fork_analysis"]["forks"]), 1)

        # 2. Frontend JS behavioral verification via Node VM DOM harness
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node runtime unavailable")

        script = r"""
const assert = require("assert");
const fs = require("fs");
const vm = require("vm");

function makeClassList(node) {
  const classes = new Set();
  return {
    add(...names) { names.forEach((n) => classes.add(n)); },
    remove(...names) { names.forEach((n) => classes.delete(n)); },
    toggle(name, force) {
      if (force === undefined) {
        if (classes.has(name)) classes.delete(name);
        else classes.add(name);
      } else if (force) {
        classes.add(name);
      } else {
        classes.delete(name);
      }
    },
    contains(name) { return classes.has(name); },
  };
}

let activeEl = null;
const byId = new Map();
const docListeners = {};

function makeNode(tag, id = "") {
  const listeners = {};
  const node = {
    tagName: tag.toUpperCase(),
    id,
    _className: "",
    _text: "",
    value: "",
    type: "",
    checked: false,
    disabled: false,
    readOnly: false,
    hidden: false,
    placeholder: "",
    dataset: {},
    style: {},
    attributes: {},
    children: [],
    parentNode: null,
    classList: null,
    set className(v) {
      this._className = String(v || "");
      this.classList = makeClassList(this);
      this._className.split(/\s+/).filter(Boolean).forEach((c) => this.classList.add(c));
    },
    get className() { return this._className; },
    append(...kids) {
      for (const k of kids) {
        if (typeof k === "string") this.children.push(makeTextNode(k));
        else this.appendChild(k);
      }
    },
    appendChild(k) { k.parentNode = this; this.children.push(k); return k; },
    remove() {
      if (this.parentNode) {
        this.parentNode.children = this.parentNode.children.filter((c) => c !== this);
        this.parentNode = null;
      }
    },
    addEventListener(evt, fn) {
      if (!listeners[evt]) listeners[evt] = [];
      listeners[evt].push(fn);
    },
    dispatchEvent(evtObj) {
      const event = typeof evtObj === "string" ? { type: evtObj } : evtObj;
      if (!event.target) event.target = this;
      if (!event.stopPropagation) event.stopPropagation = () => {};
      if (!event.preventDefault) event.preventDefault = () => {};
      (listeners[event.type] || []).forEach((fn) => fn(event));
    },
    click() { this.dispatchEvent({ type: "click", target: this }); },
    focus() { activeEl = this; },
    select() {},
    setAttribute(k, v) { this.attributes[k] = String(v); },
    getAttribute(k) { return this.attributes[k] ?? null; },
    removeAttribute(k) { delete this.attributes[k]; },
    contains(other) {
      if (!other) return false;
      if (other === this) return true;
      return this.children.some((c) => c.contains && c.contains(other));
    },
    querySelector(sel) {
      if (sel.startsWith(".")) {
        const cls = sel.slice(1);
        for (const c of this.children) {
          if (c.classList && c.classList.contains(cls)) return c;
          const nested = c.querySelector && c.querySelector(sel);
          if (nested) return nested;
        }
      }
      return null;
    },
    querySelectorAll(sel) {
      const out = [];
      if (sel.startsWith(".")) {
        const cls = sel.slice(1);
        for (const c of this.children) {
          if (c.classList && c.classList.contains(cls)) out.push(c);
          if (c.querySelectorAll) out.push(...c.querySelectorAll(sel));
        }
      }
      return out;
    },
    get firstElementChild() { return this.children[0] || null; },
    get lastElementChild() { return this.children[this.children.length - 1] || null; },
    set textContent(v) { this._text = String(v ?? ""); this.children = []; },
    get textContent() {
      if (this.children.length) return this._text + this.children.map((c) => c.textContent).join(" ");
      return this._text;
    },
    set innerHTML(v) { if (!v) { this.children = []; this._text = ""; } },
  };
  node.classList = makeClassList(node);
  return node;
}

function makeTextNode(text) {
  return { tagName: "#TEXT", textContent: String(text ?? ""), children: [] };
}

function ensureEl(id, tag = "div") {
  if (!byId.has(id)) byId.set(id, makeNode(tag, id));
  return byId.get(id);
}

const initialForks = [
  {
    rank: 1,
    slot: "booking_scheduling",
    title: "Booking & Scheduling",
    slot_label: "Booking & Scheduling",
    included: true,
    option_a: { option: "request_callback", label: "Callback Form", description: "Phone callback", hours: 3, cost: 3000 },
    option_b: { option: "live_calendar", label: "Live Calendar", description: "Real-time booking", hours: 10, cost: 10000 },
    hours_swing: 7,
    cost_swing: 7000,
  },
  {
    rank: 2,
    slot: "custom_payment",
    title: "UPI & Payment Setup",
    slot_label: "UPI & Payment Setup",
    included: true,
    option_a: { option: "option_a", label: "Static UPI QR", description: "Zero fee", hours: 2, cost: 2000 },
    option_b: { option: "option_b", label: "Razorpay Checkout", description: "Auto invoice", hours: 6, cost: 6000 },
    hours_swing: 4,
    cost_swing: 4000,
  },
];

const initialBrief = {
  brief_key: "brief-demo-1",
  project_title: "Clinic Website",
  status: "sent",
  share_slug: "abc123",
  share_data: { slug: "abc123", locked_at: null, forks: initialForks },
  hourly_rate: 1000,
  domain: "digital_web",
  fork_analysis: { domain: "digital_web", hourly_rate: 1000, forks: initialForks },
};

const bootstrapEl = ensureEl("demo-bootstrap-data", "script");
bootstrapEl.textContent = JSON.stringify({
  user_email: "pro@example.com",
  workspace_token: "ws_pro_1",
  briefs: [initialBrief],
  billing: { plan_tier: "pro", plan_name: "Pro", monthly_used: 1, monthly_limit: null, quota_exceeded: false },
  templates: [],
});

const confirmDeleteModal = ensureEl("confirm-delete-fork-modal");
confirmDeleteModal.hidden = true;
ensureEl("confirm-done-modal").hidden = true;
ensureEl("pricing-modal").hidden = true;
ensureEl("profile-modal").hidden = true;
ensureEl("hourly-rate-input", "input").value = "1000";
ensureEl("client-message", "textarea").dataset.maxChars = "8000";

const storageMap = new Map();
storageMap.set("briefready.client_scope.v5", JSON.stringify({
  clientMessage: "Need clinic site",
  briefTitle: "Clinic Website",
  briefContent: "Scope brief",
  forkAnalysis: { domain: "digital_web", hourly_rate: 1000, forks: initialForks },
  shareSlug: "abc123",
  lockedShareData: { slug: "abc123", locked_at: null },
  activeBriefKey: "brief-demo-1",
  activeBriefStatus: "sent",
}));

const fetchCalls = [];
let nextPutMode = "success";
let pendingResolve = null;

function mockFetch(url, opts = {}) {
  fetchCalls.push({ url, method: opts.method || "GET", body: opts.body ? JSON.parse(opts.body) : null });
  if (url === "/api/briefs/brief-demo-1/forks" && opts.method === "PUT") {
    return new Promise((resolve) => {
      pendingResolve = () => {
        if (nextPutMode === "locked409") {
          resolve({
            ok: false,
            status: 409,
            async json() { return { error: "Cannot edit forks on a locked or completed brief.", code: "BRIEF_IMMUTABLE" }; },
          });
          return;
        }
        const remaining = JSON.parse(opts.body).forks;
        const updatedBrief = {
          ...initialBrief,
          fork_analysis: { domain: "digital_web", hourly_rate: 1000, forks: remaining },
          share_data: { slug: "abc123", locked_at: null, forks: remaining },
        };
        resolve({
          ok: true,
          status: 200,
          async json() { return { brief: updatedBrief, briefs: [updatedBrief], billing: { plan_tier: "pro", plan_name: "Pro", monthly_used: 1 } }; },
        });
      };
    });
  }
  return Promise.resolve({
    ok: true,
    status: 200,
    async json() { return { slug: "abc123", locked_at: null, briefs: [initialBrief] }; },
  });
}

const documentObj = {
  body: makeNode("body"),
  visibilityState: "visible",
  get activeElement() { return activeEl; },
  getElementById(id) { return ensureEl(id); },
  querySelectorAll(sel) { return []; },
  createElement(tag) { return makeNode(tag); },
  createTextNode(t) { return makeTextNode(t); },
  contains(node) {
    for (const root of byId.values()) {
      if (root === node || (root.contains && root.contains(node))) return true;
    }
    return false;
  },
  addEventListener(evt, fn) {
    if (!docListeners[evt]) docListeners[evt] = [];
    docListeners[evt].push(fn);
  },
  dispatchEvent(evtObj) {
    (docListeners[evtObj.type] || []).forEach((fn) => fn(evtObj));
  },
};

const ctx = {
  window: {},
  document: documentObj,
  localStorage: {
    getItem(k) { return storageMap.has(k) ? storageMap.get(k) : null; },
    setItem(k, v) { storageMap.set(k, String(v)); },
    removeItem(k) { storageMap.delete(k); },
  },
  fetch: mockFetch,
  setTimeout,
  clearTimeout,
  setInterval: () => 1,
  clearInterval: () => {},
  requestAnimationFrame: (fn) => fn(),
  console,
  URL: { createObjectURL: () => "blob:1", revokeObjectURL: () => {} },
};
ctx.window = ctx;

vm.runInNewContext(fs.readFileSync("static/js/fork_previews.js", "utf8"), ctx);
vm.runInNewContext(fs.readFileSync("static/js/app.js", "utf8"), ctx);

(async () => {
  const forksList = ensureEl("forks-list");
  assert.strictEqual(forksList.children.length, 2, "Expected 2 initial fork cards");

  // 1. Open Edit mode -> click Delete -> confirmation modal opens without deleting immediately
  forksList.children[0].querySelector(".btn-edit-fork").click();
  const deleteTrigger = forksList.children[0].querySelector(".btn-delete-fork");
  assert.ok(deleteTrigger, "Delete button should appear in edit mode");
  deleteTrigger.click();

  assert.strictEqual(confirmDeleteModal.hidden, false, "Delete confirmation modal must open");
  assert.ok(ensureEl("confirm-delete-fork-target").textContent.includes("Booking & Scheduling"));
  assert.ok(ensureEl("confirm-delete-fork-target").textContent.includes("Callback Form"));
  assert.ok(
    ensureEl("confirm-delete-fork-message").textContent.includes(
      "updates the shared client link immediately."
    )
  );
  assert.ok(!ensureEl("confirm-delete-fork-message").textContent.includes("/share/"));
  assert.strictEqual(fetchCalls.filter((c) => c.method === "PUT").length, 0, "No API call before confirm");
  assert.strictEqual(forksList.children.length, 2, "Fork must remain intact before confirm");

  // 2. Cancel button closes modal, restores focus, and leaves forks untouched
  ensureEl("confirm-delete-fork-cancel-btn").click();
  assert.strictEqual(confirmDeleteModal.hidden, true, "Cancel closes confirmation modal");
  assert.strictEqual(activeEl, deleteTrigger, "Cancel restores focus to Delete trigger");
  assert.strictEqual(fetchCalls.filter((c) => c.method === "PUT").length, 0);
  assert.strictEqual(forksList.children.length, 2);

  // 3. Escape key closes modal, restores focus, and leaves forks untouched
  deleteTrigger.click();
  assert.strictEqual(confirmDeleteModal.hidden, false);
  documentObj.dispatchEvent({ type: "keydown", key: "Escape" });
  assert.strictEqual(confirmDeleteModal.hidden, true, "Escape closes confirmation modal");
  assert.strictEqual(activeEl, deleteTrigger, "Escape restores focus to Delete trigger");
  assert.strictEqual(forksList.children.length, 2);

  // 4. Confirming disables submit button in-flight, deletes fork, updates localStorage & status banner
  deleteTrigger.click();
  const submitBtn = ensureEl("confirm-delete-fork-submit-btn");
  submitBtn.click();
  assert.strictEqual(submitBtn.disabled, true, "Confirm button must be disabled while request is in flight");
  assert.strictEqual(submitBtn.textContent, "Deleting...");
  const putCalls = fetchCalls.filter((c) => c.method === "PUT");
  assert.strictEqual(putCalls.length, 1);
  assert.strictEqual(putCalls[0].body.forks.length, 1);
  assert.strictEqual(putCalls[0].body.forks[0].slot, "custom_payment");

  pendingResolve();
  await new Promise((r) => setTimeout(r, 25));

  assert.strictEqual(confirmDeleteModal.hidden, true, "Modal closes after confirmed deletion");
  assert.strictEqual(forksList.children.length, 1, "Only remaining fork stays rendered");
  assert.ok(ensureEl("status-banner").textContent.includes("Deleted"));
  assert.ok(ensureEl("status-banner").textContent.includes("shared client link"));
  assert.ok(!ensureEl("status-banner").textContent.includes("/share/"));
  const savedDraft = JSON.parse(storageMap.get("briefready.client_scope.v5"));
  assert.strictEqual(savedDraft.forkAnalysis.forks.length, 1);

  // 5. Server 409 lock keeps remaining fork intact and shows error
  nextPutMode = "locked409";
  forksList.children[0].querySelector(".btn-edit-fork").click();
  forksList.children[0].querySelector(".btn-delete-fork").click();
  submitBtn.click();
  pendingResolve();
  await new Promise((r) => setTimeout(r, 25));
  assert.strictEqual(forksList.children.length, 1, "409 lock response must preserve fork");
  assert.ok(ensureEl("status-banner").textContent.includes("locked"));

  process.stdout.write("NODE_FORK_DELETE_OK");
})();
"""
        proc = subprocess.run(
            [node_bin, "-e", script],
            cwd=str(Path(__file__).resolve().parent.parent),
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Node fork delete harness failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
        )
        self.assertIn("NODE_FORK_DELETE_OK", proc.stdout)

    def test_loading_states_for_brief_generation_and_fork_rerun(self):
        self._login()
        html = self.client.get("/").get_data(as_text=True)
        for token in (
            'id="generate-btn-label"',
            'id="brief-loading-panel"',
            'id="forks-loading-skeleton"',
            'id="tab-panels"',
            "btn-spinner",
            "skeleton-shimmer",
            "Extracting scope &amp; grounding quotes...",
        ):
            self.assertIn(token, html)

        with self.client.get("/static/css/styles.css") as css_resp:
            css = css_resp.get_data(as_text=True)
        self.assertIn("@keyframes briefready-shimmer", css)
        self.assertIn("@media (prefers-reduced-motion: reduce)", css)

        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node runtime unavailable")

        script = r"""
const assert = require("assert");
const fs = require("fs");
const vm = require("vm");

function makeClassList(node) {
  const classes = new Set();
  return {
    add(...names) { names.forEach((n) => classes.add(n)); },
    remove(...names) { names.forEach((n) => classes.delete(n)); },
    toggle(name, force) {
      if (force === undefined) {
        if (classes.has(name)) classes.delete(name);
        else classes.add(name);
      } else if (force) {
        classes.add(name);
      } else {
        classes.delete(name);
      }
    },
    contains(name) { return classes.has(name); },
  };
}

const byId = new Map();
function makeNode(tag, id = "") {
  const listeners = {};
  const node = {
    tagName: tag.toUpperCase(),
    id,
    _className: "",
    _text: "",
    value: "",
    type: "",
    checked: false,
    disabled: false,
    readOnly: false,
    hidden: false,
    placeholder: "",
    dataset: {},
    style: {},
    attributes: {},
    children: [],
    parentNode: null,
    classList: null,
    set className(v) {
      this._className = String(v || "");
      this.classList = makeClassList(this);
      this._className.split(/\s+/).filter(Boolean).forEach((c) => this.classList.add(c));
    },
    get className() { return this._className; },
    append(...kids) {
      for (const k of kids) {
        if (typeof k === "string") this.children.push({ tagName: "#TEXT", textContent: k, children: [] });
        else this.appendChild(k);
      }
    },
    appendChild(k) { k.parentNode = this; this.children.push(k); return k; },
    addEventListener(evt, fn) {
      if (!listeners[evt]) listeners[evt] = [];
      listeners[evt].push(fn);
    },
    dispatchEvent(evtObj) {
      const event = typeof evtObj === "string" ? { type: evtObj } : evtObj;
      if (!event.target) event.target = this;
      if (!event.stopPropagation) event.stopPropagation = () => {};
      if (!event.preventDefault) event.preventDefault = () => {};
      (listeners[event.type] || []).forEach((fn) => fn(event));
    },
    click() { this.dispatchEvent({ type: "click", target: this }); },
    focus() {},
    select() {},
    setAttribute(k, v) { this.attributes[k] = String(v); },
    getAttribute(k) { return this.attributes[k] ?? null; },
    removeAttribute(k) { delete this.attributes[k]; },
    contains(other) { return other === this || this.children.some((c) => c.contains && c.contains(other)); },
    querySelector(sel) {
      if (sel.startsWith(".")) {
        const cls = sel.slice(1);
        for (const c of this.children) {
          if (c.classList && c.classList.contains(cls)) return c;
          const nested = c.querySelector && c.querySelector(sel);
          if (nested) return nested;
        }
      }
      return null;
    },
    querySelectorAll(sel) {
      const out = [];
      if (sel.startsWith(".")) {
        const cls = sel.slice(1);
        for (const c of this.children) {
          if (c.classList && c.classList.contains(cls)) out.push(c);
          if (c.querySelectorAll) out.push(...c.querySelectorAll(sel));
        }
      }
      return out;
    },
    set textContent(v) { this._text = String(v ?? ""); this.children = []; },
    get textContent() {
      if (this.children.length) return this._text + this.children.map((c) => c.textContent).join(" ");
      return this._text;
    },
    set innerHTML(v) { if (!v) { this.children = []; this._text = ""; } },
  };
  node.classList = makeClassList(node);
  return node;
}
function ensureEl(id, tag = "div") {
  if (!byId.has(id)) byId.set(id, makeNode(tag, id));
  return byId.get(id);
}

const generateBtn = ensureEl("generate-btn", "button");
const genLabel = makeNode("span", "generate-btn-label");
genLabel.className = "btn-label";
genLabel.textContent = "Generate Brief";
byId.set("generate-btn-label", genLabel);
generateBtn.appendChild(genLabel);

const refreshBtn = ensureEl("refresh-forks-btn", "button");
const refreshLabel = makeNode("span");
refreshLabel.className = "btn-label";
refreshLabel.textContent = "Re-run";
refreshBtn.appendChild(refreshLabel);

ensureEl("brief-loading-panel").hidden = true;
ensureEl("forks-loading-skeleton").hidden = true;
ensureEl("confirm-delete-fork-modal").hidden = true;
ensureEl("confirm-done-modal").hidden = true;
ensureEl("pricing-modal").hidden = true;
ensureEl("profile-modal").hidden = true;
ensureEl("hourly-rate-input", "input").value = "1000";
ensureEl("client-message", "textarea").dataset.maxChars = "8000";

const templateChipA = makeNode("button");
templateChipA.className = "template-chip";
templateChipA.dataset.templateId = "web_app";
const templateChipB = makeNode("button");
templateChipB.className = "template-chip";
templateChipB.dataset.templateId = "custom_orders";

ensureEl("demo-bootstrap-data", "script").textContent = JSON.stringify({
  user_email: "studio@example.com",
  workspace_token: "ws_studio_1",
  briefs: [],
  billing: { plan_tier: "studio", plan_name: "Studio", monthly_used: 0, monthly_limit: null, quota_exceeded: false },
  templates: [
    { id: "web_app", label: "Web / App Development", domain: "digital_web", default_hourly_rate: 1200, placeholder: "Web...", helper_text: "Web hints" },
    { id: "custom_orders", label: "Custom Orders / Events", domain: "product_order", default_hourly_rate: 800, placeholder: "Cake...", helper_text: "Order hints" },
  ],
});

let extractDeferred = null;
let forksDeferred = null;
let extractMode = "success";
let forksMode = "success";

const sampleExtractPayload = {
  project_title: "Dental Clinic Site",
  brief_markdown: "CONFIRMED SCOPE\n- 4-page clinic site",
  sanitized_text: "Need a 4-page clinic site",
  extraction: {
    project_title: "Dental Clinic Site",
    confirmed: [{ topic: "Pages", summary: "4 pages", quote: "4-page clinic site", quote_verified: true, is_deliverable: true }],
    unclear: [{ topic: "Booking", summary: "Maybe live booking", question: "Callback or live?", quote: "4-page clinic site", quote_verified: true }],
    missing: [],
  },
  quote_gate: { verified_count: 2, downgraded_count: 0, rejected_count: 0, events: [] },
  guard: { emails_masked: 0, phones_masked: 0 },
};

const sampleForksPayload = {
  domain: "digital_web",
  hourly_rate: 1200,
  forks: [{
    rank: 1,
    slot: "booking_scheduling",
    title: "Booking & Scheduling",
    slot_label: "Booking & Scheduling",
    included: true,
    option_a: { option: "request_callback", label: "Callback Form", description: "Callback", hours: 3, cost: 3600 },
    option_b: { option: "live_calendar", label: "Live Calendar", description: "Calendar", hours: 10, cost: 12000 },
    hours_swing: 7,
    cost_swing: 8400,
  }],
  unstated_consensus_missing: [],
  remaining_unresolved_items: [],
};

function mockFetch(url, opts = {}) {
  if (url === "/api/extract") {
    return new Promise((resolve, reject) => {
      extractDeferred = () => {
        if (extractMode === "timeout") {
          reject(new Error("Request timed out"));
          return;
        }
        resolve({ ok: true, status: 200, async json() { return sampleExtractPayload; } });
      };
    });
  }
  if (url === "/api/forks") {
    return new Promise((resolve, reject) => {
      forksDeferred = () => {
        if (forksMode === "error") {
          resolve({ ok: false, status: 502, async json() { return { error: "Upstream rate limit" }; } });
          return;
        }
        resolve({ ok: true, status: 200, async json() { return sampleForksPayload; } });
      };
    });
  }
  if (url === "/api/workspace/briefs") {
    return Promise.resolve({
      ok: true,
      status: 200,
      async json() {
        return {
          brief: { brief_key: "brief-1", status: "draft", fork_analysis: sampleForksPayload },
          briefs: [{ brief_key: "brief-1", status: "draft", project_title: "Dental Clinic Site", fork_analysis: sampleForksPayload }],
        };
      },
    });
  }
  return Promise.resolve({ ok: true, status: 200, async json() { return {}; } });
}

const storageMap = new Map();
const ctx = {
  window: {},
  document: {
    body: makeNode("body"),
    visibilityState: "visible",
    getElementById(id) { return ensureEl(id); },
    querySelectorAll(sel) {
      if (sel === ".template-chip") return [templateChipA, templateChipB];
      return [];
    },
    createElement(tag) { return makeNode(tag); },
    createTextNode(t) { return { tagName: "#TEXT", textContent: String(t ?? ""), children: [] }; },
    contains() { return true; },
    addEventListener() {},
  },
  localStorage: {
    getItem(k) { return storageMap.has(k) ? storageMap.get(k) : null; },
    setItem(k, v) { storageMap.set(k, String(v)); },
    removeItem(k) { storageMap.delete(k); },
  },
  fetch: mockFetch,
  setTimeout,
  clearTimeout,
  setInterval: () => 1,
  clearInterval: () => {},
  requestAnimationFrame: (fn) => fn(),
  console,
  URL: { createObjectURL: () => "blob:1", revokeObjectURL: () => {} },
};
ctx.window = ctx;

vm.runInNewContext(fs.readFileSync("static/js/fork_previews.js", "utf8"), ctx);
vm.runInNewContext(fs.readFileSync("static/js/app.js", "utf8"), ctx);

(async () => {
  ensureEl("client-message").value = "Need a 4-page clinic site in 3 weeks.";

  // 1. Timeout/error during Generate Brief clears loading state cleanly
  extractMode = "timeout";
  generateBtn.click();
  assert.strictEqual(generateBtn.disabled, true);
  assert.strictEqual(generateBtn.classList.contains("is-loading"), true);
  assert.strictEqual(genLabel.textContent, "Generating...");
  assert.strictEqual(ensureEl("brief-loading-panel").hidden, false);
  assert.strictEqual(ensureEl("brief-loading-panel").getAttribute("aria-busy"), "true");
  assert.strictEqual(ensureEl("tab-panels").hidden, true);
  assert.ok(ensureEl("status-banner").textContent.includes("Extracting scope"));

  extractDeferred();
  await new Promise((r) => setTimeout(r, 20));
  assert.strictEqual(generateBtn.disabled, false);
  assert.strictEqual(generateBtn.classList.contains("is-loading"), false);
  assert.strictEqual(genLabel.textContent, "Generate Brief");
  assert.strictEqual(ensureEl("brief-loading-panel").hidden, true);
  assert.strictEqual(ensureEl("brief-loading-panel").getAttribute("aria-busy"), "false");
  assert.strictEqual(ensureEl("tab-panels").hidden, false);
  assert.ok(ensureEl("status-banner").textContent.includes("Request timed out"));

  // 2. Successful Generate Brief -> transitions into Forks skeleton loading
  extractMode = "success";
  forksMode = "success";
  generateBtn.click();
  assert.strictEqual(ensureEl("brief-loading-panel").hidden, false);
  extractDeferred();
  await new Promise((r) => setTimeout(r, 20));

  assert.strictEqual(ensureEl("brief-loading-panel").hidden, true);
  assert.strictEqual(ensureEl("tab-panels").hidden, false);
  assert.strictEqual(ensureEl("forks-loading-skeleton").hidden, false, "Fork skeleton shows while /api/forks is running");
  assert.strictEqual(ensureEl("forks-loading-skeleton").getAttribute("aria-busy"), "true");
  assert.strictEqual(ensureEl("forks-panel-content").hidden, true);
  assert.strictEqual(refreshBtn.disabled, true);
  assert.strictEqual(ensureEl("add-fork-btn").disabled, true);
  assert.strictEqual(refreshBtn.classList.contains("is-loading"), true);

  forksDeferred();
  await new Promise((r) => setTimeout(r, 20));
  assert.strictEqual(ensureEl("forks-loading-skeleton").hidden, true);
  assert.strictEqual(ensureEl("forks-loading-skeleton").getAttribute("aria-busy"), "false");
  assert.strictEqual(ensureEl("forks-panel-content").hidden, false);
  assert.strictEqual(refreshBtn.disabled, false);
  assert.strictEqual(ensureEl("add-fork-btn").disabled, false);
  assert.strictEqual(refreshBtn.classList.contains("is-loading"), false);
  assert.strictEqual(ensureEl("forks-list").children.length, 1);

  // 3. Clicking Re-run shows skeleton loader, locks Edit/Add actions, and clears on error cleanly
  forksMode = "error";
  refreshBtn.click();
  assert.strictEqual(ensureEl("forks-loading-skeleton").hidden, false);
  assert.strictEqual(ensureEl("forks-panel-content").hidden, true);
  assert.strictEqual(refreshLabel.textContent, "Re-running...");
  forksDeferred();
  await new Promise((r) => setTimeout(r, 20));

  assert.strictEqual(ensureEl("forks-loading-skeleton").hidden, true);
  assert.strictEqual(ensureEl("forks-error-box").hidden, false);
  assert.ok(ensureEl("forks-error-text").textContent.includes("Upstream rate limit"));
  assert.ok(ensureEl("status-banner").textContent.includes("Unable to generate scope forks"));

  // 4. Switching Studio Domain Template after extraction re-runs forks with skeleton loader
  forksMode = "success";
  templateChipB.click();
  assert.strictEqual(ensureEl("forks-loading-skeleton").hidden, false);
  assert.strictEqual(ensureEl("forks-error-box").hidden, true);
  forksDeferred();
  await new Promise((r) => setTimeout(r, 20));
  assert.strictEqual(ensureEl("forks-loading-skeleton").hidden, true);
  assert.strictEqual(ensureEl("forks-panel-content").hidden, false);

  process.stdout.write("NODE_LOADING_STATES_OK");
})();
"""
        proc = subprocess.run(
            [node_bin, "-e", script],
            cwd=str(Path(__file__).resolve().parent.parent),
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Node loading states harness failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
        )
        self.assertIn("NODE_LOADING_STATES_OK", proc.stdout)

    def test_refine_reconciles_unclear_and_missing_without_fabricating_quotes_and_updates_ui(self):
        from services.scope_cache import compute_extract_cache_key

        self._login()
        raw_message = "Need a 2 kg vanilla cake. Not sure yet about 12 matching cupcakes."
        initial_extraction = {
            "project_title": "Birthday Cake Order",
            "confirmed": [
                {
                    "topic": "Birthday Cake",
                    "summary": "2 kg vanilla cake",
                    "quote": "2 kg vanilla cake",
                    "quote_verified": True,
                    "is_deliverable": True,
                }
            ],
            "unclear": [
                {
                    "topic": "Cupcakes",
                    "summary": "Uncertain about 12 matching cupcakes",
                    "question": "Should we include 12 matching cupcakes?",
                    "quote": "Not sure yet about 12 matching cupcakes",
                    "quote_verified": True,
                }
            ],
            "missing": [
                {
                    "topic": "Delivery Location",
                    "summary": "Pickup vs delivery address not shared",
                    "question": "Will you pick up or need delivery?",
                    "quote": None,
                    "quote_verified": False,
                }
            ],
        }
        initial_payload = {
            "project_title": "Birthday Cake Order",
            "brief_markdown": "CONFIRMED SCOPE\n• Birthday Cake: 2 kg vanilla cake",
            "sanitized_text": raw_message,
            "refinement_revision": 0,
            "extraction": initial_extraction,
            "quote_gate": {"verified_count": 2, "downgraded_count": 0, "rejected_count": 0, "events": []},
            "guard": {"original_length": len(raw_message), "sanitized_length": len(raw_message), "emails_masked": 0, "phones_masked": 0},
        }

        # Seed rev=0 cache entry and save workspace brief with forks
        cache_store = self.app.extensions["scope_cache"]
        provider = self.app.extensions["llm_provider"]
        model_sig = f"{provider.primary.model}|{provider.fallback.model}"
        rev0_key = compute_extract_cache_key(
            raw_message, model_signature=model_sig, template_id=None, refinement_revision=0
        )
        cache_store.set_extraction(rev0_key, initial_payload)
        self.assertIsNotNone(cache_store.get_extraction(rev0_key))

        save_res = self.client.post(
            "/api/workspace/briefs",
            json={
                "project_title": "Birthday Cake Order",
                "client_message": raw_message,
                "brief_draft": initial_payload["brief_markdown"],
                "extraction_payload": initial_payload,
                "fork_analysis": _sample_forks(),
                "hourly_rate": 1000,
                "domain": "product_order",
            },
        )
        self.assertEqual(save_res.status_code, 200)
        brief_key = save_res.get_json()["brief"]["brief_key"]

        # 1. Refine an Unclear item -> moves Cupcakes to Confirmed without fake quote & evicts stale rev=0 cache
        refine_res = self.client.post(
            "/api/brief",
            json={
                "prompt": "12 cupcakes confirmed by the client",
                "parent_content": initial_payload["brief_markdown"],
                "branch_label": "Client Scope Refinement",
                "brief_key": brief_key,
                "sanitized_text": raw_message,
                "extraction": initial_extraction,
                "refinement_revision": 0,
                "hourly_rate": 1000,
            },
        )
        self.assertEqual(refine_res.status_code, 200)
        refined = refine_res.get_json()
        self.assertEqual(refined["refinement_revision"], 1)
        self.assertTrue(refined["forks_stale"])

        ext = refined["extraction_payload"]["extraction"]
        self.assertEqual(len(ext["unclear"]), 0, "Cupcakes must be removed from Unclear")
        self.assertEqual(len(ext["confirmed"]), 2, "Cupcakes must move into Confirmed")

        cupcakes_item = next(c for c in ext["confirmed"] if c["topic"] == "Cupcakes")
        self.assertEqual(cupcakes_item["source"], "refinement")
        self.assertEqual(cupcakes_item["refinement_note"], "12 cupcakes confirmed by the client")
        self.assertEqual(cupcakes_item["quote"], "Not sure yet about 12 matching cupcakes")
        self.assertTrue(cupcakes_item["quote_verified"])
        self.assertNotIn(
            "12 cupcakes confirmed by the client",
            cupcakes_item["quote"] or "",
        )

        # Stale rev=0 extraction cache was evicted
        self.assertIsNone(cache_store.get_extraction(rev0_key))

        # 2. Refine a Missing item -> moves Delivery Location to Confirmed with quote=None (no fake quote)
        refine_missing_res = self.client.post(
            "/api/brief",
            json={
                "prompt": "Confirmed home delivery to Indiranagar",
                "parent_content": refined["content"],
                "brief_key": brief_key,
                "sanitized_text": raw_message,
                "extraction": ext,
                "refinement_revision": refined["refinement_revision"],
                "hourly_rate": 1000,
            },
        )
        self.assertEqual(refine_missing_res.status_code, 200)
        refined2 = refine_missing_res.get_json()
        self.assertEqual(refined2["refinement_revision"], 2)
        ext2 = refined2["extraction_payload"]["extraction"]
        self.assertEqual(len(ext2["missing"]), 0)
        self.assertEqual(len(ext2["confirmed"]), 3)
        delivery_item = next(c for c in ext2["confirmed"] if c["topic"] == "Delivery Location")
        self.assertEqual(delivery_item["source"], "refinement")
        self.assertEqual(delivery_item["refinement_note"], "Confirmed home delivery to Indiranagar")
        self.assertIsNone(delivery_item["quote"])
        self.assertFalse(delivery_item["quote_verified"])

        # 3. Survives reload from SQLite workspace endpoint
        reloaded = self.client.get(f"/api/workspace/briefs/{brief_key}").get_json()["brief"]
        reloaded_ext = reloaded["extraction_payload"]["extraction"]
        self.assertEqual(len(reloaded_ext["unclear"]), 0)
        self.assertEqual(len(reloaded_ext["missing"]), 0)
        self.assertEqual(len(reloaded_ext["confirmed"]), 3)
        self.assertTrue(reloaded["fork_analysis"]["is_stale"])
        self.assertEqual(reloaded["extraction_payload"]["refinement_revision"], 2)

        # 4. Frontend DOM & tab-switching + reload test via Node VM
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node runtime unavailable")

        script = r"""
const assert = require("assert");
const fs = require("fs");
const vm = require("vm");

function makeClassList() {
  const classes = new Set();
  return {
    add(...names) { names.forEach((n) => classes.add(n)); },
    remove(...names) { names.forEach((n) => classes.delete(n)); },
    toggle(name, force) {
      if (force === undefined) {
        if (classes.has(name)) classes.delete(name);
        else classes.add(name);
      } else if (force) classes.add(name);
      else classes.delete(name);
    },
    contains(name) { return classes.has(name); },
  };
}

const byId = new Map();
function makeNode(tag, id = "") {
  const listeners = {};
  const node = {
    tagName: tag.toUpperCase(),
    id,
    _className: "",
    _text: "",
    value: "",
    type: "",
    checked: false,
    disabled: false,
    readOnly: false,
    hidden: false,
    dataset: {},
    style: {},
    attributes: {},
    children: [],
    parentNode: null,
    classList: makeClassList(),
    set className(v) {
      this._className = String(v || "");
      this.classList = makeClassList();
      this._className.split(/\s+/).filter(Boolean).forEach((c) => this.classList.add(c));
    },
    get className() { return this._className; },
    append(...kids) {
      for (const k of kids) {
        if (typeof k === "string") this.children.push({ tagName: "#TEXT", textContent: k, children: [] });
        else this.appendChild(k);
      }
    },
    appendChild(k) { k.parentNode = this; this.children.push(k); return k; },
    addEventListener(evt, fn) {
      if (!listeners[evt]) listeners[evt] = [];
      listeners[evt].push(fn);
    },
    dispatchEvent(evtObj) {
      const event = typeof evtObj === "string" ? { type: evtObj } : evtObj;
      if (!event.target) event.target = this;
      if (!event.stopPropagation) event.stopPropagation = () => {};
      if (!event.preventDefault) event.preventDefault = () => {};
      (listeners[event.type] || []).forEach((fn) => fn(event));
    },
    click() { this.dispatchEvent({ type: "click", target: this }); },
    focus() {},
    setAttribute(k, v) { this.attributes[k] = String(v); },
    getAttribute(k) { return this.attributes[k] ?? null; },
    removeAttribute(k) { delete this.attributes[k]; },
    contains() { return true; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    set textContent(v) { this._text = String(v ?? ""); this.children = []; },
    get textContent() {
      if (this.children.length) return this._text + this.children.map((c) => c.textContent).join(" ");
      return this._text;
    },
    set innerHTML(v) { if (!v) { this.children = []; this._text = ""; } },
  };
  return node;
}
function ensureEl(id, tag = "div") {
  if (!byId.has(id)) byId.set(id, makeNode(tag, id));
  return byId.get(id);
}

const tabs = ["overview", "breakdown", "checklist", "forks", "draft"].map((name) => {
  const b = makeNode("button");
  b.className = "scope-tab";
  b.dataset.tab = name;
  return b;
});
const tabPanels = ["overview", "breakdown", "checklist", "forks", "draft"].map((name) => {
  const p = makeNode("section");
  p.className = "tab-panel";
  p.dataset.panel = name;
  p.hidden = name !== "draft";
  return p;
});

const rawMsg = "Need a 2 kg vanilla cake. Not sure yet about 12 matching cupcakes.";
const initialPayload = {
  project_title: "Birthday Cake Order",
  brief_markdown: "CONFIRMED SCOPE\n• Birthday Cake: 2 kg vanilla cake",
  sanitized_text: rawMsg,
  refinement_revision: 0,
  extraction: {
    project_title: "Birthday Cake Order",
    confirmed: [{ topic: "Birthday Cake", summary: "2 kg vanilla cake", quote: "2 kg vanilla cake", quote_verified: true, is_deliverable: true }],
    unclear: [{ topic: "Cupcakes", summary: "Uncertain about 12 matching cupcakes", question: "Include cupcakes?", quote: "Not sure yet about 12 matching cupcakes", quote_verified: true }],
    missing: [],
  },
  quote_gate: { verified_count: 2, downgraded_count: 0, rejected_count: 0, events: [] },
  guard: { emails_masked: 0, phones_masked: 0 },
};

const initialBrief = {
  brief_key: "brief-cake-1",
  project_title: "Birthday Cake Order",
  status: "draft",
  client_message: rawMsg,
  brief_draft: initialPayload.brief_markdown,
  extraction_payload: initialPayload,
  fork_analysis: {
    domain: "product_order",
    hourly_rate: 1000,
    forks: [{
      rank: 1,
      slot: "admin_editing",
      title: "Dietary & Add-On Options",
      slot_label: "Dietary & Add-On Options",
      included: true,
      option_a: { option: "static_code", label: "Standard", hours: 2, cost: 2000 },
      option_b: { option: "basic_cms", label: "Custom Cupcakes", hours: 5, cost: 5000 },
      hours_swing: 3,
      cost_swing: 3000,
    }],
  },
};

const refinedPayload = JSON.parse(JSON.stringify(initialPayload));
refinedPayload.refinement_revision = 1;
refinedPayload.extraction.unclear = [];
refinedPayload.extraction.confirmed.push({
  topic: "Cupcakes",
  summary: "12 cupcakes confirmed by the client",
  quote: "Not sure yet about 12 matching cupcakes",
  quote_verified: true,
  is_deliverable: true,
  source: "refinement",
  refinement_note: "12 cupcakes confirmed by the client",
});
const refinedBriefText = "CONFIRMED SCOPE\n• Birthday Cake: 2 kg vanilla cake\n• Cupcakes: 12 cupcakes confirmed by the client";
const updatedBrief = {
  ...initialBrief,
  brief_draft: refinedBriefText,
  extraction_payload: refinedPayload,
  fork_analysis: { ...initialBrief.fork_analysis, is_stale: true },
};

ensureEl("confirm-delete-fork-modal").hidden = true;
ensureEl("confirm-done-modal").hidden = true;
ensureEl("pricing-modal").hidden = true;
ensureEl("profile-modal").hidden = true;
ensureEl("forks-stale-banner").hidden = true;
ensureEl("forks-tab-stale-dot").hidden = true;
ensureEl("brief-loading-panel").hidden = true;
ensureEl("forks-loading-skeleton").hidden = true;
ensureEl("hourly-rate-input", "input").value = "1000";
ensureEl("client-message", "textarea").dataset.maxChars = "8000";
ensureEl("brief-content", "textarea").value = initialPayload.brief_markdown;
ensureEl("refine-btn-label").textContent = "Refine";

ensureEl("demo-bootstrap-data", "script").textContent = JSON.stringify({
  user_email: "demo@briefready.in",
  workspace_token: "demo-workspace-briefready",
  briefs: [initialBrief],
  billing: { plan_tier: "starter", plan_name: "Starter", monthly_used: 1, monthly_limit: 3, quota_exceeded: false },
  templates: [],
});

const storageMap = new Map();
storageMap.set("briefready.client_scope.v5", JSON.stringify({
  clientMessage: rawMsg,
  briefTitle: "Birthday Cake Order",
  briefContent: initialPayload.brief_markdown,
  extractionPayload: initialPayload,
  forkAnalysis: initialBrief.fork_analysis,
  activeBriefKey: "brief-cake-1",
  activeBriefStatus: "draft",
}));

let refineDeferred = null;
function mockFetch(url, opts = {}) {
  if (url === "/api/brief") {
    return new Promise((resolve) => {
      refineDeferred = () => {
        resolve({
          ok: true,
          status: 200,
          async json() {
            return {
              content: refinedBriefText,
              brief_markdown: refinedBriefText,
              extraction_payload: refinedPayload,
              refinement_revision: 1,
              forks_stale: true,
              brief: updatedBrief,
              briefs: [updatedBrief],
            };
          },
        });
      };
    });
  }
  return Promise.resolve({ ok: true, status: 200, async json() { return { forks: updatedBrief.fork_analysis.forks, domain: "product_order", hourly_rate: 1000 }; } });
}

function buildCtx() {
  const ctx = {
    window: {},
    document: {
      body: makeNode("body"),
      visibilityState: "visible",
      getElementById(id) { return ensureEl(id); },
      querySelectorAll(sel) {
        if (sel === ".scope-tab") return tabs;
        if (sel === ".tab-panel") return tabPanels;
        return [];
      },
      createElement(tag) { return makeNode(tag); },
      createTextNode(t) { return { tagName: "#TEXT", textContent: String(t ?? ""), children: [] }; },
      contains() { return true; },
      addEventListener() {},
    },
    localStorage: {
      getItem(k) { return storageMap.has(k) ? storageMap.get(k) : null; },
      setItem(k, v) { storageMap.set(k, String(v)); },
      removeItem(k) { storageMap.delete(k); },
    },
    fetch: mockFetch,
    setTimeout,
    clearTimeout,
    setInterval: () => 1,
    clearInterval: () => {},
    requestAnimationFrame: (fn) => fn(),
    console,
    URL: { createObjectURL: () => "blob:1", revokeObjectURL: () => {} },
  };
  ctx.window = ctx;
  vm.runInNewContext(fs.readFileSync("static/js/fork_previews.js", "utf8"), ctx);
  vm.runInNewContext(fs.readFileSync("static/js/app.js", "utf8"), ctx);
}

buildCtx();

(async () => {
  // Confirm Cupcakes starts under Unclear
  assert.ok(ensureEl("extraction-groups").textContent.includes("Unclear (To Be Confirmed) (1)"));
  assert.ok(ensureEl("extraction-groups").textContent.includes("Confirmed (1)"));

  ensureEl("refine-instruction").value = "12 cupcakes confirmed by the client";
  ensureEl("refine-btn").click();
  assert.strictEqual(ensureEl("refine-btn").disabled, true);
  assert.strictEqual(ensureEl("refine-btn-label").textContent, "Refining...");

  refineDeferred();
  await new Promise((r) => setTimeout(r, 25));

  assert.strictEqual(ensureEl("refine-btn").disabled, false);
  assert.strictEqual(ensureEl("refine-btn-label").textContent, "Refine");
  assert.ok(ensureEl("extraction-groups").textContent.includes("Confirmed (2)"));
  assert.ok(!ensureEl("extraction-groups").textContent.includes("Unclear (To Be Confirmed)"));
  assert.ok(ensureEl("extraction-groups").textContent.includes("Confirmed via Refine"));
  assert.ok(ensureEl("deliverables-list").textContent.includes("Cupcakes"));
  assert.strictEqual(ensureEl("forks-stale-banner").hidden, false);
  assert.strictEqual(ensureEl("forks-tab-stale-dot").hidden, false);

  // Switching across all tabs preserves reconciled state and never reverts to Unclear
  tabs.find((t) => t.dataset.tab === "forks").click();
  tabs.find((t) => t.dataset.tab === "checklist").click();
  tabs.find((t) => t.dataset.tab === "breakdown").click();
  assert.ok(ensureEl("extraction-groups").textContent.includes("Confirmed (2)"));
  assert.ok(!ensureEl("extraction-groups").textContent.includes("Unclear (To Be Confirmed)"));

  // Reloading workspace with DB snapshot preserves Confirmed (2) & stale forks indicator
  ensureEl("demo-bootstrap-data").textContent = JSON.stringify({
    user_email: "demo@briefready.in",
    workspace_token: "demo-workspace-briefready",
    briefs: [updatedBrief],
    billing: { plan_tier: "starter", plan_name: "Starter", monthly_used: 1, monthly_limit: 3, quota_exceeded: false },
    templates: [],
  });
  buildCtx();
  assert.ok(ensureEl("extraction-groups").textContent.includes("Confirmed (2)"));
  assert.ok(!ensureEl("extraction-groups").textContent.includes("Unclear (To Be Confirmed)"));
  assert.strictEqual(ensureEl("forks-stale-banner").hidden, false);

  process.stdout.write("NODE_REFINE_RECONCILE_OK");
})();
"""
        proc = subprocess.run(
            [node_bin, "-e", script],
            cwd=str(Path(__file__).resolve().parent.parent),
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Node refine harness failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
        )
        self.assertIn("NODE_REFINE_RECONCILE_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
