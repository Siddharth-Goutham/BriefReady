from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable, Literal

from services.schemas import DecisionSlots

ProjectDomain = Literal["digital_web", "product_order"]

DEFAULT_HOURLY_RATE = 1000.0

_PRODUCT_ORDER_TERMS = (
    "cake",
    "bakery",
    "cupcake",
    "pastry",
    "eggless",
    "gluten-free",
    "sponge",
    "buttercream",
    "frosting",
    "icing",
    "fondant",
    "inscription",
    "pipe ",
    "piped",
    "pickup",
    "tiffin",
    "catering",
    "bouquet",
    "hamper",
    "mithai",
    "sweet",
    "kg",
    "gram",
    "500g",
    "250g",
    "upi advance",
)

_DIGITAL_WEB_TERMS = (
    "website",
    "webpage",
    "web app",
    "landing page",
    "homepage",
    "service page",
    "cms",
    "hosting",
    "domain",
    "dns",
    "ssl",
    "portal",
    "dashboard",
    "blog",
    "seo",
    "mobile app",
    "software",
)


@dataclass(frozen=True)
class SlotOptionMeta:
    """Metadata and deterministic effort estimate for a single slot option."""

    option: str
    label: str
    hours: float


SLOT_LABELS_BY_DOMAIN: dict[ProjectDomain, dict[str, str]] = {
    "digital_web": {
        "ordering_payment": "Ordering & Payment",
        "user_accounts": "User Accounts",
        "admin_editing": "Admin & Editing",
        "page_count": "Page Count & Scope",
        "booking_scheduling": "Booking & Scheduling",
        "content_owner": "Content Ownership",
        "languages": "Languages & Localization",
        "hosting_domain": "Hosting & Domain",
        "revisions": "Revision Rounds",
        "acceptance_criteria": "Acceptance & QA",
    },
    "product_order": {
        "ordering_payment": "Order & Payment Flow",
        "user_accounts": "Order Updates & Tracking",
        "admin_editing": "Dietary & Add-On Options",
        "page_count": "Portion Size & Tiering",
        "booking_scheduling": "Pickup & Delivery (IST)",
        "content_owner": "Design & Inscription",
        "languages": "Card & Message Language",
        "hosting_domain": "Packaging & Cold Handling",
        "revisions": "Tasting & Design Checks",
        "acceptance_criteria": "Weight & Allergen QA",
    },
}

SLOT_LABELS = SLOT_LABELS_BY_DOMAIN["digital_web"]

SLOT_KEYWORDS_BY_DOMAIN: dict[ProjectDomain, dict[str, tuple[str, ...]]] = {
    "digital_web": {
        "ordering_payment": ("order", "checkout", "payment", "cart", "price", "budget", "quote", "enquiry", "form", "upi", "retainer"),
        "user_accounts": ("account", "login", "portal", "sign in", "guest", "member", "document portal"),
        "admin_editing": ("admin", "cms", "edit", "dashboard", "manage", "blog", "updates"),
        "page_count": ("page", "homepage", "landing", "section", "catalog", "service page", "scope", "phase 1"),
        "booking_scheduling": ("book", "schedule", "calendar", "appointment", "consultation", "date", "ist", "timeline", "deadline"),
        "content_owner": ("copy", "content", "photo", "text", "write", "tone", "brand", "assets"),
        "languages": ("language", "bilingual", "english", "hindi", "translate", "locale"),
        "hosting_domain": ("host", "domain", "dns", "ssl", "deploy", "ci/cd", "staging"),
        "revisions": ("revision", "feedback", "round", "iterate", "sprint"),
        "acceptance_criteria": ("accept", "qa", "test", "uat", "accessibility", "mobile", "readability", "signoff"),
    },
    "product_order": {
        "ordering_payment": ("upi", "advance", "payment", "checkout", "pay", "deposit", "whatsapp", "budget", "price", "cost"),
        "user_accounts": ("track", "tracking", "status", "portal", "reorder"),
        "admin_editing": ("eggless", "gluten-free", "cupcake", "cupcakes", "dietary", "add-on", "vegan", "nut-free", "grandparent"),
        "page_count": ("kg", "gram", "tier", "two-tier", "single-tier", "guest", "guests", "portion", "feeds", "serving"),
        "booking_scheduling": ("pickup", "delivery", "saturday", "sunday", "ist", "pm", "am", "time", "address", "courier"),
        "content_owner": ("write", "pipe", "inscription", "happy ", "teal", "color", "colour", "flavor", "flavour", "sponge", "filling", "buttercream", "design", "topper"),
        "languages": ("language", "hindi", "english", "bilingual", "script"),
        "hosting_domain": ("box", "pack", "packaging", "ice pack", "insulated", "crate", "fridge"),
        "revisions": ("tasting", "sketch", "sample", "revision", "change"),
        "acceptance_criteria": ("allergen", "allergy", "allergies", "weight", "photo", "fresh", "quality", "check"),
    },
}

