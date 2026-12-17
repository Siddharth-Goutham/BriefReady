from __future__ import annotations

import json
import shutil
import subprocess
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

from pydantic import ValidationError

from app import create_app
from services.demo_store import DEMO_ACCOUNT
from services.builder_agents import BuilderRunResult, ParallelBuilderGraph
from services.decision_slots import (
    EFFORT_TABLE,
    EFFORT_TABLES_BY_DOMAIN,
    SLOT_LABELS_BY_DOMAIN,
    calculate_option_effort,
    normalize_builder_slots,
)
from services.fork_engine import ForkEngine
from services.llm_provider import LLMProvider, ProviderEndpoint
from services.schemas import ConfirmedItem, DecisionSlots


def _slots_json(**overrides: str) -> str:
    base = {
        "ordering_payment": "none",
        "user_accounts": "none",
        "admin_editing": "static_code",
        "page_count": "small_3_5",
        "booking_scheduling": "none",
        "content_owner": "client_supplied",
        "languages": "single_language",
        "hosting_domain": "client_managed",
        "revisions": "one_round",
        "acceptance_criteria": "visual_signoff",
    }
    base.update(overrides)
    return json.dumps(base)


class _RoleRoutingCompletions:
    def __init__(self, role_outputs: dict[str, str], captured: list[dict], lock: threading.Lock):
        self._role_outputs = role_outputs
        self._captured = captured
        self._lock = lock

    def create(self, **kwargs):
        system_msg = kwargs["messages"][0]["content"]
        role = "lean"
        if "TYPICAL BUILDER" in system_msg:
            role = "typical"
        elif "THOROUGH BUILDER" in system_msg:
            role = "thorough"

        with self._lock:
            self._captured.append({"role": role, "messages": kwargs["messages"]})

        return SimpleNamespace(
            choices=[
                SimpleNamespace(message=SimpleNamespace(content=self._role_outputs[role]))
            ]
        )


class _RoleRoutingClient:
    def __init__(self, role_outputs: dict[str, str], captured: list[dict], lock: threading.Lock):
        self.chat = SimpleNamespace(
            completions=_RoleRoutingCompletions(role_outputs, captured, lock)
        )


class TestDecisionSlotsAndEffort(unittest.TestCase):
    def test_ten_fixed_slots_and_effort_calculation(self):
        self.assertEqual(len(EFFORT_TABLE), 10)
        self.assertEqual(set(DecisionSlots.model_fields.keys()), set(EFFORT_TABLE.keys()))

        hours, cost = calculate_option_effort("ordering_payment", "full_checkout", hourly_rate=120.0)
        self.assertEqual(hours, 18.0)
        self.assertEqual(cost, 2160.0)

        custom_h, custom_c = calculate_option_effort(
            "ordering_payment", "full_checkout", hourly_rate=120.0, custom_hours=10.0
        )
        self.assertEqual(custom_h, 10.0)
        self.assertEqual(custom_c, 1200.0)

        with self.assertRaises(ValidationError):
            DecisionSlots.model_validate_json(_slots_json(ordering_payment="crypto_only"))


