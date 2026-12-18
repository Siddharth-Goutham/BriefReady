from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import urllib.error
import urllib.request
from pathlib import Path

from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from services.builder_agents import BuilderAgentError, ParallelBuilderGraph
from services.decision_slots import DEFAULT_HOURLY_RATE, normalize_template_id
from services.demo_store import (
    DEMO_ACCOUNT,
    DEMO_WORKSPACE_TOKEN,
    DOMAIN_TEMPLATES,
    PLAN_CATALOG,
    DemoStore,
    QuotaExceededError,
)
from services.extractor import ExtractorError, QuoteLockedExtractor
from services.export_service import (
    build_scope_agreement_pdf,
    build_whatsapp_summary,
    safe_pdf_filename,
)
from services.fork_engine import ForkEngine
from services.input_guard import InputGuard, InputGuardError
from services.llm_provider import LLMProvider, LLMProviderError
from services.quote_gate import QuoteGate
from services.schemas import ConfirmedItem, ExtractionResult, MissingItem, UnclearItem
from services.scope_cache import (
    ScopeCacheStore,
    compute_extract_cache_key,
    compute_forks_cache_key,
)
from services.share_store import ShareStore, resolve_sqlite_path


def create_app(
    test_config: dict | None = None,
    llm_provider: LLMProvider | None = None,
) -> Flask:
    """Create and configure the BriefReady Flask application."""
    app = Flask(__name__)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    provider = llm_provider or LLMProvider.from_env(
        timeout=float(app.config.get("LLM_TIMEOUT_SECONDS", 30))
    )
    input_guard = InputGuard(
        max_chars=int(app.config.get("MAX_CLIENT_MESSAGE_CHARS", 8000))
    )
    quote_gate = QuoteGate()
    extractor = QuoteLockedExtractor(
        provider=provider,
        input_guard=input_guard,
        quote_gate=quote_gate,
    )
    builder_graph = ParallelBuilderGraph(provider=provider)
    fork_engine = ForkEngine(top_n=3)
    raw_db_url = str(app.config.get("DATABASE_URL") or os.getenv("BRIEFREADY_DB_PATH", "")).strip()
    if test_config and test_config.get("TESTING") and "DATABASE_URL" not in test_config:
        raw_db_url = "sqlite:///:memory:"
    db_path = resolve_sqlite_path(
        raw_db_url,
        Path(__file__).resolve().parent,
    )
    share_store = ShareStore(db_path=db_path)
    scope_cache = ScopeCacheStore(db_path=db_path)
    demo_store = DemoStore(db_path=db_path, share_store=share_store)

    app.extensions["llm_provider"] = provider
    app.extensions["input_guard"] = input_guard
    app.extensions["quote_gate"] = quote_gate
    app.extensions["extractor"] = extractor
    app.extensions["builder_graph"] = builder_graph
    app.extensions["fork_engine"] = fork_engine
    app.extensions["share_store"] = share_store
    app.extensions["scope_cache"] = scope_cache
    app.extensions["demo_store"] = demo_store

    def _razorpay_credentials() -> tuple[str, str]:
        key_id = (
            os.getenv("RAZORPAY_KEY_ID", "")
            or str(app.config.get("RAZORPAY_KEY_ID", ""))
        ).strip()
        key_secret = (
            os.getenv("RAZORPAY_KEY_SECRET", "")
            or str(app.config.get("RAZORPAY_KEY_SECRET", ""))
        ).strip()
        return key_id, key_secret

    def _create_razorpay_order_http(
        key_id: str, key_secret: str, amount_paise: int, plan_tier: str, receipt: str
    ) -> dict:
        custom_creator = app.extensions.get("razorpay_order_creator")
        if callable(custom_creator):
            return custom_creator(key_id, key_secret, amount_paise, plan_tier, receipt)
        auth_bytes = f"{key_id}:{key_secret}".encode("utf-8")
        auth_header = "Basic " + base64.b64encode(auth_bytes).decode("ascii")
        body = json.dumps(
            {
                "amount": amount_paise,
                "currency": "INR",
                "receipt": receipt[:40],
                "notes": {"plan_tier": plan_tier},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.razorpay.com/v1/orders",
            data=body,
            headers={
                "Authorization": auth_header,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310
            return json.loads(resp.read().decode("utf-8"))

    def _is_authenticated_token(token: str | None) -> bool:
        return bool(token and demo_store.workspace_exists(token))

    def _get_demo_bootstrap() -> dict:
        token = session.get("workspace_token")
        key_id, key_secret = _razorpay_credentials()
        rzp_configured = bool(key_id and key_secret)
        if _is_authenticated_token(token):
            email = session.get("demo_user_email") or DEMO_ACCOUNT["email"]
            demo_store.ensure_workspace_account(token, email)
            briefs = demo_store.list_workspace_briefs(token)
            billing = demo_store.get_billing_status(
                token, razorpay_configured=rzp_configured
            )
            profile = demo_store.get_profile(
                token, email=email, razorpay_configured=rzp_configured
            )
            return {
                "active": True,
                "workspace_token": token,
                "user_email": email,
                "briefs": briefs,
                "billing": billing,
                "profile": profile,
                "templates": list(DOMAIN_TEMPLATES.values()),
            }
        return {
            "active": False,
            "workspace_token": None,
            "user_email": None,
            "briefs": [],
            "billing": None,
            "profile": None,
            "templates": list(DOMAIN_TEMPLATES.values()),
        }

    @app.get("/")
    def workspace():
        token = session.get("workspace_token")
        if not _is_authenticated_token(token):
            return redirect(url_for("login_page"))
        return render_template(
            "index.html",
            app_name=app.config["APP_NAME"],
            app_subtitle=app.config["APP_SUBTITLE"],
            max_chars=input_guard.max_chars,
            llm_status=Config.llm_status(),
            user_email=session.get("demo_user_email") or DEMO_ACCOUNT["email"],
            demo_bootstrap=_get_demo_bootstrap(),
        )

    @app.get("/login")
    def login_page():
        if _is_authenticated_token(session.get("workspace_token")):
            return redirect(url_for("workspace"))
        return render_template(
            "login.html",
            app_name=app.config["APP_NAME"],
            app_subtitle=app.config["APP_SUBTITLE"],
            demo_account=DEMO_ACCOUNT,
        )

    @app.post("/api/auth/register")
    @app.post("/api/auth/signup")
    def auth_register():
        payload = request.get_json(silent=True) or {}
        if not payload and request.form:
            payload = request.form.to_dict()

        raw_full_name = (
            payload.get("display_name")
            if payload.get("display_name") is not None
            else payload.get("full_name")
        )
        display_name = str(raw_full_name or "")
        email = (payload.get("email") or "").strip().lower()
        password = str(payload.get("password") or "")
        if "confirm_password" in payload:
            confirm_password = str(payload.get("confirm_password") or "")
            if password != confirm_password:
                return jsonify({"error": "Passwords do not match."}), 400

        key_id, key_secret = _razorpay_credentials()
        rzp_configured = bool(key_id and key_secret)
        try:
            user = demo_store.register_user(
                email,
                password,
                display_name=display_name,
                razorpay_configured=rzp_configured,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except FileExistsError as exc:
            return jsonify({"error": str(exc)}), 409

        session["workspace_token"] = user["workspace_token"]
        session["demo_user_email"] = user["email"]
        return (
            jsonify(
                {
                    "authenticated": True,
                    "email": user["email"],
                    "display_name": user["display_name"],
                    "workspace_token": user["workspace_token"],
                    "redirect_url": url_for("workspace"),
                    "briefs": [],
                    "billing": user["billing"],
                }
            ),
            201,
        )

    @app.post("/api/auth/login")
    def auth_login():
        payload = request.get_json(silent=True) or {}
        if not payload and request.form:
            payload = request.form.to_dict()

        email = (payload.get("email") or "").strip()
        password = str(payload.get("password") or "")
        if not email or not password:
            return jsonify({"error": "Please enter both email and password."}), 400

        user = demo_store.authenticate_user(email, password)
        if user is None:
            return jsonify(
                {"error": "Invalid email or password. Use the demo credentials below or create a new account."}
            ), 401

        workspace_token = user["workspace_token"]
        session["workspace_token"] = workspace_token
        session["demo_user_email"] = user["email"]
        briefs = demo_store.list_workspace_briefs(workspace_token)
        key_id, key_secret = _razorpay_credentials()
        billing = demo_store.get_billing_status(
            workspace_token, razorpay_configured=bool(key_id and key_secret)
        )
        return jsonify(
            {
                "authenticated": True,
                "email": user["email"],
                "workspace_token": workspace_token,
                "redirect_url": url_for("workspace"),
                "briefs": briefs,
                "billing": billing,
            }
        )

    @app.post("/api/auth/logout")
    def auth_logout():
        session.pop("workspace_token", None)
        session.pop("demo_user_email", None)
        return jsonify(
            {
                "authenticated": False,
                "redirect_url": url_for("login_page"),
            }
        )

    @app.get("/api/profile")
    def get_user_profile():
        token = session.get("workspace_token")
        if not _is_authenticated_token(token):
            return jsonify({"error": "Authentication required."}), 401
        key_id, key_secret = _razorpay_credentials()
        return jsonify(
            demo_store.get_profile(
                token,
                email=session.get("demo_user_email") or "",
                razorpay_configured=bool(key_id and key_secret),
            )
        )

    @app.put("/api/profile")
    @app.post("/api/profile")
    def update_user_profile():
        token = session.get("workspace_token")
        if not _is_authenticated_token(token):
            return jsonify({"error": "Authentication required."}), 401
        payload = request.get_json(silent=True) or {}
        has_display = "display_name" in payload
        has_company = "company_name" in payload
        key_id, key_secret = _razorpay_credentials()
        rzp_configured = bool(key_id and key_secret)
        try:
            profile, billing = demo_store.update_profile(
                token,
                display_name=str(payload.get("display_name") or "") if has_display else None,
                company_name=str(payload.get("company_name") or "") if has_company else None,
                email=session.get("demo_user_email") or "",
                razorpay_configured=rzp_configured,
            )
        except PermissionError as exc:
            billing = demo_store.get_billing_status(
                token, razorpay_configured=rzp_configured
            )
            return (
                jsonify(
                    {
                        "error": str(exc),
                        "code": "PLAN_UPGRADE_REQUIRED",
                        "required_plan": "studio",
                        "billing": billing,
                    }
                ),
                403,
            )
        return jsonify({"profile": profile, "billing": billing})

    @app.post("/api/auth/change-password")
    def auth_change_password():
        token = session.get("workspace_token")
        if not _is_authenticated_token(token):
            return jsonify({"error": "Authentication required."}), 401
        payload = request.get_json(silent=True) or {}
        try:
            demo_store.change_password(
                token,
                email=session.get("demo_user_email") or "",
                current_password=str(payload.get("current_password") or ""),
                new_password=str(payload.get("new_password") or ""),
                confirm_password=str(payload.get("confirm_password") or ""),
            )
        except PermissionError as exc:
            return jsonify({"error": str(exc)}), 403
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({"updated": True, "message": "Password updated successfully."})

    @app.get("/api/demo/workspace")
    def get_demo_workspace():
        return jsonify(_get_demo_bootstrap())

    @app.get("/api/workspace/briefs")
    def list_workspace_briefs():
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        key_id, key_secret = _razorpay_credentials()
        return jsonify(
            {
                "briefs": demo_store.list_workspace_briefs(token),
                "billing": demo_store.get_billing_status(
                    token, razorpay_configured=bool(key_id and key_secret)
                ),
            }
        )

    @app.post("/api/workspace/briefs")
    def save_workspace_brief():
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        payload = request.get_json(silent=True) or {}
        key_id, key_secret = _razorpay_credentials()
        rzp_configured = bool(key_id and key_secret)

        allowed, billing = demo_store.can_create_brief(
            token,
            payload.get("brief_key"),
            razorpay_configured=rzp_configured,
        )
        if not allowed:
            return (
                jsonify(
                    {
                        "error": "Starter plan limit reached (3/3 briefs used this month). Upgrade to Pro (₹199/mo) for unlimited briefs.",
                        "code": "QUOTA_EXCEEDED",
                        "billing": billing,
                    }
                ),
                402,
            )

        raw_rate = payload.get("hourly_rate", DEFAULT_HOURLY_RATE)
        try:
            hourly_rate = float(raw_rate)
            if hourly_rate <= 0:
                hourly_rate = DEFAULT_HOURLY_RATE
        except (TypeError, ValueError):
            hourly_rate = DEFAULT_HOURLY_RATE

        try:
            saved = demo_store.upsert_brief(
                token,
                brief_key=payload.get("brief_key"),
                project_title=payload.get("project_title") or "Client Project Brief",
                client_message=payload.get("client_message") or "",
                brief_draft=payload.get("brief_draft") or "",
                extraction_payload=payload.get("extraction_payload"),
                fork_analysis=payload.get("fork_analysis"),
                hourly_rate=hourly_rate,
                domain=payload.get("domain") or "digital_web",
                share_slug=payload.get("share_slug"),
                checked_deliverables=payload.get("checked_deliverables"),
            )
        except QuotaExceededError as exc:
            return (
                jsonify(
                    {
                        "error": str(exc),
                        "code": "QUOTA_EXCEEDED",
                        "billing": exc.billing,
                    }
                ),
                402,
            )

        return jsonify(
            {
                "brief": saved,
                "briefs": demo_store.list_workspace_briefs(token),
                "billing": demo_store.get_billing_status(
                    token, razorpay_configured=rzp_configured
                ),
            }
        )

    @app.get("/api/workspace/briefs/<brief_key>")
    def get_workspace_brief(brief_key: str):
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        record = demo_store.get_brief(token, brief_key)
        if record is None:
            return jsonify({"error": "Brief not found."}), 404
        return jsonify({"brief": record})

    @app.post("/api/workspace/briefs/<brief_key>/complete")
    @app.post("/api/briefs/<brief_key>/complete")
    def complete_workspace_brief(brief_key: str):
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        updated = demo_store.mark_brief_done(token, brief_key)
        if updated is None:
            return jsonify({"error": "Brief not found."}), 404
        key_id, key_secret = _razorpay_credentials()
        return jsonify(
            {
                "brief": updated,
                "briefs": demo_store.list_workspace_briefs(token),
                "billing": demo_store.get_billing_status(
                    token, razorpay_configured=bool(key_id and key_secret)
                ),
            }
        )

    @app.get("/api/briefs/<brief_key>/export/pdf")
    @app.get("/api/workspace/briefs/<brief_key>/export/pdf")
    def export_brief_pdf(brief_key: str):
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        key_id, key_secret = _razorpay_credentials()
        rzp_configured = bool(key_id and key_secret)
        billing = demo_store.get_billing_status(
            token, razorpay_configured=rzp_configured
        )
        if billing["plan_tier"] not in ("pro", "studio"):
            return (
                jsonify(
                    {
                        "error": "Upgrade to Pro (₹199/mo) to export Branded PDFs.",
                        "code": "PLAN_UPGRADE_REQUIRED",
                        "required_plan": "pro",
                        "billing": billing,
                    }
                ),
                403,
            )

        brief = demo_store.get_brief(token, brief_key)
        if brief is None:
            return jsonify({"error": "Brief not found."}), 404

        profile = demo_store.get_profile(
            token,
            email=session.get("demo_user_email") or "",
            razorpay_configured=rzp_configured,
        )
        share_url = (
            url_for("client_share_page", slug=brief["share_slug"], _external=True)
            if brief.get("share_slug")
            else None
        )
        pdf_bytes = build_scope_agreement_pdf(
            brief,
            plan_tier=billing["plan_tier"],
            share_url=share_url,
            company_name=billing.get("company_name") or "",
            display_name=profile.get("display_name") or "",
        )
        filename = safe_pdf_filename(brief.get("project_title"))
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/briefs/<brief_key>/export/whatsapp")
    @app.get("/api/workspace/briefs/<brief_key>/export/whatsapp")
    def export_brief_whatsapp(brief_key: str):
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        key_id, key_secret = _razorpay_credentials()
        billing = demo_store.get_billing_status(
            token, razorpay_configured=bool(key_id and key_secret)
        )
        if billing["plan_tier"] not in ("pro", "studio"):
            return (
                jsonify(
                    {
                        "error": "Upgrade to Pro (₹199/mo) to export WhatsApp summaries.",
                        "code": "PLAN_UPGRADE_REQUIRED",
                        "required_plan": "pro",
                        "billing": billing,
                    }
                ),
                403,
            )

        brief = demo_store.get_brief(token, brief_key)
        if brief is None:
            return jsonify({"error": "Brief not found."}), 404

        share_url = (
            url_for("client_share_page", slug=brief["share_slug"], _external=True)
            if brief.get("share_slug")
            else None
        )
        return jsonify(
            build_whatsapp_summary(
                brief,
                share_url=share_url,
                plan_tier=billing["plan_tier"],
                company_name=billing.get("company_name") or "",
            )
        )

    @app.get("/api/templates")
    def list_domain_templates():
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        key_id, key_secret = _razorpay_credentials()
        billing = demo_store.get_billing_status(
            token, razorpay_configured=bool(key_id and key_secret)
        )
        return jsonify(
            {
                "templates": list(DOMAIN_TEMPLATES.values()),
                "allowed": billing["plan_tier"] == "studio",
                "billing": billing,
            }
        )

    @app.put("/api/briefs/<brief_key>/forks")
    @app.put("/api/workspace/briefs/<brief_key>/forks")
    def update_workspace_brief_forks(brief_key: str):
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        key_id, key_secret = _razorpay_credentials()
        billing = demo_store.get_billing_status(
            token, razorpay_configured=bool(key_id and key_secret)
        )
        if billing["plan_tier"] not in ("pro", "studio"):
            return (
                jsonify(
                    {
                        "error": "Upgrade to Pro (₹199/mo) to edit or add custom forks inline.",
                        "code": "PLAN_UPGRADE_REQUIRED",
                        "required_plan": "pro",
                        "billing": billing,
                    }
                ),
                403,
            )

        payload = request.get_json(silent=True) or {}
        forks_payload = payload.get("forks")
        if not isinstance(forks_payload, list):
            return jsonify({"error": "forks list is required."}), 400
        raw_rate = payload.get("hourly_rate")
        try:
            hourly_rate = float(raw_rate) if raw_rate is not None else None
        except (TypeError, ValueError):
            return jsonify({"error": "hourly_rate must be a valid number."}), 400
        if hourly_rate is not None and hourly_rate <= 0:
            return jsonify({"error": "hourly_rate must be greater than zero."}), 400
        domain = payload.get("domain")

        try:
            updated = demo_store.update_brief_forks(
                token,
                brief_key,
                forks=forks_payload,
                hourly_rate=hourly_rate,
                domain=str(domain).strip() if domain else None,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc), "code": "BRIEF_IMMUTABLE"}), 409

        if updated is None:
            return jsonify({"error": "Brief not found."}), 404

        return jsonify(
            {
                "brief": updated,
                "briefs": demo_store.list_workspace_briefs(token),
                "billing": billing,
            }
        )

    @app.post("/api/billing/company")
    @app.post("/api/workspace/company")
    def update_studio_company():
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        key_id, key_secret = _razorpay_credentials()
        rzp_configured = bool(key_id and key_secret)
        payload = request.get_json(silent=True) or {}
        company_name = str(payload.get("company_name") or "")
        try:
            updated_billing = demo_store.update_company_name(
                token, company_name, razorpay_configured=rzp_configured
            )
        except PermissionError as exc:
            billing = demo_store.get_billing_status(
                token, razorpay_configured=rzp_configured
            )
            return (
                jsonify(
                    {
                        "error": str(exc),
                        "code": "PLAN_UPGRADE_REQUIRED",
                        "required_plan": "studio",
                        "billing": billing,
                    }
                ),
                403,
            )
        return jsonify(
            {
                "company_name": updated_billing.get("company_name") or "",
                "billing": updated_billing,
            }
        )

    @app.get("/api/billing/status")
    def billing_status():
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        key_id, key_secret = _razorpay_credentials()
        return jsonify(
            demo_store.get_billing_status(
                token, razorpay_configured=bool(key_id and key_secret)
            )
        )

    @app.post("/api/billing/create-order")
    def billing_create_order():
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        payload = request.get_json(silent=True) or {}
        plan_tier = (payload.get("plan_tier") or "").strip().lower()
        if plan_tier not in ("pro", "studio"):
            return jsonify({"error": "Select a valid paid plan ('pro' or 'studio')."}), 400

        plan = PLAN_CATALOG[plan_tier]
        key_id, key_secret = _razorpay_credentials()
        receipt = f"br_{plan_tier}_{secrets.token_hex(4)}"

        if key_id and key_secret:
            try:
                order = _create_razorpay_order_http(
                    key_id, key_secret, int(plan["amount_paise"]), plan_tier, receipt
                )
                order_id = order.get("id")
                if not order_id:
                    raise ValueError("Missing order id from Razorpay.")
            except (urllib.error.URLError, ValueError, OSError) as exc:
                return jsonify({"error": f"Unable to create Razorpay test order: {exc}"}), 502

            return jsonify(
                {
                    "mode": "razorpay",
                    "key_id": key_id,
                    "order_id": order_id,
                    "amount": int(plan["amount_paise"]),
                    "currency": "INR",
                    "plan_tier": plan_tier,
                    "plan_name": plan["name"],
                    "price_inr": plan["price_inr"],
                }
            )

        return jsonify(
            {
                "mode": "simulated",
                "key_id": None,
                "order_id": f"order_test_{secrets.token_hex(6)}",
                "amount": int(plan["amount_paise"]),
                "currency": "INR",
                "plan_tier": plan_tier,
                "plan_name": plan["name"],
                "price_inr": plan["price_inr"],
            }
        )

    @app.post("/api/billing/verify")
    @app.post("/api/billing/upgrade")
    def billing_verify_and_upgrade():
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        payload = request.get_json(silent=True) or {}
        plan_tier = (payload.get("plan_tier") or "").strip().lower()
        key_id, key_secret = _razorpay_credentials()
        rzp_configured = bool(key_id and key_secret)

        if plan_tier == "starter" and request.path == "/api/billing/upgrade":
            billing = demo_store.reset_plan_tier(
                token, "starter", razorpay_configured=rzp_configured
            )
            return jsonify(
                {
                    "upgraded": False,
                    "reset": True,
                    "mode": "judge_eval",
                    "billing": billing,
                }
            )

        if plan_tier not in ("pro", "studio"):
            return jsonify({"error": "Select a valid paid plan ('pro' or 'studio')."}), 400

        order_id = (payload.get("razorpay_order_id") or payload.get("order_id") or "").strip()
        payment_id = (payload.get("razorpay_payment_id") or payload.get("payment_id") or "").strip()
        signature = (payload.get("razorpay_signature") or payload.get("signature") or "").strip()
        mode = (payload.get("mode") or "").strip().lower()

        if rzp_configured and (mode == "razorpay" or signature):
            if not order_id or not payment_id or not signature:
                return jsonify({"error": "Razorpay order_id, payment_id, and signature are required."}), 400
            expected_sig = hmac.new(
                key_secret.encode("utf-8"),
                f"{order_id}|{payment_id}".encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            if not hmac.compare_digest(expected_sig, signature):
                return jsonify({"error": "Invalid Razorpay payment signature."}), 400
            verified_mode = "razorpay"
        else:
            order_id = order_id or f"order_test_{secrets.token_hex(6)}"
            payment_id = payment_id or f"pay_test_{secrets.token_hex(6)}"
            verified_mode = "simulated"

        billing = demo_store.upgrade_plan(
            token,
            plan_tier,
            razorpay_order_id=order_id,
            razorpay_payment_id=payment_id,
            razorpay_configured=rzp_configured,
        )
        return jsonify(
            {
                "upgraded": True,
                "mode": verified_mode,
                "billing": billing,
            }
        )

    @app.post("/api/billing/reset-plan")
    def billing_reset_plan():
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        payload = request.get_json(silent=True) or {}
        plan_tier = (payload.get("plan_tier") or "starter").strip().lower()
        if plan_tier not in PLAN_CATALOG:
            return jsonify({"error": "Select a valid plan tier ('starter', 'pro', or 'studio')."}), 400
        key_id, key_secret = _razorpay_credentials()
        billing = demo_store.reset_plan_tier(
            token,
            plan_tier,
            razorpay_configured=bool(key_id and key_secret),
        )
        return jsonify(
            {
                "reset": plan_tier == "starter",
                "mode": "judge_eval",
                "plan_tier": billing["plan_tier"],
                "billing": billing,
            }
        )

    @app.get("/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "app": app.config["APP_NAME"],
                "variant": app.config["APP_SUBTITLE"],
                "max_chars": input_guard.max_chars,
                "providers": Config.llm_status(),
            }
        )

    @app.post("/api/extract")
    def extract_scope():
        payload = request.get_json(silent=True) or {}
        token = session.get("workspace_token")
        raw_template_id = normalize_template_id(payload.get("template_id"))
        if token:
            key_id, key_secret = _razorpay_credentials()
            allowed, billing = demo_store.can_create_brief(
                token,
                payload.get("brief_key"),
                razorpay_configured=bool(key_id and key_secret),
            )
            if not allowed:
                return (
                    jsonify(
                        {
                            "error": "Starter plan limit reached (3/3 briefs used this month). Upgrade to Pro (₹199/mo) for unlimited briefs.",
                            "code": "QUOTA_EXCEEDED",
                            "billing": billing,
                        }
                    ),
                    402,
                )
            if billing["plan_tier"] != "studio":
                raw_template_id = None

        raw_message = payload.get("message")
        if raw_message is None:
            raw_message = payload.get("prompt")

        active_guard: InputGuard = app.extensions["input_guard"]
        active_extractor: QuoteLockedExtractor = app.extensions["extractor"]
        active_provider: LLMProvider = app.extensions["llm_provider"]
        active_cache: ScopeCacheStore = app.extensions["scope_cache"]
        bypass_cache = bool(payload.get("bypass_cache") or payload.get("force_refresh"))

        try:
            guarded = active_guard.sanitize(raw_message)
        except InputGuardError as exc:
            return jsonify({"error": str(exc)}), 400

        model_sig = f"{active_provider.primary.model}|{active_provider.fallback.model}"
        try:
            refinement_revision = max(0, int(payload.get("refinement_revision") or 0))
        except (TypeError, ValueError):
            refinement_revision = 0
        cache_key = compute_extract_cache_key(
            guarded.sanitized_text,
            model_signature=model_sig,
            template_id=raw_template_id,
            refinement_revision=refinement_revision,
        )

        if not bypass_cache:
            cached = active_cache.get_extraction(cache_key)
            if cached is not None:
                return jsonify(
                    {
                        **cached,
                        "sanitized_text": guarded.sanitized_text,
                        "template_id": raw_template_id,
                        "refinement_revision": cached.get("refinement_revision", refinement_revision),
                        "guard": {
                            "original_length": guarded.original_length,
                            "sanitized_length": guarded.sanitized_length,
                            "emails_masked": guarded.emails_masked,
                            "phones_masked": guarded.phones_masked,
                        },
                        "cached": True,
                    }
                )

        try:
            result = active_extractor.extract(
                raw_message, sanitized=guarded, template_id=raw_template_id
            )
        except InputGuardError as exc:
            return jsonify({"error": str(exc)}), 400
        except (LLMProviderError, ExtractorError) as exc:
            return jsonify({"error": str(exc)}), 502

        response_payload = {
            "project_title": result.gate_result.extraction.project_title,
            "brief_markdown": result.brief_markdown,
            "sanitized_text": result.sanitized.sanitized_text,
            "template_id": raw_template_id,
            "refinement_revision": refinement_revision,
            "extraction": result.gate_result.extraction.model_dump(),
            "quote_gate": {
                "verified_count": result.gate_result.verified_count,
                "downgraded_count": result.gate_result.downgraded_count,
                "rejected_count": result.gate_result.rejected_count,
                "events": [e.model_dump() for e in result.gate_result.events],
            },
            "guard": {
                "original_length": result.sanitized.original_length,
                "sanitized_length": result.sanitized.sanitized_length,
                "emails_masked": result.sanitized.emails_masked,
                "phones_masked": result.sanitized.phones_masked,
            },
            "provider": result.llm_response.provider,
            "model": result.llm_response.model,
            "fallback_used": result.llm_response.fallback_used,
            "primary_error": result.llm_response.primary_error,
            "cached": False,
        }
        active_cache.set_extraction(cache_key, response_payload)
        return jsonify(response_payload)

    @app.post("/api/brief")
    def generate_brief():
        payload = request.get_json(silent=True) or {}
        guard: InputGuard = app.extensions["input_guard"]

        try:
            guarded_prompt = guard.sanitize(payload.get("prompt"))
        except InputGuardError as exc:
            return jsonify({"error": str(exc)}), 400

        raw_parent = (payload.get("parent_content") or "").strip()
        guarded_parent_block: str | None = None
        parent_emails_masked = 0
        parent_phones_masked = 0
        if raw_parent:
            try:
                guarded_parent = guard.sanitize(raw_parent)
                guarded_parent_block = guarded_parent.untrusted_block
                parent_emails_masked = guarded_parent.emails_masked
                parent_phones_masked = guarded_parent.phones_masked
            except InputGuardError as exc:
                return jsonify({"error": str(exc)}), 400

        branch_label = (payload.get("branch_label") or "").strip() or None

        raw_extraction_container = payload.get("extraction_payload")
        raw_extraction_block = (
            payload.get("extraction")
            or payload.get("current_extraction")
            or (
                raw_extraction_container.get("extraction")
                if isinstance(raw_extraction_container, dict)
                else None
            )
        )
        if raw_extraction_block is not None:
            token = session.get("workspace_token")
            brief_key = (payload.get("brief_key") or "").strip() or None
            existing_brief = (
                demo_store.get_brief(token, brief_key) if (token and brief_key) else None
            )
            if existing_brief:
                share_data = existing_brief.get("share_data") or {}
                if existing_brief.get("status") in ("done", "locked") or share_data.get(
                    "locked_at"
                ):
                    return (
                        jsonify(
                            {
                                "error": "Cannot refine a locked or completed brief.",
                                "code": "BRIEF_IMMUTABLE",
                            }
                        ),
                        409,
                    )

            try:
                current_extraction = ExtractionResult.model_validate(raw_extraction_block)
            except Exception as exc:  # noqa: BLE001
                return jsonify({"error": f"Invalid extraction state: {exc}"}), 400

            original_source = (
                payload.get("sanitized_text")
                or (
                    raw_extraction_container.get("sanitized_text")
                    if isinstance(raw_extraction_container, dict)
                    else None
                )
                or (
                    existing_brief.get("extraction_payload", {}).get("sanitized_text")
                    if existing_brief and isinstance(existing_brief.get("extraction_payload"), dict)
                    else None
                )
                or (existing_brief.get("client_message") if existing_brief else None)
                or raw_parent
            )

            raw_template_id = normalize_template_id(
                payload.get("template_id")
                or (
                    raw_extraction_container.get("template_id")
                    if isinstance(raw_extraction_container, dict)
                    else None
                )
            )
            if token and raw_template_id:
                key_id, key_secret = _razorpay_credentials()
                billing = demo_store.get_billing_status(
                    token, razorpay_configured=bool(key_id and key_secret)
                )
                if billing["plan_tier"] != "studio":
                    raw_template_id = None

            try:
                prev_revision = max(
                    0,
                    int(
                        payload.get("refinement_revision")
                        or (
                            raw_extraction_container.get("refinement_revision")
                            if isinstance(raw_extraction_container, dict)
                            else 0
                        )
                        or 0
                    ),
                )
            except (TypeError, ValueError):
                prev_revision = 0
            next_revision = prev_revision + 1

            active_extractor: QuoteLockedExtractor = app.extensions["extractor"]
            active_provider: LLMProvider = app.extensions["llm_provider"]
            active_cache: ScopeCacheStore = app.extensions["scope_cache"]

            try:
                reconciled = active_extractor.reconcile(
                    guarded_prompt.sanitized_text,
                    sanitized_text=original_source,
                    current_extraction=current_extraction,
                    template_id=raw_template_id,
                )
            except InputGuardError as exc:
                return jsonify({"error": str(exc)}), 400
            except (LLMProviderError, ExtractorError) as exc:
                return jsonify({"error": str(exc)}), 502

            model_sig = f"{active_provider.primary.model}|{active_provider.fallback.model}"
            for tmpl_opt in {None, raw_template_id}:
                for rev_opt in {0, prev_revision}:
                    active_cache.delete_extraction(
                        compute_extract_cache_key(
                            reconciled.sanitized.sanitized_text,
                            model_signature=model_sig,
                            template_id=tmpl_opt,
                            refinement_revision=rev_opt,
                        )
                    )

            updated_extraction_payload = {
                "project_title": reconciled.gate_result.extraction.project_title,
                "brief_markdown": reconciled.brief_markdown,
                "sanitized_text": reconciled.sanitized.sanitized_text,
                "template_id": raw_template_id,
                "refinement_revision": next_revision,
                "extraction": reconciled.gate_result.extraction.model_dump(),
                "quote_gate": {
                    "verified_count": reconciled.gate_result.verified_count,
                    "downgraded_count": reconciled.gate_result.downgraded_count,
                    "rejected_count": reconciled.gate_result.rejected_count,
                    "events": [e.model_dump() for e in reconciled.gate_result.events],
                },
                "guard": {
                    "original_length": reconciled.sanitized.original_length,
                    "sanitized_length": reconciled.sanitized.sanitized_length,
                    "emails_masked": reconciled.sanitized.emails_masked,
                    "phones_masked": reconciled.sanitized.phones_masked,
                },
                "provider": reconciled.llm_response.provider,
                "model": reconciled.llm_response.model,
                "fallback_used": reconciled.llm_response.fallback_used,
                "primary_error": reconciled.llm_response.primary_error,
                "cached": False,
            }
            next_cache_key = compute_extract_cache_key(
                reconciled.sanitized.sanitized_text,
                model_signature=model_sig,
                template_id=raw_template_id,
                refinement_revision=next_revision,
            )
            active_cache.set_extraction(next_cache_key, updated_extraction_payload)

            saved_brief = None
            all_briefs = None
            forks_stale = False
            if token and brief_key:
                existing_forks = (
                    existing_brief.get("fork_analysis") if existing_brief else None
                )
                if isinstance(existing_forks, dict) and existing_forks.get("forks"):
                    existing_forks = {**existing_forks, "is_stale": True}
                    forks_stale = True
                try:
                    saved_brief = demo_store.upsert_brief(
                        token,
                        brief_key=brief_key,
                        project_title=(
                            (payload.get("project_title") or "").strip()
                            or (existing_brief.get("project_title") if existing_brief else "")
                            or reconciled.gate_result.extraction.project_title
                        ),
                        client_message=(
                            (existing_brief.get("client_message") if existing_brief else None)
                            or reconciled.sanitized.sanitized_text
                        ),
                        brief_draft=reconciled.brief_markdown,
                        extraction_payload=updated_extraction_payload,
                        fork_analysis=existing_forks,
                        hourly_rate=float(
                            payload.get("hourly_rate")
                            or (existing_brief.get("hourly_rate") if existing_brief else None)
                            or DEFAULT_HOURLY_RATE
                        ),
                        domain=(
                            (existing_brief.get("domain") if existing_brief else None)
                            or "digital_web"
                        ),
                        share_slug=(
                            existing_brief.get("share_slug") if existing_brief else None
                        ),
                        checked_deliverables=(
                            existing_brief.get("checked_deliverables")
                            if existing_brief
                            else None
                        ),
                    )
                    all_briefs = demo_store.list_workspace_briefs(token)
                except ValueError as exc:
                    return jsonify({"error": str(exc), "code": "BRIEF_IMMUTABLE"}), 409

            return jsonify(
                {
                    "content": reconciled.brief_markdown,
                    "brief_markdown": reconciled.brief_markdown,
                    "extraction_payload": updated_extraction_payload,
                    "refinement_revision": next_revision,
                    "forks_stale": forks_stale,
                    "brief": saved_brief,
                    "briefs": all_briefs,
                    "provider": reconciled.llm_response.provider,
                    "model": reconciled.llm_response.model,
                    "fallback_used": reconciled.llm_response.fallback_used,
                    "primary_error": reconciled.llm_response.primary_error,
                    "guard": {
                        "emails_masked": guarded_prompt.emails_masked + parent_emails_masked,
                        "phones_masked": guarded_prompt.phones_masked + parent_phones_masked,
                    },
                }
            )

        active_provider: LLMProvider = app.extensions["llm_provider"]
        try:
            result = active_provider.generate_brief(
                guarded_prompt.untrusted_block,
                parent_content=guarded_parent_block,
                branch_label=branch_label,
            )
        except LLMProviderError as exc:
            return jsonify({"error": str(exc)}), 502

        return jsonify(
            {
                "content": result.content,
                "provider": result.provider,
                "model": result.model,
                "fallback_used": result.fallback_used,
                "primary_error": result.primary_error,
                "guard": {
                    "emails_masked": guarded_prompt.emails_masked + parent_emails_masked,
                    "phones_masked": guarded_prompt.phones_masked + parent_phones_masked,
                },
            }
        )

    @app.post("/api/forks")
    def generate_forks():
        payload = request.get_json(silent=True) or {}
        guard: InputGuard = app.extensions["input_guard"]

        raw_message = payload.get("sanitized_text")
        if raw_message is None:
            raw_message = payload.get("message")

        try:
            guarded = guard.sanitize(raw_message)
        except InputGuardError as exc:
            return jsonify({"error": str(exc)}), 400

        raw_rate = payload.get("hourly_rate", DEFAULT_HOURLY_RATE)
        try:
            hourly_rate = float(raw_rate)
            if hourly_rate <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"error": "hourly_rate must be a positive number."}), 400

        try:
            confirmed = [
                ConfirmedItem.model_validate(item)
                for item in (payload.get("confirmed") or [])
            ]
            unclear = [
                UnclearItem.model_validate(item)
                for item in (payload.get("unclear") or [])
            ]
            missing = [
                MissingItem.model_validate(item)
                for item in (payload.get("missing") or [])
            ]
        except Exception as exc:  # noqa: BLE001
            return jsonify({"error": f"Invalid extraction items: {exc}"}), 400

        # Ensure only quote-verified Confirmed items are locked as constraints.
        locked_confirmed = [item for item in confirmed if item.quote_verified]

        active_builders: ParallelBuilderGraph = app.extensions["builder_graph"]
        active_engine: ForkEngine = app.extensions["fork_engine"]
        active_provider: LLMProvider = app.extensions["llm_provider"]
        active_cache: ScopeCacheStore = app.extensions["scope_cache"]
        bypass_cache = bool(payload.get("bypass_cache") or payload.get("force_refresh"))
        raw_template_id = normalize_template_id(payload.get("template_id"))
        token = session.get("workspace_token")
        if token and raw_template_id:
            key_id, key_secret = _razorpay_credentials()
            billing = demo_store.get_billing_status(
                token, razorpay_configured=bool(key_id and key_secret)
            )
            if billing["plan_tier"] != "studio":
                raw_template_id = None

        model_sig = f"{active_provider.primary.model}|{active_provider.fallback.model}"
        try:
            refinement_revision = max(0, int(payload.get("refinement_revision") or 0))
        except (TypeError, ValueError):
            refinement_revision = 0
        forks_cache_key = compute_forks_cache_key(
            guarded.sanitized_text,
            confirmed=[item.model_dump() for item in locked_confirmed],
            unclear=[item.model_dump() for item in unclear],
            missing=[item.model_dump() for item in missing],
            hourly_rate=hourly_rate,
            model_signature=model_sig,
            template_id=raw_template_id,
            refinement_revision=refinement_revision,
        )

        if not bypass_cache:
            cached_forks = active_cache.get_forks(forks_cache_key)
            if cached_forks is not None:
                return jsonify(cached_forks)

        try:
            builder_result = active_builders.run(
                sanitized_text=guarded.sanitized_text,
                confirmed=locked_confirmed,
                unclear=unclear,
                missing=missing,
                template_id=raw_template_id,
            )
            analysis = active_engine.analyze(
                builder_result,
                confirmed=locked_confirmed,
                unclear=unclear,
                missing=missing,
                hourly_rate=hourly_rate,
                template_id=raw_template_id,
            )
        except BuilderAgentError as exc:
            app.logger.warning(
                "Fork builder run failed (%s); falling back to deterministic forks.", exc
            )
            analysis = active_engine.analyze_deterministic_fallback(
                sanitized_text=guarded.sanitized_text,
                confirmed=locked_confirmed,
                unclear=unclear,
                missing=missing,
                hourly_rate=hourly_rate,
                template_id=raw_template_id,
            )
        analysis_payload = analysis.model_dump()
        analysis_payload["template_id"] = raw_template_id
        analysis_payload["refinement_revision"] = refinement_revision
        analysis_payload["is_stale"] = False
        active_cache.set_forks(forks_cache_key, analysis_payload)
        return jsonify(analysis_payload)

    @app.post("/api/share")
    def create_share_link():
        payload = request.get_json(silent=True) or {}
        project_title = (payload.get("project_title") or "").strip() or "Client Project Brief"
        summary_text = (payload.get("summary_text") or "").strip()
        brief_draft = (payload.get("brief_draft") or "").strip()
        domain = (payload.get("domain") or "digital_web").strip()
        if domain not in ("digital_web", "product_order"):
            domain = "digital_web"

        raw_rate = payload.get("hourly_rate", DEFAULT_HOURLY_RATE)
        try:
            hourly_rate = float(raw_rate)
            if hourly_rate <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"error": "hourly_rate must be a positive number."}), 400

        confirmed = payload.get("confirmed") or []
        forks = [
            f
            for f in (payload.get("forks") or [])
            if isinstance(f, dict) and f.get("included", True) is not False
        ]
        if not forks and not confirmed and not brief_draft:
            return jsonify({"error": "Generate a brief or forks before sharing a client link."}), 400

        store: ShareStore = app.extensions["share_store"]
        token = session.get("workspace_token")
        brief_key_param = (payload.get("brief_key") or "").strip() or None
        if token and brief_key_param:
            linked_existing = demo_store.get_brief(token, brief_key_param)
            if linked_existing and linked_existing.get("status") == "done":
                return (
                    jsonify(
                        {
                            "error": "This brief is marked as Done (read-only) and cannot be re-shared.",
                            "code": "BRIEF_IMMUTABLE",
                        }
                    ),
                    409,
                )

        existing_slug = (payload.get("slug") or "").strip() or None
        if existing_slug:
            existing_record = store.get_share(existing_slug)
            if existing_record and existing_record.locked_at:
                return (
                    jsonify(
                        {
                            "error": "Client choices are already locked for this brief.",
                            "share": existing_record.to_dict(),
                        }
                    ),
                    409,
                )

        record = store.save_share(
            project_title=project_title,
            summary_text=summary_text,
            confirmed=confirmed,
            forks=forks,
            hourly_rate=hourly_rate,
            domain=domain,
            brief_draft=brief_draft,
            slug=existing_slug,
        )
        linked_brief = None
        if token:
            linked_brief = demo_store.attach_share_slug(
                token,
                brief_key_param,
                record.slug,
                project_title=project_title,
                summary_text=summary_text,
                brief_draft=brief_draft,
                hourly_rate=hourly_rate,
                domain=domain,
            )
        share_path = url_for("client_share_page", slug=record.slug)
        share_url = url_for("client_share_page", slug=record.slug, _external=True)
        resp_body = {
            **record.to_dict(),
            "share_path": share_path,
            "share_url": share_url,
        }
        if linked_brief is not None:
            resp_body["brief"] = linked_brief
        return jsonify(resp_body)

    @app.get("/api/share/<slug>")
    def get_share_status(slug: str):
        store: ShareStore = app.extensions["share_store"]
        record = store.get_share(slug)
        if record is None:
            return jsonify({"error": "Shared brief not found."}), 404
        return jsonify(record.to_dict())

    @app.post("/api/share/<slug>/lock")
    def lock_share_choices(slug: str):
        payload = request.get_json(silent=True) or {}
        choices = payload.get("choices")
        if not isinstance(choices, dict):
            return jsonify({"error": "choices object is required."}), 400

        client_note = str(payload.get("client_note") or "")
        store: ShareStore = app.extensions["share_store"]
        try:
            updated = store.lock_choices(slug, choices, client_note=client_note)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        if updated is None:
            return jsonify({"error": "Shared brief not found."}), 404
        demo_store.mark_share_locked(slug)
        return jsonify(updated.to_dict())

    @app.get("/share/<slug>")
    def client_share_page(slug: str):
        store: ShareStore = app.extensions["share_store"]
        record = store.get_share(slug)
        if record is None:
            return (
                render_template(
                    "share.html",
                    app_name=app.config["APP_NAME"],
                    share_data=None,
                ),
                404,
            )
        return render_template(
            "share.html",
            app_name=app.config["APP_NAME"],
            share_data=record.to_dict(),
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=app.config["DEBUG"],
    )