SLOT_KEYWORDS = SLOT_KEYWORDS_BY_DOMAIN["digital_web"]

EFFORT_TABLES_BY_DOMAIN: dict[ProjectDomain, dict[str, dict[str, SlotOptionMeta]]] = {
    "digital_web": {
        "ordering_payment": {
            "none": SlotOptionMeta("none", "No ordering or payment", 0.0),
            "enquiry_form": SlotOptionMeta("enquiry_form", "Enquiry / lead form", 4.0),
            "full_checkout": SlotOptionMeta("full_checkout", "Full cart & UPI/card checkout", 18.0),
        },
        "user_accounts": {
            "none": SlotOptionMeta("none", "No user accounts", 0.0),
            "guest_checkout": SlotOptionMeta("guest_checkout", "Guest confirmation link", 5.0),
            "member_portal": SlotOptionMeta("member_portal", "Customer login & portal", 16.0),
        },
        "admin_editing": {
            "static_code": SlotOptionMeta("static_code", "Developer-managed updates", 2.0),
            "basic_cms": SlotOptionMeta("basic_cms", "Simple CMS / page editor", 8.0),
            "custom_dashboard": SlotOptionMeta("custom_dashboard", "Custom admin & order dashboard", 20.0),
        },
        "page_count": {
            "one_pager": SlotOptionMeta("one_pager", "Single landing page", 4.0),
            "small_3_5": SlotOptionMeta("small_3_5", "3–5 core pages", 10.0),
            "medium_6_10": SlotOptionMeta("medium_6_10", "6–10 pages", 18.0),
            "large_10_plus": SlotOptionMeta("large_10_plus", "10+ pages / catalog", 30.0),
        },
        "booking_scheduling": {
            "none": SlotOptionMeta("none", "No scheduling", 0.0),
            "request_callback": SlotOptionMeta("request_callback", "Preferred IST callback slot", 3.0),
            "live_calendar": SlotOptionMeta("live_calendar", "Live calendar & slot booking", 12.0),
        },
        "content_owner": {
            "client_supplied": SlotOptionMeta("client_supplied", "Client supplies final copy", 1.0),
            "collaborative_polish": SlotOptionMeta("collaborative_polish", "Client draft + light editing", 6.0),
            "agency_copywriting": SlotOptionMeta("agency_copywriting", "Full copywriting & assets", 14.0),
        },
        "languages": {
            "single_language": SlotOptionMeta("single_language", "Single language", 0.0),
            "bilingual": SlotOptionMeta("bilingual", "Bilingual (e.g., EN/HI)", 6.0),
            "multi_region": SlotOptionMeta("multi_region", "Multi-region (3+ languages)", 16.0),
        },
        "hosting_domain": {
            "client_managed": SlotOptionMeta("client_managed", "Client-managed hosting/DNS", 1.0),
            "managed_setup": SlotOptionMeta("managed_setup", "Managed hosting & SSL setup", 4.0),
            "enterprise_ci_cd": SlotOptionMeta("enterprise_ci_cd", "Staging, CI/CD & monitoring", 10.0),
        },
        "revisions": {
            "one_round": SlotOptionMeta("one_round", "1 consolidated revision round", 2.0),
            "two_rounds": SlotOptionMeta("two_rounds", "2 structured revision rounds", 5.0),
            "unlimited_sprint": SlotOptionMeta("unlimited_sprint", "Iterative sprint revisions", 12.0),
        },
        "acceptance_criteria": {
            "visual_signoff": SlotOptionMeta("visual_signoff", "Visual & mobile spot-check", 2.0),
            "checklist_qa": SlotOptionMeta("checklist_qa", "Cross-browser & form QA", 5.0),
            "full_uat_accessibility": SlotOptionMeta("full_uat_accessibility", "Formal UAT & accessibility audit", 12.0),
        },
    },
    "product_order": {
        "ordering_payment": {
            "none": SlotOptionMeta("none", "Pay on pickup (cash/UPI)", 0.0),
            "enquiry_form": SlotOptionMeta("enquiry_form", "WhatsApp + 50% UPI advance", 1.0),
            "full_checkout": SlotOptionMeta("full_checkout", "Full online checkout & UPI/card", 4.0),
        },
        "user_accounts": {
            "none": SlotOptionMeta("none", "WhatsApp order updates only", 0.0),
            "guest_checkout": SlotOptionMeta("guest_checkout", "SMS / link order confirmation", 1.0),
            "member_portal": SlotOptionMeta("member_portal", "Customer account & reorder history", 3.5),
        },
        "admin_editing": {
            "static_code": SlotOptionMeta("static_code", "Standard recipe (no add-ons)", 0.5),
            "basic_cms": SlotOptionMeta("basic_cms", "Add eggless / gluten-free batch", 2.0),
            "custom_dashboard": SlotOptionMeta("custom_dashboard", "Cupcakes + eggless/gluten-free add-ons", 4.5),
        },
        "page_count": {
            "one_pager": SlotOptionMeta("one_pager", "1 kg single-tier (10–15 guests)", 2.0),
            "small_3_5": SlotOptionMeta("small_3_5", "2 kg two-tier (25 guests)", 4.5),
            "medium_6_10": SlotOptionMeta("medium_6_10", "2.5–3 kg two-tier (30–35 guests)", 7.0),
            "large_10_plus": SlotOptionMeta("large_10_plus", "3.5+ kg multi-tier + dessert table", 11.0),
        },
        "booking_scheduling": {
            "none": SlotOptionMeta("none", "Bakery counter pickup only", 0.0),
            "request_callback": SlotOptionMeta("request_callback", "Scheduled IST pickup or local courier", 1.0),
            "live_calendar": SlotOptionMeta("live_calendar", "Chilled van delivery & venue setup", 3.0),
        },
        "content_owner": {
            "client_supplied": SlotOptionMeta("client_supplied", "Client-confirmed inscription & color", 0.5),
            "collaborative_polish": SlotOptionMeta("collaborative_polish", "Custom acrylic topper + piped finish", 1.5),
            "agency_copywriting": SlotOptionMeta("agency_copywriting", "Bespoke fondant artwork & theme", 4.0),
        },
        "languages": {
            "single_language": SlotOptionMeta("single_language", "Single-language inscription/card", 0.0),
            "bilingual": SlotOptionMeta("bilingual", "Bilingual card/inscription (EN/HI)", 1.0),
            "multi_region": SlotOptionMeta("multi_region", "Custom calligraphy gift cards", 2.5),
        },
        "hosting_domain": {
            "client_managed": SlotOptionMeta("client_managed", "Standard bakery box", 0.5),
            "managed_setup": SlotOptionMeta("managed_setup", "Reinforced cake box + ice pack", 1.5),
            "enterprise_ci_cd": SlotOptionMeta("enterprise_ci_cd", "Insulated travel crate & server kit", 3.5),
        },
        "revisions": {
            "one_round": SlotOptionMeta("one_round", "1 final flavor & wording sign-off", 0.5),
            "two_rounds": SlotOptionMeta("two_rounds", "2 sketch & color adjustments", 1.5),
            "unlimited_sprint": SlotOptionMeta("unlimited_sprint", "Pre-event tasting box + revisions", 4.0),
        },
        "acceptance_criteria": {
            "visual_signoff": SlotOptionMeta("visual_signoff", "Photo check before dispatch", 0.5),
            "checklist_qa": SlotOptionMeta("checklist_qa", "Weight (kg/g) & allergen label QA", 1.5),
            "full_uat_accessibility": SlotOptionMeta("full_uat_accessibility", "Tasting sign-off & venue placement QA", 3.0),
        },
    },
}

