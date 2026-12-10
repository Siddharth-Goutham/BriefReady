from __future__ import annotations

from flask import Flask, jsonify, render_template, request

from config import Config
from services.extractor import ExtractorError, QuoteLockedExtractor
from services.input_guard import InputGuard, InputGuardError
from services.llm_provider import LLMProvider, LLMProviderError
from services.quote_gate import QuoteGate


def create_app(
    test_config: dict | None = None,
    llm_provider: LLMProvider | None = None,
) -> Flask:
    """Create and configure the BriefReady Flask application."""
    app = Flask(__name__)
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

    app.extensions["llm_provider"] = provider
    app.extensions["input_guard"] = input_guard
    app.extensions["quote_gate"] = quote_gate
    app.extensions["extractor"] = extractor

    @app.get("/")
    def workspace():
        return render_template(
            "index.html",
            app_name=app.config["APP_NAME"],
            app_subtitle=app.config["APP_SUBTITLE"],
            max_chars=input_guard.max_chars,
            llm_status=Config.llm_status(),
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

        active_extractor: QuoteLockedExtractor = app.extensions["extractor"]
        try:
            result = active_extractor.extract(raw_message)
        except InputGuardError as exc:
            return jsonify({"error": str(exc)}), 400
        except (LLMProviderError, ExtractorError) as exc:
            return jsonify({"error": str(exc)}), 502

        return jsonify(
            {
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
            }
        )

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

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config["DEBUG"])
