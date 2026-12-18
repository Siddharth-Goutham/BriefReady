from __future__ import annotations

import json
import re
import secrets
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from werkzeug.security import check_password_hash, generate_password_hash

from services.db_adapter import DatabaseBackend
from services.share_store import IST_TZ, ShareStore, _utc_and_ist_timestamp

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

DEMO_WORKSPACE_TOKEN = "demo-workspace-briefready"
DEMO_ACCOUNT = {
    "email": "demo@briefready.in",
    "password": "DemoUser123",
}

DEMO_SENT_SLUG = "demo-mehta-ca-website"
DEMO_LOCKED_SLUG = "demo-aarav-birthday-cake"

PLAN_CATALOG: dict[str, dict[str, Any]] = {
    "starter": {
        "tier": "starter",
        "name": "Starter",
        "price_inr": 0,
        "amount_paise": 0,
        "monthly_limit": 3,
        "features": [
            "Up to 3 briefs/month",
            "PII masking & Quote Gate",
            "Parallel A/B forks",
            "/share/<slug> client lock link",
        ],
    },
    "pro": {
        "tier": "pro",
        "name": "Pro",
        "price_inr": 199,
        "amount_paise": 19900,
        "monthly_limit": None,
        "features": [
            "Unlimited briefs/month",
            "Multi-client history",
            "Branded PDF export",
            "WhatsApp summary & inline custom fork editor",
        ],
    },
    "studio": {
        "tier": "studio",
        "name": "Studio",
        "price_inr": 499,
        "amount_paise": 49900,
        "monthly_limit": None,
        "features": [
            "Everything in Pro",
            "Domain scoping templates",
            "Studio branding on exports",
        ],
    },
}

DOMAIN_TEMPLATES: dict[str, dict[str, Any]] = {
    "web_app": {
        "id": "web_app",
        "label": "Web / App Development",
        "domain": "digital_web",
        "default_hourly_rate": 1200,
        "placeholder": (
            "Example: Hi! We need a responsive web app for our clinic/storefront with clean landing pages, "
            "user login, enquiry/booking flow, and Razorpay checkout within 3 weeks. Budget around ₹55,000..."
        ),
        "helper_text": "Tuned for responsive pages, auth/CMS forks, and payment scope.",
        "hints": [
            "Starter forks: Auth & Accounts, Admin CMS, Payments & Hosting",
            "Checklist focus: Responsive UI, staging link, repository handover",
        ],
    },
    "design_branding": {
        "id": "design_branding",
        "label": "Design / Branding",
        "domain": "digital_web",
        "default_hourly_rate": 1500,
        "placeholder": (
            "Example: Looking for a complete brand identity refresh—logo variations, typography & colour guide, "
            "5 packaging labels, and Figma social templates before our launch on the 25th. Budget ₹40,000..."
        ),
        "helper_text": "Tuned for brand concepts, packaging labels, and source file handover.",
        "hints": [
            "Starter forks: Concept Count (2 vs 4), Motion/Social Kit, Source Files (Figma/AI)",
            "Checklist focus: Print/web exports, brand book PDF, included revision rounds",
        ],
    },
    "custom_orders": {
        "id": "custom_orders",
        "label": "Custom Orders / Events",
        "domain": "product_order",
        "default_hourly_rate": 800,
        "placeholder": (
            "Example: Need 60 custom corporate gift hampers & dessert boxes for our Bengaluru team offsite on 18 Nov "
            "(delivery 2:00 PM IST). Eggless/veg options and branded ribbon tags please. Budget around ₹35,000..."
        ),
        "helper_text": "Tuned for unit quantities, dietary/spec variants, and IST delivery slots.",
        "hints": [
            "Starter forks: Customization Tier, Premium Packaging, Rush Delivery / Setup",
            "Checklist focus: Exact unit/guest count, dietary/material specs, delivery slot",
        ],
    },
    "consulting": {
        "id": "consulting",
        "label": "Consulting",
        "domain": "digital_web",
        "default_hourly_rate": 2000,
        "placeholder": (
            "Example: Seeking a 4-week product & operations audit for our B2B team—stakeholder discovery calls, "
            "funnel teardown, SOP playbook, and a 30-day rollout roadmap starting Monday IST..."
        ),
        "helper_text": "Tuned for discovery workshops, SOP playbooks, and retainer options.",
        "hints": [
            "Starter forks: Async Audit vs Live Workshops, SOP Depth, Post-Audit Retainer",
            "Checklist focus: Stakeholder availability, analytics access, weekly readout",
        ],
    },
}

_FORK_SLOT_RE = re.compile(r"[^a-z0-9_]+")


def _current_year_month() -> str:
    return datetime.now(IST_TZ).strftime("%Y-%m")


class QuotaExceededError(Exception):
    """Raised when a Starter workspace exceeds its monthly brief quota."""

    def __init__(self, billing: dict[str, Any]) -> None:
        self.billing = billing
        super().__init__(
            "Starter plan limit reached (3/3 briefs used this month). Upgrade to Pro (₹199/mo) for unlimited briefs."
        )