EFFORT_TABLE = EFFORT_TABLES_BY_DOMAIN["digital_web"]


def normalize_template_id(template_id: str | None) -> str | None:
    """Normalize a Studio scoping template identifier to a canonical id or None."""
    clean = (template_id or "").strip().lower()
    if clean in ("web_app", "design_branding", "custom_orders", "consulting"):
        return clean
    return None


TEMPLATE_PROFILES: dict[str, dict[str, Any]] = {
    "web_app": {
        "domain": "digital_web",
        "extractor_hint": (
            "DOMAIN PROFILE (Web / App Development): Focus on screens/pages, user login/accounts, "
            "admin/CMS editing, booking or payment integration, hosting/DNS, and responsiveness."
        ),
        "builder_hint": (
            "TEMPLATE PROFILE: Web / App Development (prioritize technical scope splits such as "
            "auth/accounts, CMS editing, checkout flows, and hosting/SSL)."
        ),
        "slot_labels": {},
        "option_labels": {},
    },
    "design_branding": {
        "domain": "digital_web",
        "extractor_hint": (
            "DOMAIN PROFILE (Design / Branding): Focus on brand identity concepts, logo variations, "
            "typography/color system, packaging labels, social templates, Figma/AI source files, and revision rounds."
        ),
        "builder_hint": (
            "TEMPLATE PROFILE: Design / Branding (interpret scope splits as brand concepts, packaging/social "
            "deliverables, source-file handover, client presentation cadence, and revision rounds)."
        ),
        "slot_labels": {
            "ordering_payment": "Milestone & Licensing Flow",
            "user_accounts": "Shared Client Asset Portal",
            "admin_editing": "Brand Kit & Template System",
            "page_count": "Concept & Asset Deliverables",
            "booking_scheduling": "Review & Presentation Cadence",
            "content_owner": "Copy, Assets & Source Files",
            "languages": "Packaging & Copy Languages",
            "hosting_domain": "Print Prep & Export Formats",
            "revisions": "Design Revision Rounds",
            "acceptance_criteria": "Print & Digital Asset QA",
        },
        "option_labels": {
            "page_count": {
                "one_pager": "Core logo & color palette kit",
                "small_3_5": "Brand identity + 3–5 packaging/social assets",
                "medium_6_10": "Full brand book + 6–10 collateral templates",
                "large_10_plus": "Multi-line brand system (10+ packaging/social assets)",
            },
            "admin_editing": {
                "static_code": "Final exported PNG/PDF files only",
                "basic_cms": "Editable Canva / Figma social templates",
                "custom_dashboard": "Full Figma component library & brand portal",
            },
            "content_owner": {
                "client_supplied": "Client supplies final brand copy & product photos",
                "collaborative_polish": "Client brief + light tagline/layout polish",
                "agency_copywriting": "Full brand messaging, moodboards & custom artwork",
            },
            "revisions": {
                "one_round": "1 consolidated concept & color revision",
                "two_rounds": "2 structured design revision rounds",
                "unlimited_sprint": "Iterative sprint refinements until sign-off",
            },
            "hosting_domain": {
                "client_managed": "Web-ready PNG/SVG/PDF export pack",
                "managed_setup": "Print-ready CMYK + editable Figma/AI source files",
                "enterprise_ci_cd": "Full print vendor coordination & press proofs",
            },
        },
    },
    "custom_orders": {
        "domain": "product_order",
        "extractor_hint": (
            "DOMAIN PROFILE (Custom Orders / Events): Focus on unit/guest quantities, flavors or materials, "
            "dietary/custom variants, packaging, IST pickup/delivery timing, and UPI advance payment."
        ),
        "builder_hint": (
            "TEMPLATE PROFILE: Custom Orders / Events (physical/food fulfillment in INR, IST pickup/delivery, "
            "custom variants, packaging, and UPI/WhatsApp ordering)."
        ),
        "slot_labels": {},
        "option_labels": {},
    },
    "consulting": {
        "domain": "digital_web",
        "extractor_hint": (
            "DOMAIN PROFILE (Consulting): Focus on discovery workshops vs async audits, stakeholder access, "
            "KPI/analytics baseline, SOP playbooks, 30-day rollout roadmaps, and weekly cadence in IST."
        ),
        "builder_hint": (
            "TEMPLATE PROFILE: Consulting (interpret scope splits as async audit vs live workshops, "
            "SOP documentation depth, stakeholder cadence, and post-audit retainer)."
        ),
        "slot_labels": {
            "ordering_payment": "Engagement & Retainer Billing",
            "user_accounts": "Stakeholder Workspace Access",
            "admin_editing": "KPI Dashboards & SOP Tooling",
            "page_count": "Audit & Playbook Scope",
            "booking_scheduling": "Workshop & Readout Cadence (IST)",
            "content_owner": "Data Access & Playbook Authoring",
            "languages": "Documentation Language",
            "hosting_domain": "Workspace & Knowledge Base Setup",
            "revisions": "Strategy Iteration Cycles",
            "acceptance_criteria": "Executive Readout & Handoff QA",
        },
        "option_labels": {
            "page_count": {
                "one_pager": "Focused 1-area diagnostic memo",
                "small_3_5": "Core funnel/ops audit + 3–5 SOP playbooks",
                "medium_6_10": "Full org audit + 30-day roadmap & 6–10 SOPs",
                "large_10_plus": "Multi-department transformation blueprint",
            },
            "booking_scheduling": {
                "none": "Async written audit report only",
                "request_callback": "Async audit + weekly IST check-in call",
                "live_calendar": "Weekly live stakeholder workshops & readout",
            },
            "admin_editing": {
                "static_code": "Static PDF / Docs strategy deliverables",
                "basic_cms": "Editable Notion SOP playbook workspace",
                "custom_dashboard": "Interactive KPI tracker + team SOP hub",
            },
            "revisions": {
                "one_round": "1 consolidated executive feedback cycle",
                "two_rounds": "2 structured roadmap & SOP review cycles",
                "unlimited_sprint": "Weekly sprint coaching & ongoing iterations",
            },
        },
    },
}


