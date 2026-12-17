from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from services.builder_agents import BuilderAgentError, ParallelBuilderGraph
from services.decision_slots import DEFAULT_HOURLY_RATE
from services.demo_store import DEMO_ACCOUNT, DEMO_WORKSPACE_TOKEN, DemoStore
from services.extractor import ExtractorError, QuoteLockedExtractor
from services.fork_engine import ForkEngine
from services.input_guard import InputGuard, InputGuardError
from services.llm_provider import LLMProvider, LLMProviderError
from services.quote_gate import QuoteGate
from services.schemas import ConfirmedItem, MissingItem, UnclearItem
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
    raw_db_url = str(app.config.get("DATABASE_URL", ""))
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

    def _get_demo_bootstrap() -> dict:
        token = session.get("workspace_token")
        if token == DEMO_WORKSPACE_TOKEN:
            briefs = demo_store.list_workspace_briefs(token)
            if not briefs:
                briefs = demo_store.seed_demo_workspace(token)
            return {
                "active": True,
                "workspace_token": token,
                "user_email": session.get("demo_user_email") or DEMO_ACCOUNT["email"],
                "briefs": briefs,
            }
        return {
            "active": False,
            "workspace_token": None,
            "user_email": None,
            "briefs": [],
        }

    @app.get("/")
    def workspace():
        if session.get("workspace_token") != DEMO_WORKSPACE_TOKEN:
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
        if session.get("workspace_token") == DEMO_WORKSPACE_TOKEN:
            return redirect(url_for("workspace"))
        return render_template(
            "login.html",
            app_name=app.config["APP_NAME"],
            app_subtitle=app.config["APP_SUBTITLE"],
            demo_account=DEMO_ACCOUNT,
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

        if (
            email.lower() != DEMO_ACCOUNT["email"].lower()
            or password != DEMO_ACCOUNT["password"]
        ):
            return jsonify(
                {"error": "Invalid email or password. Use the demo credentials below to sign in."}
            ), 401

        session["workspace_token"] = DEMO_WORKSPACE_TOKEN
        session["demo_user_email"] = DEMO_ACCOUNT["email"]
        briefs = demo_store.seed_demo_workspace(DEMO_WORKSPACE_TOKEN)
        return jsonify(
            {
                "authenticated": True,
                "email": DEMO_ACCOUNT["email"],
                "workspace_token": DEMO_WORKSPACE_TOKEN,
                "redirect_url": url_for("workspace"),
                "briefs": briefs,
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

    @app.get("/api/demo/workspace")
    def get_demo_workspace():
        return jsonify(_get_demo_bootstrap())

    @app.get("/api/workspace/briefs")
    def list_workspace_briefs():
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        return jsonify({"briefs": demo_store.list_workspace_briefs(token)})

    @app.post("/api/workspace/briefs")
    def save_workspace_brief():
        token = session.get("workspace_token")
        if not token:
            return jsonify({"error": "Authentication required."}), 401
        payload = request.get_json(silent=True) or {}
        raw_rate = payload.get("hourly_rate", DEFAULT_HOURLY_RATE)
        try:
            hourly_rate = float(raw_rate)
            if hourly_rate <= 0:
                hourly_rate = DEFAULT_HOURLY_RATE
        except (TypeError, ValueError):
            hourly_rate = DEFAULT_HOURLY_RATE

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
        return jsonify(
            {
                "brief": saved,
                "briefs": demo_store.list_workspace_briefs(token),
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
        return jsonify(
            {
                "brief": updated,
                "briefs": demo_store.list_workspace_briefs(token),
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
        cache_key = compute_extract_cache_key(
            guarded.sanitized_text, model_signature=model_sig
        )

        if not bypass_cache:
            cached = active_cache.get_extraction(cache_key)
            if cached is not None:
                return jsonify(
                    {
                        **cached,
                        "sanitized_text": guarded.sanitized_text,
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
            result = active_extractor.extract(raw_message, sanitized=guarded)
        except InputGuardError as exc:
            return jsonify({"error": str(exc)}), 400
        except (LLMProviderError, ExtractorError) as exc:
            return jsonify({"error": str(exc)}), 502

        response_payload = {
            "project_title": result.gate_result.extraction.project_title,
            "brief_markdown": result.brief_markdown,
            "sanitized_text": result.sanitized.sanitized_text,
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

        model_sig = f"{active_provider.primary.model}|{active_provider.fallback.model}"
        forks_cache_key = compute_forks_cache_key(
            guarded.sanitized_text,
            confirmed=[item.model_dump() for item in locked_confirmed],
            unclear=[item.model_dump() for item in unclear],
            missing=[item.model_dump() for item in missing],
            hourly_rate=hourly_rate,
            model_signature=model_sig,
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
            )
            analysis = active_engine.analyze(
                builder_result,
                confirmed=locked_confirmed,
                unclear=unclear,
                missing=missing,
                hourly_rate=hourly_rate,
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
            )
        analysis_payload = analysis.model_dump()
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
        token = session.get("workspace_token")
        if token:
            linked_brief = demo_store.attach_share_slug(
                token,
                (payload.get("brief_key") or "").strip() or None,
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