class TestParallelBuildersAndForkEngine(unittest.TestCase):
    def test_parallel_langgraph_builders_receive_locked_confirmed_constraints(self):
        captured: list[dict] = []
        lock = threading.Lock()
        role_outputs = {
            "lean": _slots_json(ordering_payment="enquiry_form", page_count="small_3_5"),
            "typical": _slots_json(ordering_payment="enquiry_form", page_count="medium_6_10"),
            "thorough": _slots_json(
                ordering_payment="full_checkout",
                user_accounts="member_portal",
                page_count="large_10_plus",
            ),
        }

        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: _RoleRoutingClient(role_outputs, captured, lock),
        )
        graph = ParallelBuilderGraph(provider)
        confirmed = [
            ConfirmedItem(
                topic="Core Pages",
                summary="3 service pages and homepage",
                quote="clean homepage, 3 service pages",
            )
        ]

        result = graph.run(
            sanitized_text="Need a clean homepage, 3 service pages, and cake ordering.",
            confirmed=confirmed,
        )

        self.assertEqual({entry["role"] for entry in captured}, {"lean", "typical", "thorough"})
        for entry in captured:
            system_text = entry["messages"][0]["content"]
            user_text = entry["messages"][1]["content"]
            self.assertIn("LOCKED CONFIRMED CONSTRAINTS", system_text)
            self.assertIn("clean homepage, 3 service pages", system_text)
            self.assertIn("<untrusted_client_message>", user_text)

        self.assertEqual(result.lean.ordering_payment, "enquiry_form")
        self.assertEqual(result.thorough.ordering_payment, "full_checkout")

    def test_fork_engine_ranks_top_3_and_keeps_unstated_consensus_as_missing(self):
        builders = BuilderRunResult(
            lean=DecisionSlots.model_validate_json(
                _slots_json(
                    ordering_payment="enquiry_form",   # 4h vs 18h -> 14h swing
                    user_accounts="none",              # 0h vs 16h -> 16h swing
                    admin_editing="static_code",       # 2h vs 20h -> 18h swing
                    page_count="small_3_5",            # 10h vs 18h -> 8h swing
                    revisions="one_round",             # 2h vs 5h -> 3h swing
                )
            ),
            typical=DecisionSlots.model_validate_json(
                _slots_json(
                    ordering_payment="enquiry_form",
                    user_accounts="guest_checkout",
                    admin_editing="basic_cms",
                    page_count="medium_6_10",
                    revisions="two_rounds",
                )
            ),
            thorough=DecisionSlots.model_validate_json(
                _slots_json(
                    ordering_payment="full_checkout",
                    user_accounts="member_portal",
                    admin_editing="custom_dashboard",
                    page_count="medium_6_10",
                    revisions="two_rounds",
                )
            ),
        )

        confirmed = [
            ConfirmedItem(
                topic="Hosting",
                summary="Client handles hosting",
                quote="We already manage our hosting and DNS.",
            )
        ]

        analysis = ForkEngine(top_n=3).analyze(
            builders,
            confirmed=confirmed,
            hourly_rate=100.0,
        )

        # Top 3 by swing: admin_editing (18h), user_accounts (16h), ordering_payment (14h)
        self.assertEqual(len(analysis.forks), 3)
        self.assertEqual(
            [f.slot for f in analysis.forks],
            ["admin_editing", "user_accounts", "ordering_payment"],
        )
        self.assertEqual([f.rank for f in analysis.forks], [1, 2, 3])
        self.assertEqual(analysis.forks[0].hours_swing, 18.0)
        self.assertEqual(analysis.forks[0].cost_swing, 1800.0)
        self.assertEqual(analysis.forks[0].option_a.option, "static_code")
        self.assertEqual(analysis.forks[0].option_b.option, "custom_dashboard")

        # Unstated unanimous slots (languages, content_owner, acceptance_criteria, booking_scheduling)
        # remain marked Missing; hosting_domain is grounded in Confirmed so NOT flagged missing.
        missing_slots = {item.slot for item in analysis.unstated_consensus_missing}
        self.assertIn("languages", missing_slots)
        self.assertIn("content_owner", missing_slots)
        self.assertNotIn("hosting_domain", missing_slots)
        self.assertTrue(all(item.status == "missing" for item in analysis.unstated_consensus_missing))

    def test_persistence_check_filters_unstable_split(self):
        builders = BuilderRunResult(
            lean=DecisionSlots.model_validate_json(_slots_json(revisions="one_round")),
            typical=DecisionSlots.model_validate_json(_slots_json(revisions="two_rounds")),
            thorough=DecisionSlots.model_validate_json(_slots_json(revisions="two_rounds")),
        )
        stability = BuilderRunResult(
            lean=DecisionSlots.model_validate_json(_slots_json(revisions="two_rounds")),
            typical=DecisionSlots.model_validate_json(_slots_json(revisions="two_rounds")),
            thorough=DecisionSlots.model_validate_json(_slots_json(revisions="two_rounds")),
        )
        analysis = ForkEngine(top_n=3).analyze(builders, stability_check=stability)
        self.assertEqual(analysis.forks, [])
        self.assertIn("revisions", analysis.filtered_noise_slots)