def resolve_domain_for_template(
    template_id: str | None,
    sanitized_text: str,
    confirmed_summaries: Iterable[str] = (),
) -> ProjectDomain:
    """Resolve effective ProjectDomain, honoring an explicit Studio template_id first."""
    clean_tmpl = normalize_template_id(template_id)
    if clean_tmpl and clean_tmpl in TEMPLATE_PROFILES:
        return TEMPLATE_PROFILES[clean_tmpl]["domain"]
    return detect_project_domain(sanitized_text, confirmed_summaries)


def detect_project_domain(
    sanitized_text: str,
    confirmed_summaries: Iterable[str] = (),
) -> ProjectDomain:
    """Detect whether the client request is a physical product/food order or a digital/web build."""
    corpus = f"{sanitized_text} {' '.join(confirmed_summaries)}".lower()
    product_hits = sum(1 for term in _PRODUCT_ORDER_TERMS if term in corpus)
    digital_hits = sum(1 for term in _DIGITAL_WEB_TERMS if term in corpus)
    if product_hits > digital_hits and product_hits > 0:
        return "product_order"
    return "digital_web"


def get_slot_label(
    slot: str,
    *,
    domain: ProjectDomain = "digital_web",
    template_id: str | None = None,
) -> str:
    """Return human-readable slot label tailored to the active domain or template."""
    clean_tmpl = normalize_template_id(template_id)
    if clean_tmpl:
        override = TEMPLATE_PROFILES.get(clean_tmpl, {}).get("slot_labels", {}).get(slot)
        if override:
            return override
    return SLOT_LABELS_BY_DOMAIN.get(domain, SLOT_LABELS).get(slot, slot)