def _build_demo_seed_specs() -> list[dict[str, Any]]:
    """Return 3 realistic, quote-verified sample briefs (Draft, Sent to Client, Client Locked)."""
    dental_msg = (
        "Hi! We are opening a second branch of SmileCraft Dental in Koramangala, Bengaluru and need a clean 4-page clinic website live in 3 weeks.\n"
        "Must-haves: doctor profiles, treatment list, mobile-friendly layout, and a simple callback request form for IST clinic hours (10 AM - 7 PM IST).\n"
        "Maybe add online slot booking or WhatsApp reminders later if budget stays under ₹35,000.\n"
        "Reach me at [EMAIL_MASKED] or [PHONE_MASKED]."
    )
    dental_confirmed = [
        {
            "topic": "Website Scope",
            "summary": "Clean 4-page clinic website for SmileCraft Dental (Koramangala branch).",
            "quote": "4-page clinic website",
            "quote_verified": True,
            "is_deliverable": True,
        },
        {
            "topic": "Core Pages & UX",
            "summary": "Doctor profiles, treatment list, and mobile-friendly layout.",
            "quote": "doctor profiles, treatment list, mobile-friendly layout",
            "quote_verified": True,
            "is_deliverable": True,
        },
        {
            "topic": "Callback Form",
            "summary": "Simple callback request form aligned to clinic hours (10 AM - 7 PM IST).",
            "quote": "simple callback request form for IST clinic hours (10 AM - 7 PM IST)",
            "quote_verified": True,
            "is_deliverable": True,
        },
        {
            "topic": "Launch Timeline",
            "summary": "Go-live target within 3 weeks.",
            "quote": "3 weeks",
            "quote_verified": True,
            "is_deliverable": False,
        },
    ]
    dental_unclear = [
        {
            "topic": "Scheduling Upgrade",
            "summary": "Client unsure whether to include live online slot booking or WhatsApp reminders in Phase 1.",
            "question": "Should Phase 1 use the IST callback form only, or include live slot booking and WhatsApp reminders?",
            "quote": "Maybe add online slot booking or WhatsApp reminders later",
            "quote_verified": True,
        },
        {
            "topic": "Budget Ceiling",
            "summary": "₹35,000 budget target mentioned conditionally for Phase 1 scope.",
            "question": "Is ₹35,000 a firm ceiling for Phase 1, or flexible if live slot booking is added?",
            "quote": "if budget stays under ₹35,000",
            "quote_verified": True,
        },
    ]
    dental_missing = [
        {
            "topic": "Domain & Hosting",
            "summary": "No details on existing domain registrar or hosting access.",
            "question": "Do you already have a domain and hosting account, or should we set up managed hosting?",
            "quote": None,
            "quote_verified": False,
            "downgraded_from": None,
        },
        {
            "topic": "Doctor Bios & Photos",
            "summary": "Unclear whether doctor bios, treatment copy, and clinic photos are ready.",
            "question": "Will your team provide final doctor bios and clinic photos before week 2?",
            "quote": None,
            "quote_verified": False,
            "downgraded_from": None,
        },
    ]
    dental_draft = (
        "PROJECT BRIEF: Koramangala Dental Clinic Website\n\n"
        "CONFIRMED SCOPE\n"
        "• Website Scope: Clean 4-page clinic website for SmileCraft Dental (Koramangala).\n"
        "• Core Pages & UX: Doctor profiles, treatment list, mobile-friendly layout.\n"
        "• Callback Form: Simple callback request form for IST clinic hours (10 AM - 7 PM IST).\n"
        "• Launch Timeline: 3 weeks.\n\n"
        "TO BE CONFIRMED\n"
        "• Scheduling Upgrade: Confirm callback form vs. live slot booking (target budget ₹35,000).\n"
        "• Domain & Hosting: Confirm registrar access or managed setup.\n"
        "• Doctor Bios & Photos: Confirm content delivery schedule."
    )
    dental_forks = {
        "domain": "digital_web",
        "hourly_rate": 1000.0,
        "forks": [
            {
                "rank": 1,
                "slot": "booking_scheduling",
                "slot_label": "Booking & Scheduling",
                "decision_question": "Should Phase 1 use a callback request form or live appointment slot booking?",
                "matched_source": "unclear",
                "matched_topic": "Scheduling Upgrade",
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
            },
            {
                "rank": 2,
                "slot": "content_owner",
                "slot_label": "Content Ownership",
                "decision_question": "Who prepares doctor bios and treatment descriptions?",
                "matched_source": "missing",
                "matched_topic": "Doctor Bios & Photos",
                "option_a": {
                    "option": "client_supplied",
                    "label": "Client supplies final copy",
                    "hours": 1.0,
                    "cost": 1000.0,
                    "builders": ["lean"],
                },
                "option_b": {
                    "option": "collaborative_polish",
                    "label": "Client draft + light editing",
                    "hours": 6.0,
                    "cost": 6000.0,
                    "builders": ["typical", "thorough"],
                },
                "hours_swing": 5.0,
                "cost_swing": 5000.0,
                "included": True,
            },
            {
                "rank": 3,
                "slot": "hosting_domain",
                "slot_label": "Hosting & Domain",
                "decision_question": "Will your team manage hosting or should we handle SSL, DNS, and deployment?",
                "matched_source": "missing",
                "matched_topic": "Domain & Hosting",
                "option_a": {
                    "option": "client_managed",
                    "label": "Client-managed domain & host",
                    "hours": 1.0,
                    "cost": 1000.0,
                    "builders": ["lean"],
                },
                "option_b": {
                    "option": "managed_setup",
                    "label": "Managed hosting, SSL & DNS setup",
                    "hours": 4.0,
                    "cost": 4000.0,
                    "builders": ["typical", "thorough"],
                },
                "hours_swing": 3.0,
                "cost_swing": 3000.0,
                "included": True,
            },
        ],
        "unstated_consensus_missing": [],
        "remaining_unresolved_items": [],
        "filtered_noise_slots": [],
        "fallback_mode": "none",
    }

    ca_msg = (
        "Namaste! Quick brief before our call tomorrow at 11:00 AM IST:\n"
        "We need to refresh our Bengaluru CA firm's website (Mehta & Kulkarni Associates) before the March GST season (target: 4 weeks).\n"
        "Must-haves: clean homepage, 3 service pages, a simple consultation enquiry form, and mobile readability.\n"
        "Nice-to-have later: client document portal login and tax updates blog (skip for Phase 1 if budget gets tight around ₹40,000).\n"
        "You can reach me at [EMAIL_MASKED] or [PHONE_MASKED]."
    )
    ca_confirmed = [
        {
            "topic": "Core Pages",
            "summary": "Clean homepage and 3 service pages for Mehta & Kulkarni Associates.",
            "quote": "clean homepage, 3 service pages",
            "quote_verified": True,
            "is_deliverable": True,
        },
        {
            "topic": "Lead Capture",
            "summary": "Simple consultation enquiry form with mobile readability.",
            "quote": "simple consultation enquiry form, and mobile readability",
            "quote_verified": True,
            "is_deliverable": True,
        },
        {
            "topic": "Delivery Target",
            "summary": "Launch before March GST season in 4 weeks.",
            "quote": "target: 4 weeks",
            "quote_verified": True,
            "is_deliverable": False,
        },
    ]
    ca_unclear = [
        {
            "topic": "Client Document Portal",
            "summary": "Marked nice-to-have later if Phase 1 budget tightens around ₹40,000.",
            "question": "Should Phase 1 skip the client document portal login, or include a lightweight guest link?",
            "quote": "client document portal login and tax updates blog (skip for Phase 1 if budget gets tight around ₹40,000)",
            "quote_verified": True,
        },
    ]
    ca_missing = [
        {
            "topic": "Service Page Copy",
            "summary": "Unclear who writes the GST/ITR service descriptions.",
            "question": "Will your partners share draft copy for the 3 service pages, or should we polish it?",
            "quote": None,
            "quote_verified": False,
            "downgraded_from": None,
        },
    ]
    ca_draft = (
        "PROJECT BRIEF: Mehta & Kulkarni CA Firm Website\n\n"
        "CONFIRMED SCOPE\n"
        "• Core Pages: Clean homepage + 3 service pages.\n"
        "• Lead Capture: Simple consultation enquiry form with mobile readability.\n"
        "• Delivery Target: 4 weeks before March GST season.\n\n"
        "OPEN DECISIONS SENT TO CLIENT\n"
        "• User Accounts: No login vs. lightweight guest confirmation link.\n"
        "• Admin & Editing: Developer-managed updates vs. simple CMS for tax updates.\n"
        "• Content Ownership: Partner-supplied copy vs. collaborative polish."
    )
    ca_forks = {
        "domain": "digital_web",
        "hourly_rate": 1000.0,
        "forks": [
            {
                "rank": 1,
                "slot": "user_accounts",
                "slot_label": "User Accounts",
                "decision_question": "Keep Phase 1 public without logins, or add a guest document confirmation link?",
                "matched_source": "unclear",
                "matched_topic": "Client Document Portal",
                "option_a": {
                    "option": "none",
                    "label": "No user accounts",
                    "hours": 0.0,
                    "cost": 0.0,
                    "builders": ["lean", "typical"],
                },
                "option_b": {
                    "option": "guest_checkout",
                    "label": "Guest confirmation link",
                    "hours": 5.0,
                    "cost": 5000.0,
                    "builders": ["thorough"],
                },
                "hours_swing": 5.0,
                "cost_swing": 5000.0,
                "included": True,
            },
            {
                "rank": 2,
                "slot": "admin_editing",
                "slot_label": "Admin & Editing",
                "decision_question": "Do you need a self-serve CMS for tax updates, or developer-managed edits?",
                "matched_source": "unclear",
                "matched_topic": "Client Document Portal",
                "option_a": {
                    "option": "static_code",
                    "label": "Developer-managed updates",
                    "hours": 2.0,
                    "cost": 2000.0,
                    "builders": ["lean"],
                },
                "option_b": {
                    "option": "basic_cms",
                    "label": "Simple CMS / page editor",
                    "hours": 8.0,
                    "cost": 8000.0,
                    "builders": ["typical", "thorough"],
                },
                "hours_swing": 6.0,
                "cost_swing": 6000.0,
                "included": True,
            },
            {
                "rank": 3,
                "slot": "content_owner",
                "slot_label": "Content Ownership",
                "decision_question": "Will partners provide final GST/ITR text, or do you want editorial polish?",
                "matched_source": "missing",
                "matched_topic": "Service Page Copy",
                "option_a": {
                    "option": "client_supplied",
                    "label": "Client supplies final copy",
                    "hours": 1.0,
                    "cost": 1000.0,
                    "builders": ["lean"],
                },
                "option_b": {
                    "option": "collaborative_polish",
                    "label": "Client draft + light editing",
                    "hours": 6.0,
                    "cost": 6000.0,
                    "builders": ["typical", "thorough"],
                },
                "hours_swing": 5.0,
                "cost_swing": 5000.0,
                "included": True,
            },
        ],
        "unstated_consensus_missing": [],
        "remaining_unresolved_items": [],
        "filtered_noise_slots": [],
        "fallback_mode": "none",
    }

    cake_msg = (
        "Hi! Need a custom 2 kg two-tier birthday cake for next Saturday at 6:00 PM IST—vanilla sponge with mango filling and light buttercream.\n"
        "Feeds around 25 guests, maybe 30 if cousins join from Pune. Can you pipe 'Happy 30th Aarav' on top in dark teal?\n"
        "Not sure yet about 12 matching cupcakes or an eggless 500g option for grandparents, still checking with family.\n"
        "WhatsApp me at [PHONE_MASKED] or email [EMAIL_MASKED] to confirm UPI advance and pickup/delivery!"
    )
    cake_confirmed = [
        {
            "topic": "Cake Base & Weight",
            "summary": "2 kg two-tier vanilla sponge cake with mango filling and light buttercream.",
            "quote": "2 kg two-tier birthday cake for next Saturday at 6:00 PM IST—vanilla sponge with mango filling and light buttercream",
            "quote_verified": True,
            "is_deliverable": True,
        },
        {
            "topic": "Cake Inscription",
            "summary": "Piped dark teal inscription: 'Happy 30th Aarav'.",
            "quote": "pipe 'Happy 30th Aarav' on top in dark teal",
            "quote_verified": True,
            "is_deliverable": True,
        },
    ]
    cake_unclear = [
        {
            "topic": "Cupcakes & Eggless Batch",
            "summary": "Client checking with family about 12 matching cupcakes and an eggless 500g option.",
            "question": "Should we include the 12 matching cupcakes and 500g eggless batch in the order?",
            "quote": "Not sure yet about 12 matching cupcakes or an eggless 500g option for grandparents",
            "quote_verified": True,
        },
    ]
    cake_missing = [
        {
            "topic": "Pickup vs. Delivery",
            "summary": "Fulfillment mode (bakery counter pickup vs. delivery) not yet chosen.",
            "question": "Would you prefer bakery counter pickup or chilled courier delivery before 6:00 PM IST?",
            "quote": None,
            "quote_verified": False,
            "downgraded_from": None,
        },
    ]
    cake_draft = (
        "PROJECT BRIEF: Aarav 30th Birthday Cake Order\n\n"
        "CONFIRMED SCOPE\n"
        "• Cake Base & Weight: 2 kg two-tier vanilla sponge with mango filling and light buttercream.\n"
        "• Cake Inscription: Pipe 'Happy 30th Aarav' in dark teal.\n\n"
        "CLIENT-LOCKED CHOICES\n"
        "• Dietary & Add-On Options: Cupcakes + eggless 500g add-on batch (4.5h / ₹4,500).\n"
        "• Order & Payment Flow: WhatsApp + 50% UPI advance (1h / ₹1,000).\n"
        "• Pickup & Delivery (IST): Bakery counter pickup at 5:30 PM IST (0h / ₹0)."
    )
    cake_forks = {
        "domain": "product_order",
        "hourly_rate": 1000.0,
        "forks": [
            {
                "rank": 1,
                "slot": "admin_editing",
                "slot_label": "Dietary & Add-On Options",
                "decision_question": "Do you want the standard 2 kg cake only, or add 12 cupcakes + 500g eggless batch?",
                "matched_source": "unclear",
                "matched_topic": "Cupcakes & Eggless Batch",
                "option_a": {
                    "option": "static_code",
                    "label": "Standard 2 kg cake only",
                    "hours": 0.5,
                    "cost": 500.0,
                    "builders": ["lean"],
                },
                "option_b": {
                    "option": "custom_dashboard",
                    "label": "Add 12 cupcakes + eggless 500g batch",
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
                "decision_question": "Confirm via WhatsApp + 50% UPI advance or full online checkout?",
                "matched_source": "missing",
                "matched_topic": "UPI Advance",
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
                "decision_question": "Pick up at the bakery counter or book a chilled delivery van?",
                "matched_source": "missing",
                "matched_topic": "Pickup vs. Delivery",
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
                "included": True,
            },
        ],
        "unstated_consensus_missing": [],
        "remaining_unresolved_items": [],
        "filtered_noise_slots": [],
        "fallback_mode": "none",
    }

    def _make_extraction_payload(
        title: str,
        msg: str,
        draft: str,
        confirmed: list[dict[str, Any]],
        unclear: list[dict[str, Any]],
        missing: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            "project_title": title,
            "brief_markdown": draft,
            "sanitized_text": msg,
            "extraction": {
                "project_title": title,
                "confirmed": confirmed,
                "unclear": unclear,
                "missing": missing,
            },
            "quote_gate": {
                "verified_count": len(confirmed) + len(unclear),
                "downgraded_count": 0,
                "rejected_count": 0,
                "events": [],
            },
            "guard": {
                "original_length": len(msg),
                "sanitized_length": len(msg),
                "emails_masked": 1,
                "phones_masked": 1,
            },
            "provider": "demo",
            "model": "demo-seed",
            "fallback_used": False,
            "primary_error": None,
            "cached": False,
        }

    return [
        {
            "brief_key": "demo-brief-draft",
            "status": "draft",
            "sort_order": 1,
            "project_title": "Koramangala Dental Clinic Website",
            "client_message": dental_msg,
            "brief_draft": dental_draft,
            "extraction_payload": _make_extraction_payload(
                "Koramangala Dental Clinic Website",
                dental_msg,
                dental_draft,
                dental_confirmed,
                dental_unclear,
                dental_missing,
            ),
            "fork_analysis": dental_forks,
            "hourly_rate": 1000.0,
            "domain": "digital_web",
            "share_slug": None,
        },
        {
            "brief_key": "demo-brief-sent",
            "status": "sent",
            "sort_order": 2,
            "project_title": "Mehta & Kulkarni CA Firm Website",
            "client_message": ca_msg,
            "brief_draft": ca_draft,
            "extraction_payload": _make_extraction_payload(
                "Mehta & Kulkarni CA Firm Website",
                ca_msg,
                ca_draft,
                ca_confirmed,
                ca_unclear,
                ca_missing,
            ),
            "fork_analysis": ca_forks,
            "hourly_rate": 1000.0,
            "domain": "digital_web",
            "share_slug": DEMO_SENT_SLUG,
        },
        {
            "brief_key": "demo-brief-locked",
            "status": "locked",
            "sort_order": 3,
            "project_title": "Aarav 30th Birthday Cake Order",
            "client_message": cake_msg,
            "brief_draft": cake_draft,
            "extraction_payload": _make_extraction_payload(
                "Aarav 30th Birthday Cake Order",
                cake_msg,
                cake_draft,
                cake_confirmed,
                cake_unclear,
                cake_missing,
            ),
            "fork_analysis": cake_forks,
            "hourly_rate": 1000.0,
            "domain": "product_order",
            "share_slug": DEMO_LOCKED_SLUG,
            "locked_choices": {
                "admin_editing": "option_b",
                "ordering_payment": "option_a",
                "booking_scheduling": "option_a",
            },
            "locked_client_note": "Please pack the eggless 500g batch separately. Pickup at 5:30 PM IST.",
        },
    ]


def _compute_pricing_summary(
    *,
    fork_analysis: dict[str, Any] | None,
    share_data: dict[str, Any] | None,
    hourly_rate: float,
) -> dict[str, Any] | None:
    if share_data and share_data.get("locked_at"):
        locked_hours = float(share_data.get("locked_total_hours") or 0.0)
        locked_cost = float(share_data.get("locked_total_cost") or 0.0)
        return {
            "mode": "locked",
            "min_hours": round(locked_hours, 2),
            "max_hours": round(locked_hours, 2),
            "min_cost": round(locked_cost, 2),
            "max_cost": round(locked_cost, 2),
        }

    forks = (fork_analysis or {}).get("forks") or []
    included = [
        f for f in forks if isinstance(f, dict) and f.get("included", True) is not False
    ]
    if not included:
        return None

    rate = float((fork_analysis or {}).get("hourly_rate") or hourly_rate or 1000.0)
    min_hours = 0.0
    max_hours = 0.0
    min_cost = 0.0
    max_cost = 0.0

    for fork in included:
        opt_a = fork.get("option_a") or {}
        opt_b = fork.get("option_b") or {}
        hrs_a = float(opt_a.get("hours") or 0.0)
        hrs_b = float(opt_b.get("hours") or 0.0)
        cost_a = float(opt_a["cost"]) if opt_a.get("cost") is not None else round(hrs_a * rate, 2)
        cost_b = float(opt_b["cost"]) if opt_b.get("cost") is not None else round(hrs_b * rate, 2)
        min_hours += min(hrs_a, hrs_b)
        max_hours += max(hrs_a, hrs_b)
        min_cost += min(cost_a, cost_b)
        max_cost += max(cost_a, cost_b)

    return {
        "mode": "range",
        "min_hours": round(min_hours, 2),
        "max_hours": round(max_hours, 2),
        "min_cost": round(min_cost, 2),
        "max_cost": round(max_cost, 2),
    }


@dataclass(frozen=True)
class WorkspaceBriefRecord:
    """Persisted workspace brief (Draft, Sent to Client, or Client Locked)."""

    brief_id: str
    workspace_token: str
    brief_key: str
    status: str
    project_title: str
    client_message: str
    brief_draft: str
    extraction_payload: dict[str, Any] | None
    fork_analysis: dict[str, Any] | None
    hourly_rate: float
    domain: str
    share_slug: str | None
    sort_order: int
    created_at: str
    updated_at: str
    checked_deliverables: dict[str, bool] | None = None
    share_data: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        effective_status = self.status
        if effective_status == "done":
            effective_status = "done"
        elif self.share_data and self.share_data.get("locked_at"):
            effective_status = "locked"
        elif self.share_slug and effective_status == "draft":
            effective_status = "sent"

        pricing_summary = _compute_pricing_summary(
            fork_analysis=self.fork_analysis,
            share_data=self.share_data,
            hourly_rate=self.hourly_rate,
        )

        return {
            "brief_id": self.brief_id,
            "workspace_token": self.workspace_token,
            "brief_key": self.brief_key,
            "status": effective_status,
            "project_title": self.project_title,
            "client_message": self.client_message,
            "brief_draft": self.brief_draft,
            "extraction_payload": self.extraction_payload,
            "fork_analysis": self.fork_analysis,
            "hourly_rate": self.hourly_rate,
            "domain": self.domain,
            "share_slug": self.share_slug,
            "share_path": f"/share/{self.share_slug}" if self.share_slug else None,
            "share_data": self.share_data,
            "checked_deliverables": self.checked_deliverables or {},
            "pricing_summary": pricing_summary,
            "sort_order": self.sort_order,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class DemoStore:
    """Idempotent SQLite/PostgreSQL store for demo workspace sessions and workspace briefs."""

    def __init__(
        self,
        db_path: str,
        *,
        share_store: ShareStore,
        pg_connect_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self.db_path = db_path
        self._share_store = share_store
        self._db = DatabaseBackend(db_path, pg_connect_factory=pg_connect_factory)
        self._init_schema()

    @contextmanager
    def _connect(self):
        with self._db.connect() as conn:
            yield conn

    def _init_schema(self) -> None:
        float_col = self._db.float_type
        current_ym = _current_year_month()
        with self._connect() as conn:
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS workspace_briefs (
                    brief_id TEXT PRIMARY KEY,
                    workspace_token TEXT NOT NULL,
                    brief_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    project_title TEXT NOT NULL,
                    client_message TEXT NOT NULL,
                    brief_draft TEXT NOT NULL,
                    extraction_json TEXT NOT NULL,
                    fork_analysis_json TEXT NOT NULL,
                    hourly_rate {float_col} NOT NULL,
                    domain TEXT NOT NULL,
                    share_slug TEXT,
                    checked_deliverables_json TEXT,
                    created_ym TEXT,
                    sort_order INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(workspace_token, brief_key)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS workspace_accounts (
                    workspace_token TEXT PRIMARY KEY,
                    email TEXT NOT NULL,
                    plan_tier TEXT NOT NULL DEFAULT 'starter',
                    display_name TEXT,
                    company_name TEXT,
                    razorpay_order_id TEXT,
                    razorpay_payment_id TEXT,
                    upgraded_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS auth_users (
                    email TEXT PRIMARY KEY,
                    password_hash TEXT NOT NULL,
                    workspace_token TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL
                )
                """
            )
            if self._db.is_postgres:
                conn.execute(
                    "ALTER TABLE workspace_briefs ADD COLUMN IF NOT EXISTS checked_deliverables_json TEXT"
                )
                conn.execute(
                    "ALTER TABLE workspace_briefs ADD COLUMN IF NOT EXISTS created_ym TEXT"
                )
                conn.execute(
                    "ALTER TABLE workspace_accounts ADD COLUMN IF NOT EXISTS company_name TEXT"
                )
                conn.execute(
                    "ALTER TABLE workspace_accounts ADD COLUMN IF NOT EXISTS display_name TEXT"
                )
            else:
                cols = {
                    row["name"]
                    for row in conn.execute("PRAGMA table_info(workspace_briefs)").fetchall()
                }
                if "checked_deliverables_json" not in cols:
                    conn.execute(
                        "ALTER TABLE workspace_briefs ADD COLUMN checked_deliverables_json TEXT"
                    )
                if "created_ym" not in cols:
                    conn.execute(
                        "ALTER TABLE workspace_briefs ADD COLUMN created_ym TEXT"
                    )
                acc_cols = {
                    row["name"]
                    for row in conn.execute("PRAGMA table_info(workspace_accounts)").fetchall()
                }
                if "company_name" not in acc_cols:
                    conn.execute(
                        "ALTER TABLE workspace_accounts ADD COLUMN company_name TEXT"
                    )
                if "display_name" not in acc_cols:
                    conn.execute(
                        "ALTER TABLE workspace_accounts ADD COLUMN display_name TEXT"
                    )
            conn.execute(
                "UPDATE workspace_briefs SET created_ym = ? WHERE created_ym IS NULL",
                (current_ym,),
            )

    def ensure_workspace_account(
        self, workspace_token: str, email: str = ""
    ) -> dict[str, Any]:
        """Idempotently initialize a workspace account row on Starter plan."""
        now = _utc_and_ist_timestamp()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO workspace_accounts (
                    workspace_token, email, plan_tier, created_at, updated_at
                ) VALUES (?, ?, 'starter', ?, ?)
                ON CONFLICT(workspace_token) DO NOTHING
                """,
                (workspace_token, email or DEMO_ACCOUNT["email"], now, now),
            )
        return self.get_billing_status(workspace_token)

    def workspace_exists(self, workspace_token: str) -> bool:
        """Return True if workspace_token belongs to demo or a registered account."""
        if not workspace_token:
            return False
        if workspace_token == DEMO_WORKSPACE_TOKEN:
            return True
        with self._connect() as conn:
            acc = conn.execute(
                "SELECT 1 FROM workspace_accounts WHERE workspace_token = ?",
                (workspace_token,),
            ).fetchone()
            if acc is not None:
                return True
            user = conn.execute(
                "SELECT 1 FROM auth_users WHERE workspace_token = ?",
                (workspace_token,),
            ).fetchone()
        return user is not None

    def register_user(
        self,
        email: str,
        password: str,
        *,
        display_name: str = "",
        razorpay_configured: bool = False,
    ) -> dict[str, Any]:
        """Register a new user account with a hashed password and isolated Starter workspace."""
        clean_display = " ".join(str(display_name or "").strip().split())[:80]
        if len(clean_display) < 2:
            raise ValueError("Please enter your full name (at least 2 characters).")
        clean_email = (email or "").strip().lower()
        if not clean_email or not _EMAIL_RE.match(clean_email):
            raise ValueError("Please enter a valid email address.")
        raw_password = str(password or "")
        if len(raw_password) < 6:
            raise ValueError("Password must be at least 6 characters.")
        if clean_email == DEMO_ACCOUNT["email"].lower():
            raise FileExistsError(
                "An account with this email already exists. Please sign in instead."
            )

        now = _utc_and_ist_timestamp()
        workspace_token = f"ws_{secrets.token_hex(12)}"
        password_hash = generate_password_hash(raw_password)

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT 1 FROM auth_users WHERE email = ?",
                (clean_email,),
            ).fetchone()
            if existing is not None:
                raise FileExistsError(
                    "An account with this email already exists. Please sign in instead."
                )

            conn.execute(
                """
                INSERT INTO auth_users (
                    email, password_hash, workspace_token, created_at
                ) VALUES (?, ?, ?, ?)
                """,
                (clean_email, password_hash, workspace_token, now),
            )
            conn.execute(
                """
                INSERT INTO workspace_accounts (
                    workspace_token, email, plan_tier, display_name, company_name, created_at, updated_at
                ) VALUES (?, ?, 'starter', ?, NULL, ?, ?)
                ON CONFLICT(workspace_token) DO NOTHING
                """,
                (workspace_token, clean_email, clean_display, now, now),
            )

        billing = self.get_billing_status(
            workspace_token, razorpay_configured=razorpay_configured
        )
        return {
            "email": clean_email,
            "display_name": clean_display,
            "workspace_token": workspace_token,
            "billing": billing,
        }

    def authenticate_user(self, email: str, password: str) -> dict[str, str] | None:
        """Verify demo or registered credentials and return user identity + workspace token."""
        clean_email = (email or "").strip().lower()
        raw_password = str(password or "")
        if not clean_email or not raw_password:
            return None

        if clean_email == DEMO_ACCOUNT["email"].lower():
            if raw_password != DEMO_ACCOUNT["password"]:
                return None
            self.ensure_workspace_account(DEMO_WORKSPACE_TOKEN, DEMO_ACCOUNT["email"])
            return {
                "email": DEMO_ACCOUNT["email"],
                "workspace_token": DEMO_WORKSPACE_TOKEN,
            }

        with self._connect() as conn:
            row = conn.execute(
                "SELECT email, password_hash, workspace_token FROM auth_users WHERE email = ?",
                (clean_email,),
            ).fetchone()
        if row is None or not check_password_hash(row["password_hash"], raw_password):
            return None

        self.ensure_workspace_account(row["workspace_token"], row["email"])
        return {
            "email": row["email"],
            "workspace_token": row["workspace_token"],
        }

    def get_profile(
        self,
        workspace_token: str,
        *,
        email: str = "",
        razorpay_configured: bool = False,
    ) -> dict[str, Any]:
        """Return profile details for the authenticated workspace."""
        self.ensure_workspace_account(workspace_token, email or DEMO_ACCOUNT["email"])
        with self._connect() as conn:
            acc = conn.execute(
                "SELECT * FROM workspace_accounts WHERE workspace_token = ?",
                (workspace_token,),
            ).fetchone()
        billing = self.get_billing_status(
            workspace_token, razorpay_configured=razorpay_configured
        )
        resolved_email = (
            (acc["email"] if acc and "email" in acc.keys() else None)
            or email
            or DEMO_ACCOUNT["email"]
        )
        display_name = (
            (acc["display_name"] if acc and "display_name" in acc.keys() else "") or ""
        ).strip()
        is_demo = (
            workspace_token == DEMO_WORKSPACE_TOKEN
            or resolved_email.lower() == DEMO_ACCOUNT["email"].lower()
        )
        return {
            "email": resolved_email,
            "display_name": display_name,
            "plan_tier": billing["plan_tier"],
            "plan_name": billing["plan_name"],
            "company_name": billing["company_name"],
            "is_demo": is_demo,
        }

    def update_profile(
        self,
        workspace_token: str,
        *,
        display_name: str | None = None,
        company_name: str | None = None,
        email: str = "",
        razorpay_configured: bool = False,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Update workspace display_name and optional Studio company_name."""
        self.ensure_workspace_account(workspace_token, email or DEMO_ACCOUNT["email"])
        billing = self.get_billing_status(
            workspace_token, razorpay_configured=razorpay_configured
        )
        if company_name is not None and billing["plan_tier"] != "studio":
            raise PermissionError(
                "Upgrade to Studio (₹499/mo) to set custom studio branding."
            )

        now = _utc_and_ist_timestamp()
        with self._connect() as conn:
            if display_name is not None:
                clean_display = " ".join((display_name or "").strip().split())[:80]
                conn.execute(
                    """
                    UPDATE workspace_accounts
                    SET display_name = ?, updated_at = ?
                    WHERE workspace_token = ?
                    """,
                    (clean_display or None, now, workspace_token),
                )
            if company_name is not None:
                clean_company = " ".join((company_name or "").strip().split())[:100]
                conn.execute(
                    """
                    UPDATE workspace_accounts
                    SET company_name = ?, updated_at = ?
                    WHERE workspace_token = ?
                    """,
                    (clean_company or None, now, workspace_token),
                )

        updated_profile = self.get_profile(
            workspace_token,
            email=email,
            razorpay_configured=razorpay_configured,
        )
        updated_billing = self.get_billing_status(
            workspace_token, razorpay_configured=razorpay_configured
        )
        return updated_profile, updated_billing

    def change_password(
        self,
        workspace_token: str,
        *,
        email: str = "",
        current_password: str,
        new_password: str,
        confirm_password: str,
    ) -> None:
        """Change password for a registered non-demo account."""
        clean_email = (email or "").strip().lower()
        if (
            workspace_token == DEMO_WORKSPACE_TOKEN
            or clean_email == DEMO_ACCOUNT["email"].lower()
        ):
            raise PermissionError(
                "Password changes are disabled for the shared demo account."
            )

        raw_current = str(current_password or "")
        raw_new = str(new_password or "")
        raw_confirm = str(confirm_password or "")
        if not raw_current:
            raise ValueError("Please enter your current password.")
        if len(raw_new) < 6:
            raise ValueError("New password must be at least 6 characters.")
        if raw_new != raw_confirm:
            raise ValueError("New password and confirmation do not match.")

        with self._connect() as conn:
            row = conn.execute(
                "SELECT email, password_hash FROM auth_users WHERE workspace_token = ?",
                (workspace_token,),
            ).fetchone()
            if row is None or not check_password_hash(row["password_hash"], raw_current):
                raise ValueError("Current password is incorrect.")
            new_hash = generate_password_hash(raw_new)
            conn.execute(
                """
                UPDATE auth_users
                SET password_hash = ?
                WHERE workspace_token = ?
                """,
                (new_hash, workspace_token),
            )

    def count_monthly_briefs(
        self, workspace_token: str, year_month: str | None = None
    ) -> int:
        """Count all workspace briefs created in the given month (Draft, Sent, Locked, and Done)."""
        if not workspace_token:
            return 0
        ym = year_month or _current_year_month()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM workspace_briefs
                WHERE workspace_token = ? AND created_ym = ?
                """,
                (workspace_token, ym),
            ).fetchone()
        return int(row["cnt"]) if row else 0

    def get_billing_status(
        self,
        workspace_token: str,
        *,
        razorpay_configured: bool = False,
    ) -> dict[str, Any]:
        """Return current plan tier, monthly usage, quota status, and plan catalog."""
        ym = _current_year_month()
        now = _utc_and_ist_timestamp()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO workspace_accounts (
                    workspace_token, email, plan_tier, created_at, updated_at
                ) VALUES (?, ?, 'starter', ?, ?)
                ON CONFLICT(workspace_token) DO NOTHING
                """,
                (workspace_token, DEMO_ACCOUNT["email"], now, now),
            )
            acc = conn.execute(
                "SELECT * FROM workspace_accounts WHERE workspace_token = ?",
                (workspace_token,),
            ).fetchone()

        tier = (acc["plan_tier"] if acc else "starter") or "starter"
        if tier not in PLAN_CATALOG:
            tier = "starter"
        plan_meta = PLAN_CATALOG[tier]
        monthly_used = self.count_monthly_briefs(workspace_token, ym)
        monthly_limit = plan_meta["monthly_limit"]
        remaining = max(0, monthly_limit - monthly_used) if monthly_limit is not None else None
        quota_exceeded = bool(monthly_limit is not None and monthly_used >= monthly_limit)

        company_name = ((acc["company_name"] if acc and "company_name" in acc.keys() else "") or "").strip()

        return {
            "workspace_token": workspace_token,
            "plan_tier": tier,
            "plan_name": plan_meta["name"],
            "price_inr": plan_meta["price_inr"],
            "monthly_limit": monthly_limit,
            "monthly_used": monthly_used,
            "remaining": remaining,
            "quota_exceeded": quota_exceeded,
            "year_month": ym,
            "razorpay_configured": bool(razorpay_configured),
            "company_name": company_name,
            "upgraded_at": acc["upgraded_at"] if acc else None,
            "razorpay_order_id": acc["razorpay_order_id"] if acc else None,
            "razorpay_payment_id": acc["razorpay_payment_id"] if acc else None,
            "plans": [PLAN_CATALOG["starter"], PLAN_CATALOG["pro"], PLAN_CATALOG["studio"]],
        }

    def can_create_brief(
        self,
        workspace_token: str,
        brief_key: str | None = None,
        *,
        razorpay_configured: bool = False,
    ) -> tuple[bool, dict[str, Any]]:
        """Check whether creating/saving a brief is permitted under the workspace's plan."""
        billing = self.get_billing_status(
            workspace_token, razorpay_configured=razorpay_configured
        )
        clean_key = (brief_key or "").strip()
        if clean_key:
            with self._connect() as conn:
                existing = conn.execute(
                    "SELECT 1 FROM workspace_briefs WHERE workspace_token = ? AND brief_key = ?",
                    (workspace_token, clean_key),
                ).fetchone()
            if existing is not None:
                return True, billing
        return (not billing["quota_exceeded"]), billing

    def upgrade_plan(
        self,
        workspace_token: str,
        plan_tier: str,
        *,
        razorpay_order_id: str | None = None,
        razorpay_payment_id: str | None = None,
        razorpay_configured: bool = False,
    ) -> dict[str, Any]:
        """Persist an upgraded plan tier in SQLite and return updated billing status."""
        if plan_tier not in PLAN_CATALOG:
            raise ValueError(f"Unsupported plan tier '{plan_tier}'.")
        now = _utc_and_ist_timestamp()
        self.ensure_workspace_account(workspace_token)
        upgraded_at = now if plan_tier in ("pro", "studio") else None
        order_val = razorpay_order_id if plan_tier in ("pro", "studio") else None
        payment_val = razorpay_payment_id if plan_tier in ("pro", "studio") else None
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE workspace_accounts
                SET plan_tier = ?,
                    razorpay_order_id = ?,
                    razorpay_payment_id = ?,
                    upgraded_at = ?,
                    updated_at = ?
                WHERE workspace_token = ?
                """,
                (
                    plan_tier,
                    order_val,
                    payment_val,
                    upgraded_at,
                    now,
                    workspace_token,
                ),
            )
        return self.get_billing_status(
            workspace_token, razorpay_configured=razorpay_configured
        )

    def reset_plan_tier(
        self,
        workspace_token: str,
        plan_tier: str = "starter",
        *,
        razorpay_configured: bool = False,
    ) -> dict[str, Any]:
        """Switch/reset workspace plan tier while preserving existing briefs."""
        return self.upgrade_plan(
            workspace_token,
            plan_tier,
            razorpay_configured=razorpay_configured,
        )

    def _row_to_dict(self, row: Any) -> dict[str, Any]:
        slug = row["share_slug"]
        share_record = self._share_store.get_share(slug) if slug else None
        raw_ext = row["extraction_json"]
        raw_forks = row["fork_analysis_json"]
        raw_checked = row["checked_deliverables_json"] if "checked_deliverables_json" in row.keys() else None
        record = WorkspaceBriefRecord(
            brief_id=row["brief_id"],
            workspace_token=row["workspace_token"],
            brief_key=row["brief_key"],
            status=row["status"],
            project_title=row["project_title"],
            client_message=row["client_message"],
            brief_draft=row["brief_draft"],
            extraction_payload=json.loads(raw_ext) if raw_ext else None,
            fork_analysis=json.loads(raw_forks) if raw_forks else None,
            hourly_rate=float(row["hourly_rate"]),
            domain=row["domain"],
            share_slug=slug,
            sort_order=int(row["sort_order"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            checked_deliverables=json.loads(raw_checked) if raw_checked else {},
            share_data=share_record.to_dict() if share_record else None,
        )
        return record.to_dict()

    def seed_demo_workspace(self, workspace_token: str = DEMO_WORKSPACE_TOKEN) -> list[dict[str, Any]]:
        """Idempotently seed the demo workspace briefs and their /share/<slug> links."""
        specs = _build_demo_seed_specs()
        now = _utc_and_ist_timestamp()

        with self._connect() as conn:
            for spec in specs:
                brief_id = f"{workspace_token}:{spec['brief_key']}"
                conn.execute(
                    """
                    INSERT INTO workspace_briefs (
                        brief_id, workspace_token, brief_key, status, project_title,
                        client_message, brief_draft, extraction_json, fork_analysis_json,
                        hourly_rate, domain, share_slug, checked_deliverables_json,
                        sort_order, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(brief_id) DO NOTHING
                    """,
                    (
                        brief_id,
                        workspace_token,
                        spec["brief_key"],
                        spec["status"],
                        spec["project_title"],
                        spec["client_message"],
                        spec["brief_draft"],
                        json.dumps(spec["extraction_payload"], ensure_ascii=False),
                        json.dumps(spec["fork_analysis"], ensure_ascii=False),
                        float(spec["hourly_rate"]),
                        spec["domain"],
                        spec.get("share_slug"),
                        json.dumps({}),
                        int(spec["sort_order"]),
                        now,
                        now,
                    ),
                )

        # Ensure /share/<slug> rows exist idempotently without overwriting live client locks.
        for spec in specs:
            slug = spec.get("share_slug")
            if not slug:
                continue
            existing_share = self._share_store.get_share(slug)
            if existing_share is None:
                confirmed = spec["extraction_payload"]["extraction"]["confirmed"]
                forks = spec["fork_analysis"]["forks"]
                self._share_store.save_share(
                    project_title=spec["project_title"],
                    summary_text=spec["client_message"],
                    confirmed=confirmed,
                    forks=forks,
                    hourly_rate=float(spec["hourly_rate"]),
                    domain=spec["domain"],
                    brief_draft=spec["brief_draft"],
                    slug=slug,
                )
                existing_share = self._share_store.get_share(slug)

            if (
                spec["status"] == "locked"
                and existing_share is not None
                and not existing_share.locked_at
            ):
                self._share_store.lock_choices(
                    slug,
                    spec.get("locked_choices") or {},
                    client_note=spec.get("locked_client_note") or "",
                )

        return self.list_workspace_briefs(workspace_token)

    def list_workspace_briefs(self, workspace_token: str) -> list[dict[str, Any]]:
        """Return all persisted briefs for workspace_token, enriched with live share status."""
        if not workspace_token:
            return []
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM workspace_briefs
                WHERE workspace_token = ?
                ORDER BY sort_order ASC, brief_key DESC
                """,
                (workspace_token,),
            ).fetchall()

        return [self._row_to_dict(row) for row in rows]

    def get_brief(self, workspace_token: str, brief_key: str) -> dict[str, Any] | None:
        if not workspace_token or not brief_key:
            return None
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM workspace_briefs
                WHERE workspace_token = ? AND brief_key = ?
                """,
                (workspace_token, brief_key),
            ).fetchone()
        return self._row_to_dict(row) if row else None

    def upsert_brief(
        self,
        workspace_token: str,
        *,
        brief_key: str | None = None,
        project_title: str = "Client Project Brief",
        client_message: str = "",
        brief_draft: str = "",
        extraction_payload: dict[str, Any] | None = None,
        fork_analysis: dict[str, Any] | None = None,
        hourly_rate: float = 1000.0,
        domain: str = "digital_web",
        share_slug: str | None = None,
        checked_deliverables: dict[str, bool] | None = None,
    ) -> dict[str, Any]:
        """Create or update a workspace brief without deleting or duplicating existing briefs."""
        clean_key = (brief_key or "").strip() or f"brief-{int(time.time() * 1000)}-{secrets.token_hex(2)}"
        brief_id = f"{workspace_token}:{clean_key}"
        now = _utc_and_ist_timestamp()
        clean_title = (project_title or "").strip() or "Client Project Brief"
        clean_domain = domain if domain in ("digital_web", "product_order") else "digital_web"
        resolved_rate = float(hourly_rate) if float(hourly_rate or 0) > 0 else 1000.0

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM workspace_briefs WHERE brief_id = ?",
                (brief_id,),
            ).fetchone()

            resolved_slug = (
                share_slug.strip()
                if share_slug and share_slug.strip()
                else (existing["share_slug"] if existing else None)
            )
            share_record = self._share_store.get_share(resolved_slug) if resolved_slug else None
            is_done = bool(existing and existing["status"] == "done")
            is_locked = bool(
                (share_record and share_record.locked_at)
                or (existing and existing["status"] == "locked")
            )

            if existing and (is_done or is_locked):
                # Preserve done/locked brief scope & forks; allow deliverable checklist ticks only.
                preserved_status = "done" if is_done else "locked"
                checked_json = (
                    json.dumps(checked_deliverables, ensure_ascii=False)
                    if checked_deliverables is not None
                    else existing["checked_deliverables_json"]
                )
                conn.execute(
                    """
                    UPDATE workspace_briefs
                    SET status = ?,
                        checked_deliverables_json = ?,
                        updated_at = ?
                    WHERE brief_id = ?
                    """,
                    (preserved_status, checked_json, now, brief_id),
                )
            elif existing:
                next_status = "sent" if resolved_slug else "draft"
                ext_json = (
                    json.dumps(extraction_payload, ensure_ascii=False)
                    if extraction_payload is not None
                    else existing["extraction_json"]
                )
                forks_json = (
                    json.dumps(fork_analysis, ensure_ascii=False)
                    if fork_analysis is not None
                    else existing["fork_analysis_json"]
                )
                checked_json = (
                    json.dumps(checked_deliverables, ensure_ascii=False)
                    if checked_deliverables is not None
                    else existing["checked_deliverables_json"]
                )
                conn.execute(
                    """
                    UPDATE workspace_briefs
                    SET status = ?,
                        project_title = ?,
                        client_message = ?,
                        brief_draft = ?,
                        extraction_json = ?,
                        fork_analysis_json = ?,
                        hourly_rate = ?,
                        domain = ?,
                        share_slug = ?,
                        checked_deliverables_json = ?,
                        updated_at = ?
                    WHERE brief_id = ?
                    """,
                    (
                        next_status,
                        clean_title,
                        client_message,
                        brief_draft,
                        ext_json,
                        forks_json,
                        resolved_rate,
                        clean_domain,
                        resolved_slug,
                        checked_json,
                        now,
                        brief_id,
                    ),
                )
            else:
                allowed, billing = self.can_create_brief(workspace_token, clean_key)
                if not allowed:
                    raise QuotaExceededError(billing)
                next_status = "sent" if resolved_slug else "draft"
                current_ym = _current_year_month()
                conn.execute(
                    """
                    INSERT INTO workspace_briefs (
                        brief_id, workspace_token, brief_key, status, project_title,
                        client_message, brief_draft, extraction_json, fork_analysis_json,
                        hourly_rate, domain, share_slug, checked_deliverables_json,
                        created_ym, sort_order, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        brief_id,
                        workspace_token,
                        clean_key,
                        next_status,
                        clean_title,
                        client_message,
                        brief_draft,
                        json.dumps(extraction_payload, ensure_ascii=False)
                        if extraction_payload is not None
                        else "",
                        json.dumps(fork_analysis, ensure_ascii=False)
                        if fork_analysis is not None
                        else "",
                        resolved_rate,
                        clean_domain,
                        resolved_slug,
                        json.dumps(checked_deliverables or {}, ensure_ascii=False),
                        current_ym,
                        0,
                        now,
                        now,
                    ),
                )

            row = conn.execute(
                "SELECT * FROM workspace_briefs WHERE brief_id = ?",
                (brief_id,),
            ).fetchone()
        return self._row_to_dict(row)

    def attach_share_slug(
        self,
        workspace_token: str,
        brief_key: str | None,
        slug: str,
        *,
        project_title: str = "Client Project Brief",
        summary_text: str = "",
        brief_draft: str = "",
        hourly_rate: float = 1000.0,
        domain: str = "digital_web",
    ) -> dict[str, Any]:
        """Link a /share/<slug> to an existing brief (marking it Sent to Client) or create one."""
        if brief_key:
            existing = self.get_brief(workspace_token, brief_key)
            if existing is not None:
                return self.upsert_brief(
                    workspace_token,
                    brief_key=brief_key,
                    project_title=project_title or existing["project_title"],
                    client_message=existing["client_message"] or summary_text,
                    brief_draft=brief_draft or existing["brief_draft"],
                    extraction_payload=existing["extraction_payload"],
                    fork_analysis=existing["fork_analysis"],
                    hourly_rate=hourly_rate,
                    domain=domain,
                    share_slug=slug,
                    checked_deliverables=existing["checked_deliverables"],
                )

        # Fallback: check if any row in this workspace already points to this slug
        with self._connect() as conn:
            matched = conn.execute(
                "SELECT brief_key FROM workspace_briefs WHERE workspace_token = ? AND share_slug = ?",
                (workspace_token, slug),
            ).fetchone()
        if matched:
            return self.attach_share_slug(
                workspace_token,
                matched["brief_key"],
                slug,
                project_title=project_title,
                summary_text=summary_text,
                brief_draft=brief_draft,
                hourly_rate=hourly_rate,
                domain=domain,
            )

        return self.upsert_brief(
            workspace_token,
            project_title=project_title,
            client_message=summary_text,
            brief_draft=brief_draft,
            hourly_rate=hourly_rate,
            domain=domain,
            share_slug=slug,
        )

    def mark_share_locked(self, slug: str) -> None:
        """Persist 'locked' status in workspace_briefs when a client locks /share/<slug>."""
        if not slug:
            return
        now = _utc_and_ist_timestamp()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE workspace_briefs
                SET status = 'locked', updated_at = ?
                WHERE share_slug = ? AND status != 'done'
                """,
                (now, slug),
            )

    def mark_brief_done(self, workspace_token: str, brief_key: str) -> dict[str, Any] | None:
        """Mark a workspace brief as 'done' in SQLite and return the updated brief."""
        if not workspace_token or not brief_key:
            return None
        now = _utc_and_ist_timestamp()
        with self._connect() as conn:
            existing = conn.execute(
                """
                SELECT brief_id FROM workspace_briefs
                WHERE workspace_token = ? AND brief_key = ?
                """,
                (workspace_token, brief_key),
            ).fetchone()
            if existing is None:
                return None
            conn.execute(
                """
                UPDATE workspace_briefs
                SET status = 'done', updated_at = ?
                WHERE brief_id = ?
                """,
                (now, existing["brief_id"]),
            )
        return self.get_brief(workspace_token, brief_key)

    def update_company_name(
        self,
        workspace_token: str,
        company_name: str,
        *,
        razorpay_configured: bool = False,
    ) -> dict[str, Any]:
        """Save Studio company/agency branding name for the active workspace."""
        billing = self.get_billing_status(
            workspace_token, razorpay_configured=razorpay_configured
        )
        if billing["plan_tier"] != "studio":
            raise PermissionError(
                "Upgrade to Studio (₹499/mo) to set custom studio branding."
            )
        clean_name = " ".join((company_name or "").strip().split())[:100]
        now = _utc_and_ist_timestamp()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE workspace_accounts
                SET company_name = ?, updated_at = ?
                WHERE workspace_token = ?
                """,
                (clean_name, now, workspace_token),
            )
        return self.get_billing_status(
            workspace_token, razorpay_configured=razorpay_configured
        )

    def update_brief_forks(
        self,
        workspace_token: str,
        brief_key: str,
        *,
        forks: list[dict[str, Any]],
        hourly_rate: float | None = None,
        domain: str | None = None,
    ) -> dict[str, Any] | None:
        """Persist inline-edited / added / deleted forks for an unlocked, non-done brief."""
        if not workspace_token or not brief_key:
            return None
        with self._connect() as conn:
            existing = conn.execute(
                """
                SELECT * FROM workspace_briefs
                WHERE workspace_token = ? AND brief_key = ?
                """,
                (workspace_token, brief_key),
            ).fetchone()
            if existing is None:
                return None

            slug = existing["share_slug"]
            share_record = self._share_store.get_share(slug) if slug else None
            if existing["status"] in ("done", "locked") or (
                share_record and share_record.locked_at
            ):
                raise ValueError("Cannot edit forks on a locked or completed brief.")

            existing_analysis = (
                json.loads(existing["fork_analysis_json"])
                if existing["fork_analysis_json"]
                else {}
            )
            resolved_rate = float(
                hourly_rate
                if hourly_rate is not None and float(hourly_rate) > 0
                else (existing["hourly_rate"] or 1000.0)
            )
            resolved_domain = (
                (domain or existing["domain"] or "digital_web").strip()
                or "digital_web"
            )

            normalized_forks: list[dict[str, Any]] = []
            used_slots: set[str] = set()
            for idx, raw_fork in enumerate(forks):
                if not isinstance(raw_fork, dict):
                    continue
                raw_slot = str(raw_fork.get("slot") or f"custom_{idx + 1}").strip().lower()
                clean_slot = _FORK_SLOT_RE.sub("_", raw_slot).strip("_") or f"custom_{idx + 1}"
                if clean_slot in used_slots:
                    clean_slot = f"{clean_slot}_{idx + 1}"
                used_slots.add(clean_slot)

                title = str(raw_fork.get("title") or f"Custom Fork {idx + 1}").strip()[:120]
                if not title:
                    title = f"Custom Fork {idx + 1}"
                included = raw_fork.get("included", True) is not False

                def _norm_option(raw_opt: Any, default_label: str, fallback_key: str) -> dict[str, Any]:
                    opt = raw_opt if isinstance(raw_opt, dict) else {}
                    label = str(opt.get("label") or default_label).strip()[:160] or default_label
                    desc = str(opt.get("description") or "").strip()[:320]
                    try:
                        hours = max(0.0, round(float(opt.get("hours") or 0.0), 2))
                    except (TypeError, ValueError):
                        hours = 0.0
                    cost = round(hours * resolved_rate, 2)
                    builders = opt.get("builders") if isinstance(opt.get("builders"), list) else []
                    return {
                        "option": str(opt.get("option") or fallback_key),
                        "label": label,
                        "description": desc,
                        "hours": hours,
                        "cost": cost,
                        "builders": builders,
                    }

                opt_a = _norm_option(raw_fork.get("option_a"), "Lean Option A", "option_a")
                opt_b = _norm_option(raw_fork.get("option_b"), "Full Option B", "option_b")
                hours_swing = round(abs(opt_b["hours"] - opt_a["hours"]), 2)
                cost_swing = round(abs(opt_b["cost"] - opt_a["cost"]), 2)

                normalized_forks.append(
                    {
                        "rank": len(normalized_forks) + 1,
                        "slot": clean_slot,
                        "slot_label": title,
                        "title": title,
                        "option_a": opt_a,
                        "option_b": opt_b,
                        "hours_swing": hours_swing,
                        "cost_swing": cost_swing,
                        "included": included,
                    }
                )

            next_analysis = {
                "domain": resolved_domain,
                "hourly_rate": resolved_rate,
                "forks": normalized_forks,
                "unstated_consensus_missing": existing_analysis.get(
                    "unstated_consensus_missing", []
                ),
                "remaining_unresolved_items": existing_analysis.get(
                    "remaining_unresolved_items", []
                ),
                "filtered_noise_slots": existing_analysis.get("filtered_noise_slots", []),
                "fallback_mode": existing_analysis.get("fallback_mode", "none"),
            }
            now = _utc_and_ist_timestamp()
            conn.execute(
                """
                UPDATE workspace_briefs
                SET fork_analysis_json = ?,
                    hourly_rate = ?,
                    domain = ?,
                    updated_at = ?
                WHERE brief_id = ?
                """,
                (
                    json.dumps(next_analysis, ensure_ascii=False),
                    resolved_rate,
                    resolved_domain,
                    now,
                    existing["brief_id"],
                ),
            )

        if slug:
            self._share_store.update_share_forks(
                slug,
                forks=normalized_forks,
                hourly_rate=resolved_rate,
                domain=resolved_domain,
            )

        return self.get_brief(workspace_token, brief_key)

    def reset_demo_state(
        self,
        workspace_token: str = DEMO_WORKSPACE_TOKEN,
        *,
        razorpay_configured: bool = False,
    ) -> dict[str, Any]:
        """Wipe all saved briefs, share links, and plan upgrades back to Starter (0/3)."""
        now = _utc_and_ist_timestamp()
        with self._connect() as conn:
            conn.execute("DELETE FROM workspace_briefs")
            conn.execute("DELETE FROM auth_users")
            conn.execute("DELETE FROM workspace_accounts WHERE workspace_token != ?", (workspace_token,))
            conn.execute(
                """
                INSERT INTO workspace_accounts (
                    workspace_token, email, plan_tier, display_name, company_name,
                    razorpay_order_id, razorpay_payment_id, upgraded_at,
                    created_at, updated_at
                ) VALUES (?, ?, 'starter', NULL, NULL, NULL, NULL, NULL, ?, ?)
                ON CONFLICT(workspace_token) DO UPDATE SET
                    plan_tier = 'starter',
                    display_name = NULL,
                    company_name = NULL,
                    razorpay_order_id = NULL,
                    razorpay_payment_id = NULL,
                    upgraded_at = NULL,
                    updated_at = excluded.updated_at
                """,
                (workspace_token, DEMO_ACCOUNT["email"], now, now),
            )
        with self._share_store._connect() as s_conn:
            s_conn.execute("DELETE FROM shared_briefs")

        return self.get_billing_status(
            workspace_token, razorpay_configured=razorpay_configured
        )