class TestForksEndpointAndUI(unittest.TestCase):
    def test_forks_route_and_ui_tab(self):
        captured: list[dict] = []
        lock = threading.Lock()
        role_outputs = {
            "lean": _slots_json(ordering_payment="enquiry_form"),
            "typical": _slots_json(ordering_payment="enquiry_form", admin_editing="basic_cms"),
            "thorough": _slots_json(
                ordering_payment="full_checkout",
                admin_editing="custom_dashboard",
                user_accounts="member_portal",
            ),
        }
        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: _RoleRoutingClient(role_outputs, captured, lock),
        )
        app = create_app({"TESTING": True}, llm_provider=provider)
        client = app.test_client()
        client.post("/api/auth/login", json=DEMO_ACCOUNT)

        html = client.get("/").get_data(as_text=True)
        self.assertIn('data-tab="forks"', html)
        self.assertIn("hourly-rate-input", html)
        self.assertIn("forks-list", html)
        self.assertIn("append-forks-btn", html)

        bad_resp = client.post("/api/forks", json={"sanitized_text": "   "})
        self.assertEqual(bad_resp.status_code, 400)

        resp = client.post(
            "/api/forks",
            json={
                "message": "Need a 5-page clinic website with enquiry form. Email maya@clinic.in.",
                "hourly_rate": 125,
                "confirmed": [
                    {
                        "topic": "Website Scope",
                        "summary": "5-page clinic website",
                        "quote": "5-page clinic website",
                        "quote_verified": True,
                        "is_deliverable": True,
                    }
                ],
                "unclear": [],
                "missing": [],
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["domain"], "digital_web")
        self.assertEqual(data["hourly_rate"], 125.0)
        self.assertEqual(len(data["forks"]), 3)
        self.assertEqual(data["forks"][0]["slot"], "admin_editing")
        self.assertEqual(data["forks"][0]["cost_swing"], 2250.0)
        self.assertNotIn("maya@clinic.in", json.dumps(captured))

    def test_cake_order_generates_product_order_forks_in_inr(self):
        captured: list[dict] = []
        lock = threading.Lock()
        role_outputs = {
            "lean": _slots_json(
                ordering_payment="enquiry_form",   # WhatsApp + 50% UPI advance (1h)
                admin_editing="static_code",       # Standard recipe (0.5h)
                page_count="small_3_5",            # 2 kg two-tier (4.5h)
                booking_scheduling="none",         # Bakery counter pickup only (0h)
            ),
            "typical": _slots_json(
                ordering_payment="enquiry_form",
                admin_editing="basic_cms",         # Add eggless / gluten-free batch (2h)
                page_count="small_3_5",
                booking_scheduling="request_callback",
            ),
            "thorough": _slots_json(
                ordering_payment="full_checkout",  # Full online checkout & UPI/card (4h)
                admin_editing="custom_dashboard",  # Cupcakes + eggless/gluten-free (4.5h)
                page_count="medium_6_10",          # 2.5-3 kg two-tier (7h)
                booking_scheduling="live_calendar",  # Chilled van delivery (3h)
            ),
        }
        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: _RoleRoutingClient(role_outputs, captured, lock),
        )
        app = create_app({"TESTING": True}, llm_provider=provider)
        client = app.test_client()
        client.post("/api/auth/login", json=DEMO_ACCOUNT)

        html = client.get("/").get_data(as_text=True)
        self.assertIn("₹/hr", html)
        self.assertIn('value="1000"', html)

        resp = client.post(
            "/api/forks",
            json={
                "message": (
                    "Need a 2 kg two-tier vanilla sponge cake with buttercream for Saturday 6:00 PM IST. "
                    "Not sure about cupcakes or an eggless 500g option. WhatsApp +91 98765 43210."
                ),
                "confirmed": [
                    {
                        "topic": "Cake Base",
                        "summary": "2 kg two-tier vanilla sponge with buttercream",
                        "quote": "2 kg two-tier vanilla sponge with buttercream",
                        "quote_verified": True,
                        "is_deliverable": True,
                    }
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["domain"], "product_order")
        self.assertEqual(data["hourly_rate"], 1000.0)
        self.assertNotIn("98765", json.dumps(captured))

        fork_labels = [f["slot_label"] for f in data["forks"]]
        self.assertIn("Dietary & Add-On Options", fork_labels)
        self.assertIn("Order & Payment Flow", fork_labels)
        self.assertIn("Pickup & Delivery (IST)", fork_labels)
        # No website hosting/CMS jargon in cake order labels
        combined_labels = " ".join(
            f"{f['slot_label']} {f['option_a']['label']} {f['option_b']['label']}"
            for f in data["forks"]
        ).lower()
        self.assertNotIn("hosting", combined_labels)
        self.assertNotIn("cms", combined_labels)
        self.assertIn("upi", combined_labels)
        self.assertIn("eggless", combined_labels)

    def test_forks_grounded_in_step2_items_exclude_unmentioned_slots_and_sync_remaining(self):
        role_outputs = {
            "lean": _slots_json(
                admin_editing="static_code",
                booking_scheduling="none",
                hosting_domain="client_managed",  # Unmentioned packaging slot
                languages="single_language",      # Unmentioned language slot
            ),
            "typical": _slots_json(
                admin_editing="basic_cms",
                booking_scheduling="request_callback",
                hosting_domain="managed_setup",
                languages="bilingual",
            ),
            "thorough": _slots_json(
                admin_editing="custom_dashboard",
                booking_scheduling="live_calendar",
                hosting_domain="enterprise_ci_cd",
                languages="multi_region",
            ),
        }
        captured: list[dict] = []
        lock = threading.Lock()
        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: _RoleRoutingClient(role_outputs, captured, lock),
        )
        app = create_app({"TESTING": True}, llm_provider=provider)
        client = app.test_client()

        resp = client.post(
            "/api/forks",
            json={
                "message": (
                    "Need a 2 kg cake for Saturday 6 PM IST. Not sure about 12 cupcakes or "
                    "an eggless 500g option. Confirm pickup vs delivery."
                ),
                "confirmed": [
                    {
                        "topic": "Cake Weight",
                        "summary": "2 kg cake",
                        "quote": "2 kg cake",
                        "quote_verified": True,
                    }
                ],
                "unclear": [
                    {
                        "topic": "Cupcakes & Eggless",
                        "summary": "Cupcakes and eggless 500g option undecided",
                        "question": "Do you want 12 cupcakes or the eggless 500g cake?",
                        "quote": "12 cupcakes or an eggless 500g option",
                        "quote_verified": True,
                    }
                ],
                "missing": [
                    {
                        "topic": "Pickup vs Delivery",
                        "summary": "Delivery or pickup not specified",
                        "question": "Will you pick up at the bakery or need local delivery?",
                        "quote": None,
                        "quote_verified": False,
                    },
                    {
                        "topic": "Theme Colors",
                        "summary": "No cake color palette specified",
                        "question": "Which frosting colors would you like?",
                        "quote": None,
                        "quote_verified": False,
                    },
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()

        fork_slots = [f["slot"] for f in data["forks"]]
        # Only slots grounded in Unclear/Missing appear; packaging & languages do NOT appear.
        self.assertEqual(fork_slots, ["admin_editing", "booking_scheduling"])
        self.assertNotIn("hosting_domain", fork_slots)
        self.assertNotIn("languages", fork_slots)

        self.assertEqual(
            data["forks"][0]["decision_question"],
            "Do you want 12 cupcakes or the eggless 500g cake?",
        )
        self.assertEqual(data["forks"][0]["matched_source"], "unclear")
        self.assertEqual(
            data["forks"][1]["decision_question"],
            "Will you pick up at the bakery or need local delivery?",
        )
        self.assertEqual(data["forks"][1]["matched_source"], "missing")

        # Only Theme Colors remained unresolved without becoming a fork
        remaining_topics = [item["topic"] for item in data["remaining_unresolved_items"]]
        self.assertEqual(remaining_topics, ["Theme Colors"])

    def test_slot_normalization_coerces_nested_dicts_labels_and_domain_aliases(self):
        messy_payload = {
            "slots": {
                "ordering_payment": {"option": "WhatsApp + 50% UPI advance"},
                "user_accounts": {"selected": "none"},
                "admin_editing": "cupcakes and eggless 500g add-ons",
                "page_count": "2 kg two-tier cake",
                "booking_scheduling": {"value": "Scheduled IST pickup or local courier"},
                "content_owner": ["client-confirmed", "inscription"],
                "languages": "single-language",
                "hosting_domain": "standard bakery box",
                "revisions": "one round",
                "acceptance_criteria": True,
            }
        }
        normalized = normalize_builder_slots(
            messy_payload, domain="product_order", role="typical"
        )
        self.assertEqual(normalized.ordering_payment, "enquiry_form")
        self.assertEqual(normalized.user_accounts, "none")
        self.assertEqual(normalized.admin_editing, "custom_dashboard")
        self.assertEqual(normalized.page_count, "small_3_5")
        self.assertEqual(normalized.booking_scheduling, "request_callback")
        self.assertEqual(normalized.content_owner, "client_supplied")
        self.assertEqual(normalized.languages, "single_language")
        self.assertEqual(normalized.hosting_domain, "client_managed")
        self.assertEqual(normalized.revisions, "one_round")
        self.assertEqual(normalized.acceptance_criteria, "checklist_qa")

    def test_slot_normalization_fills_missing_slots_and_maps_fuzzy_keys(self):
        from services.builder_agents import _extract_json_object

        fenced = (
            "Here is the JSON:\n```json\n"
            + json.dumps(
                {
                    "Order & Payment Flow": "WhatsApp + 50% UPI advance",
                    "Dietary & Add-On Options": "eggless batch",
                }
            )
            + "\n```"
        )
        extracted = json.loads(_extract_json_object(fenced))
        normalized = normalize_builder_slots(
            extracted, domain="product_order", role="typical"
        )
        self.assertEqual(normalized.ordering_payment, "enquiry_form")
        self.assertEqual(normalized.admin_editing, "basic_cms")
        # Omitted slots filled cleanly with safe role defaults
        self.assertEqual(normalized.revisions, "two_rounds")
        self.assertEqual(normalized.acceptance_criteria, "checklist_qa")

    def test_rate_limit_retry_partial_builders_and_deterministic_fallback(self):
        attempts = {"count": 0}

        class _RateLimitThenSuccessCompletions:
            def create(self, **kwargs):
                attempts["count"] += 1
                if attempts["count"] == 1:
                    raise RuntimeError("Error code: 429 - Too Many Requests")
                return SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content=_slots_json()))]
                )

        class _FlakyClient:
            def __init__(self):
                self.chat = SimpleNamespace(completions=_RateLimitThenSuccessCompletions())

        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "", "", ""),
            client_factory=lambda *_: _FlakyClient(),
            rate_limit_retries=1,
            retry_backoff_seconds=0.0,
        )
        res = provider.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(attempts["count"], 2)
        self.assertEqual(res.provider, "primary")

        # 2 of 3 builders succeed (typical fails) -> still computes valid forks (HTTP 200)
        partial_outputs = {
            "lean": _slots_json(admin_editing="static_code", ordering_payment="enquiry_form"),
            "typical": "invalid non-json response",
            "thorough": _slots_json(
                admin_editing="custom_dashboard",
                ordering_payment="full_checkout",
            ),
        }
        captured: list[dict] = []
        lock = threading.Lock()
        partial_provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "https://f/v1", "k2", "m2"),
            client_factory=lambda *_: _RoleRoutingClient(partial_outputs, captured, lock),
        )
        partial_app = create_app({"TESTING": True}, llm_provider=partial_provider)
        partial_client = partial_app.test_client()
        partial_resp = partial_client.post(
            "/api/forks",
            json={
                "message": "Need a 2 kg cake; undecided on cupcakes/eggless and UPI payment.",
                "unclear": [
                    {
                        "topic": "Cupcakes & Eggless",
                        "summary": "Cupcakes/eggless undecided",
                        "question": "Do you want 12 cupcakes or eggless option?",
                        "quote": "cupcakes/eggless",
                        "quote_verified": True,
                    }
                ],
                "missing": [
                    {
                        "topic": "Payment Flow",
                        "summary": "Payment method missing",
                        "question": "How would you like to confirm advance payment?",
                        "quote": None,
                        "quote_verified": False,
                    }
                ],
            },
        )
        self.assertEqual(partial_resp.status_code, 200)
        partial_data = partial_resp.get_json()
        self.assertEqual(partial_data["fallback_mode"], "partial_builders")
        self.assertEqual(len(partial_data["forks"]), 2)

        # All 3 builders fail -> deterministic fallback produces valid fork cards from Unclear/Missing
        class _BadCompletions:
            def create(self, **kwargs):
                raise RuntimeError("Error code: 429 - Too Many Requests")

        class _BadClient:
            def __init__(self):
                self.chat = SimpleNamespace(completions=_BadCompletions())

        bad_provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "https://f/v1", "k2", "m2"),
            client_factory=lambda *_: _BadClient(),
        )
        app = create_app({"TESTING": True}, llm_provider=bad_provider)
        client = app.test_client()

        resp = client.post(
            "/api/forks",
            json={
                "message": "Need a 2 kg cake for Saturday 6 PM IST. Not sure about cupcakes.",
                "unclear": [
                    {
                        "topic": "Cupcakes & Eggless",
                        "summary": "Cupcakes undecided",
                        "question": "Do you want 12 matching cupcakes?",
                        "quote": "Not sure about cupcakes",
                        "quote_verified": True,
                    }
                ],
                "missing": [
                    {
                        "topic": "Delivery vs Pickup",
                        "summary": "Pickup or delivery unspecified",
                        "question": "Bakery pickup or doorstep delivery?",
                        "quote": None,
                        "quote_verified": False,
                    }
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["fallback_mode"], "deterministic")
        self.assertEqual(data["domain"], "product_order")
        self.assertGreaterEqual(len(data["forks"]), 2)
        self.assertEqual(data["forks"][0]["decision_question"], "Do you want 12 matching cupcakes?")

    def test_unanimous_builders_still_synthesize_forks_when_unclear_or_missing_exist(self):
        from services.schemas import MissingItem, UnclearItem

        unanimous = DecisionSlots.model_validate_json(_slots_json())
        builders = BuilderRunResult(
            lean=unanimous,
            typical=unanimous,
            thorough=unanimous,
            domain="product_order",
        )
        unclear = [
            UnclearItem(
                topic="Cupcakes & Eggless",
                summary="Cupcakes and eggless 500g undecided",
                question="Do you want 12 cupcakes or the eggless 500g option?",
                quote="cupcakes or eggless 500g",
                quote_verified=True,
            )
        ]
        missing = [
            MissingItem(
                topic="Pickup vs Delivery",
                summary="Fulfillment method not given",
                question="Will you pick up or need doorstep delivery?",
                quote=None,
                quote_verified=False,
            )
        ]

        analysis = ForkEngine(top_n=3).analyze(
            builders,
            unclear=unclear,
            missing=missing,
            hourly_rate=1000.0,
            domain="product_order",
        )
        self.assertGreaterEqual(len(analysis.forks), 2)
        self.assertEqual(analysis.forks[0].decision_question, unclear[0].question)
        self.assertEqual(analysis.forks[1].decision_question, missing[0].question)

    def test_builder_uses_temp_zero_and_forks_cache_respects_bypass_cache(self):
        import tempfile
        from pathlib import Path

        captured: list[dict] = []
        lock = threading.Lock()
        call_counts = {"calls": 0}

        class _CountingRoleCompletions:
            def create(self, **kwargs):
                system_msg = kwargs["messages"][0]["content"]
                role = "lean"
                if "TYPICAL BUILDER" in system_msg:
                    role = "typical"
                elif "THOROUGH BUILDER" in system_msg:
                    role = "thorough"

                with lock:
                    call_counts["calls"] += 1
                    captured.append({"role": role, **kwargs})

                opt = "enquiry_form" if role != "thorough" else "full_checkout"
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(content=_slots_json(ordering_payment=opt))
                        )
                    ]
                )

        class _CountingClient:
            def __init__(self):
                self.chat = SimpleNamespace(completions=_CountingRoleCompletions())

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "forks_cache.db"
            provider = LLMProvider(
                primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
                fallback=ProviderEndpoint("fallback", "", "", ""),
                client_factory=lambda *_: _CountingClient(),
            )
            app = create_app(
                {"TESTING": True, "DATABASE_URL": f"sqlite:///{db_path}"},
                llm_provider=provider,
            )
            client = app.test_client()

            payload = {
                "message": "Need a 5-page clinic site. WhatsApp +91 98765 43210.",
                "unclear": [
                    {
                        "topic": "Payment Flow",
                        "summary": "Payment unspecified",
                        "question": "Online payment or enquiry form?",
                        "quote": "Need a 5-page clinic site.",
                        "quote_verified": True,
                    }
                ],
                "missing": [],
            }

            r1 = client.post("/api/forks", json=payload)
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(call_counts["calls"], 3)
            for item in captured:
                self.assertEqual(item["temperature"], 0.0)
                self.assertEqual(item["seed"], 42)

            # Repeat with equivalent whitespace variation -> cache hit (0 new LLM calls)
            r2 = client.post(
                "/api/forks",
                json={
                    **payload,
                    "message": "Need a 5-page clinic site.   WhatsApp +91 98765 43210.\n",
                },
            )
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r2.get_json(), r1.get_json())
            self.assertEqual(call_counts["calls"], 3)

            # Explicit Re-run (`bypass_cache: True`) invokes builders again cleanly
            r3 = client.post("/api/forks", json={**payload, "bypass_cache": True})
            self.assertEqual(r3.status_code, 200)
            self.assertEqual(call_counts["calls"], 6)

    def test_product_order_compact_previews_have_zero_website_copy_leaks(self):
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node runtime unavailable")

        product_cases = []
        for slot, options in EFFORT_TABLES_BY_DOMAIN["product_order"].items():
            for opt_key, meta in options.items():
                product_cases.append(
                    {
                        "slot": slot,
                        "slot_label": SLOT_LABELS_BY_DOMAIN["product_order"][slot],
                        "option": opt_key,
                        "label": meta.label,
                        "hours": meta.hours,
                        "cost": meta.hours * 1000.0,
                    }
                )

        script = r"""
const fs = require("fs");
const vm = require("vm");
function makeNode(tag) {
  const node = {
    tagName: tag.toUpperCase(),
    className: "",
    _text: "",
    children: [],
    append(...kids) { for (const k of kids) this.appendChild(k); },
    appendChild(k) { this.children.push(k); return k; },
    addEventListener() {},
    querySelectorAll() { return []; },
    get classList() { return { add() {}, remove() {}, toggle() {} }; },
    set textContent(v) { this._text = String(v ?? ""); },
    get textContent() {
      return this._text + this.children.map((c) => c.textContent).join(" ");
    },
    set innerHTML(v) { if (!v) { this.children = []; this._text = ""; } },
  };
  return node;
}
const ctx = {
  window: {},
  document: { createElement: makeNode },
  console,
};
ctx.window = ctx;
vm.runInNewContext(fs.readFileSync("static/js/fork_previews.js", "utf8"), ctx);
const cases = JSON.parse(process.argv[1]);
const outputs = cases.map((c) => {
  const box = makeNode("div");
  const fork = {
    slot: c.slot,
    slot_label: c.slot_label,
    option_a: { option: c.option, label: c.label, hours: c.hours, cost: c.cost },
    option_b: { option: c.option, label: c.label, hours: c.hours, cost: c.cost },
  };
  ctx.BriefReadyPreviews.renderCompactPreview(
    box,
    fork,
    "a",
    { domain: "product_order", projectTitle: "Aarav 30th Birthday Cake Order" },
    () => {}
  );
  return { slot: c.slot, option: c.option, text: box.textContent };
});
process.stdout.write(JSON.stringify(outputs));
"""
        proc = subprocess.run(
            [node_bin, "-e", script, json.dumps(product_cases)],
            cwd=str(Path(__file__).resolve().parent.parent),
            capture_output=True,
            text=True,
            check=True,
        )
        rendered = json.loads(proc.stdout)
        self.assertEqual(len(rendered), len(product_cases))

        forbidden_terms = ("page", "architecture", "catalog", "cms", "seo", "hosting", "browser", "uat")
        by_key = {(item["slot"], item["option"]): item["text"] for item in rendered}
        for (slot, option), text in by_key.items():
            lowered = text.lower()
            for term in forbidden_terms:
                self.assertNotIn(
                    term,
                    lowered,
                    f"Website copy '{term}' leaked into product_order preview ({slot}/{option}): {text}",
                )

        self.assertIn(
            "Multi-tier centerpiece cake plus coordinated dessert table items for larger gatherings.",
            by_key[("page_count", "large_10_plus")],
        )
        self.assertIn(
            "Final weight, piping text, and allergen label photo sent on WhatsApp before dispatch.",
            by_key[("acceptance_criteria", "visual_signoff")],
        )
        self.assertIn(
            "In-person cake tasting sign-off plus careful placement check at the venue.",
            by_key[("acceptance_criteria", "full_uat_accessibility")],
        )


if __name__ == "__main__":
    unittest.main()