def get_slot_option_meta(
    slot: str,
    option: str,
    *,
    domain: ProjectDomain = "digital_web",
    template_id: str | None = None,
) -> SlotOptionMeta:
    """Return deterministic effort metadata for a slot option in the given domain/template."""
    table = EFFORT_TABLES_BY_DOMAIN.get(domain, EFFORT_TABLE)
    slot_options = table.get(slot)
    if not slot_options or option not in slot_options:
        raise ValueError(f"Unknown slot/option pair: {slot}={option}")
    meta = slot_options[option]
    clean_tmpl = normalize_template_id(template_id)
    if clean_tmpl:
        custom_label = (
            TEMPLATE_PROFILES.get(clean_tmpl, {})
            .get("option_labels", {})
            .get(slot, {})
            .get(option)
        )
        if custom_label:
            return SlotOptionMeta(meta.option, custom_label, meta.hours)
    return meta


def calculate_option_effort(
    slot: str,
    option: str,
    *,
    domain: ProjectDomain = "digital_web",
    hourly_rate: float = DEFAULT_HOURLY_RATE,
    custom_hours: float | None = None,
) -> tuple[float, float]:
    """Compute (hours, cost) for a slot option using the domain effort table or custom hours."""
    meta = get_slot_option_meta(slot, option, domain=domain)
    hours = float(custom_hours) if custom_hours is not None else meta.hours
    cost = round(hours * float(hourly_rate), 2)
    return hours, cost


DEFAULT_SLOTS_BY_ROLE: dict[str, dict[str, str]] = {
    "lean": {
        "ordering_payment": "enquiry_form",
        "user_accounts": "none",
        "admin_editing": "static_code",
        "page_count": "one_pager",
        "booking_scheduling": "none",
        "content_owner": "client_supplied",
        "languages": "single_language",
        "hosting_domain": "client_managed",
        "revisions": "one_round",
        "acceptance_criteria": "visual_signoff",
    },
    "typical": {
        "ordering_payment": "enquiry_form",
        "user_accounts": "guest_checkout",
        "admin_editing": "basic_cms",
        "page_count": "small_3_5",
        "booking_scheduling": "request_callback",
        "content_owner": "collaborative_polish",
        "languages": "single_language",
        "hosting_domain": "managed_setup",
        "revisions": "two_rounds",
        "acceptance_criteria": "checklist_qa",
    },
    "thorough": {
        "ordering_payment": "full_checkout",
        "user_accounts": "member_portal",
        "admin_editing": "custom_dashboard",
        "page_count": "medium_6_10",
        "booking_scheduling": "live_calendar",
        "content_owner": "agency_copywriting",
        "languages": "bilingual",
        "hosting_domain": "enterprise_ci_cd",
        "revisions": "unlimited_sprint",
        "acceptance_criteria": "full_uat_accessibility",
    },
}

_OPTION_ALIAS_RULES: dict[str, list[tuple[str, tuple[str, ...]]]] = {
    "ordering_payment": [
        ("full_checkout", ("full", "checkout", "cart", "online payment", "card", "razorpay", "stripe")),
        ("enquiry_form", ("whatsapp", "upi", "advance", "deposit", "enquiry", "inquiry", "lead", "form")),
        ("none", ("none", "cash", "pay on pickup", "counter", "offline", "no ordering")),
    ],
    "user_accounts": [
        ("member_portal", ("portal", "login", "member", "account", "profile", "reorder")),
        ("guest_checkout", ("guest", "track", "sms", "link", "status", "confirmation")),
        ("none", ("none", "no user", "no account", "whatsapp")),
    ],
    "admin_editing": [
        ("custom_dashboard", ("custom", "dashboard", "cupcake", "both", "all add-on", "desert", "dessert")),
        ("basic_cms", ("cms", "basic", "editor", "eggless", "gluten", "dietary", "add-on", "blog")),
        ("static_code", ("static", "standard", "developer", "no add-on", "as quoted", "none")),
    ],
    "page_count": [
        ("large_10_plus", ("10+", "large", "3.5", "dessert table", "multi-tier", "catalog")),
        ("medium_6_10", ("6", "medium", "2.5", "3 kg", "30", "35")),
        ("small_3_5", ("3", "5", "small", "2 kg", "two-tier", "two tier", "25")),
        ("one_pager", ("one", "single", "1 kg", "landing", "10")),
    ],
    "booking_scheduling": [
        ("live_calendar", ("live", "calendar", "chilled", "van", "venue", "availability")),
        ("request_callback", ("request", "callback", "pickup", "delivery", "courier", "scheduled", "ist")),
        ("none", ("none", "counter", "no sched")),
    ],
    "content_owner": [
        ("agency_copywriting", ("agency", "bespoke", "fondant", "full copy", "artwork")),
        ("collaborative_polish", ("polish", "collaborative", "topper", "palette", "light")),
        ("client_supplied", ("client", "supplied", "confirmed", "inscription")),
    ],
    "languages": [
        ("multi_region", ("multi", "3+", "calligraphy")),
        ("bilingual", ("bilingual", "2", "hindi", "en/hi")),
        ("single_language", ("single", "english", "one", "none")),
    ],
    "hosting_domain": [
        ("enterprise_ci_cd", ("enterprise", "ci/cd", "staging", "insulated", "crate")),
        ("managed_setup", ("managed", "ssl", "reinforced", "ice pack", "travel")),
        ("client_managed", ("client", "standard", "bakery box", "none")),
    ],
    "revisions": [
        ("unlimited_sprint", ("unlimited", "sprint", "tasting")),
        ("two_rounds", ("two", "2")),
        ("one_round", ("one", "1", "final")),
    ],
    "acceptance_criteria": [
        ("full_uat_accessibility", ("uat", "accessibility", "formal", "tasting")),
        ("checklist_qa", ("qa", "checklist", "allergen", "weight", "cross-browser")),
        ("visual_signoff", ("visual", "photo", "spot", "signoff")),
    ],
}


def _unwrap_slot_value(raw_val: Any) -> str:
    """Extract a scalar string from nested dicts, lists, or booleans returned by LLMs."""
    if isinstance(raw_val, dict):
        for key in ("option", "selected", "choice", "value", "key", "name", "label", "meaning"):
            if key in raw_val and raw_val[key] is not None:
                return _unwrap_slot_value(raw_val[key])
        if len(raw_val) == 1:
            only_val = next(iter(raw_val.values()))
            return _unwrap_slot_value(only_val)
        return " ".join(f"{k} {v}" for k, v in raw_val.items())
    if isinstance(raw_val, (list, tuple, set)):
        return " ".join(_unwrap_slot_value(item) for item in raw_val)
    if isinstance(raw_val, bool):
        return "yes" if raw_val else "none"
    if raw_val is None:
        return ""
    return str(raw_val).strip()


def coerce_slot_option(
    slot: str,
    raw_val: Any,
    *,
    domain: ProjectDomain = "digital_web",
    role: str = "typical",
) -> str:
    """Coerce an arbitrary LLM slot output into a valid discrete literal for `slot`."""
    table = EFFORT_TABLES_BY_DOMAIN.get(domain, EFFORT_TABLE)
    allowed_map = table[slot]
    allowed_keys = list(allowed_map.keys())
    fallback_opt = DEFAULT_SLOTS_BY_ROLE.get(role, DEFAULT_SLOTS_BY_ROLE["typical"])[slot]

    if isinstance(raw_val, bool):
        return allowed_keys[1] if raw_val and len(allowed_keys) > 1 else allowed_keys[0]

    text = _unwrap_slot_value(raw_val)
    if not text:
        return fallback_opt

    slug = text.lower().strip().replace("-", "_").replace(" ", "_")
    if slug in allowed_map:
        return slug

    norm = text.lower().strip()
    # Match exact or substring against domain labels and canonical keys.
    for opt_key, meta in allowed_map.items():
        if norm == meta.label.lower() or opt_key.replace("_", " ") in norm:
            return opt_key
    for opt_key, meta in allowed_map.items():
        if norm in meta.label.lower():
            return opt_key

    # Match domain-adapted aliases and descriptive keywords.
    for opt_key, keywords in _OPTION_ALIAS_RULES.get(slot, []):
        if opt_key in allowed_map and any(kw in norm for kw in keywords):
            return opt_key

    return fallback_opt


_SLOT_KEY_ALIAS_WORDS: dict[str, tuple[str, ...]] = {
    "ordering_payment": ("ordering", "payment", "checkout", "order_flow", "upi"),
    "user_accounts": ("user_account", "accounts", "login", "portal", "tracking", "order_update"),
    "admin_editing": ("admin", "cms", "editing", "dietary", "add_on", "addon", "cupcake", "eggless"),
    "page_count": ("page", "pages", "portion", "tier", "size", "weight", "scope"),
    "booking_scheduling": ("booking", "schedul", "pickup", "delivery", "calendar", "fulfillment"),
    "content_owner": ("content", "copy", "design", "inscription", "topper"),
    "languages": ("language", "local", "bilingual", "card_message"),
    "hosting_domain": ("hosting", "domain", "dns", "packaging", "cold_handling", "box"),
    "revisions": ("revision", "tasting", "feedback", "rounds"),
    "acceptance_criteria": ("acceptance", "allergen", "qa", "uat", "signoff"),
}


def _slugify_key(key: str) -> str:
    # Convert camelCase or punctuation/spaces into lowercase snake_case.
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", key.strip())
    return re.sub(r"[^a-z0-9]+", "_", spaced.lower()).strip("_")


def _normalize_slot_keys(
    candidate: dict[str, Any],
    *,
    domain: ProjectDomain = "digital_web",
) -> tuple[dict[str, Any], int]:
    """Map exact, label-derived, or fuzzy LLM keys onto the canonical 10 slot keys."""
    normalized: dict[str, Any] = {}
    label_to_slot = {
        _slugify_key(label): slot
        for slot, label in SLOT_LABELS_BY_DOMAIN.get(domain, SLOT_LABELS).items()
    }
    all_label_to_slot = {
        _slugify_key(label): slot
        for domain_labels in SLOT_LABELS_BY_DOMAIN.values()
        for slot, label in domain_labels.items()
    }

    exact_matches = 0
    for slot in EFFORT_TABLE:
        if slot in candidate:
            normalized[slot] = candidate[slot]
            exact_matches += 1

    fuzzy_matches = 0
    for raw_key, raw_val in candidate.items():
        if raw_key in EFFORT_TABLE:
            continue
        key_slug = _slugify_key(str(raw_key))
        target_slot = label_to_slot.get(key_slug) or all_label_to_slot.get(key_slug)
        if not target_slot:
            for slot_name, alias_tokens in _SLOT_KEY_ALIAS_WORDS.items():
                if key_slug == slot_name or any(tok in key_slug for tok in alias_tokens):
                    target_slot = slot_name
                    break
        if target_slot and target_slot not in normalized:
            normalized[target_slot] = raw_val
            fuzzy_matches += 1

    return normalized, exact_matches + fuzzy_matches


def normalize_builder_slots(
    raw_payload: dict[str, Any],
    *,
    domain: ProjectDomain = "digital_web",
    role: str = "typical",
) -> DecisionSlots:
    """Normalize a raw parsed JSON object from a builder LLM into validated DecisionSlots."""
    if not isinstance(raw_payload, dict):
        raise ValueError("Builder output must be a JSON object.")

    candidate: dict[str, Any] = raw_payload
    for wrapper_key in ("slots", "decision_slots", "builder_slots", "result", "data"):
        if wrapper_key in raw_payload and isinstance(raw_payload[wrapper_key], dict):
            candidate = raw_payload[wrapper_key]
            break

    mapped, matched_keys = _normalize_slot_keys(candidate, domain=domain)
    if matched_keys == 0:
        lower_keys = {str(k).strip().lower() for k in candidate}
        if lower_keys & {"error", "errors", "message", "detail"}:
            raise ValueError("Builder JSON returned an error object instead of decision slots.")

    coerced = {
        slot: coerce_slot_option(
            slot,
            mapped.get(slot),
            domain=domain,
            role=role,
        )
        for slot in EFFORT_TABLE
    }
    return DecisionSlots.model_validate(coerced)
