from __future__ import annotations

from flask import Flask, jsonify, render_template, request

from config import Config
from services.llm_provider import LLMProvider, LLMProviderError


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
    app.extensions["llm_provider"] = provider

    @app.get("/")
    def workspace():
        return render_template(
            "index.html",
            app_name=app.config["APP_NAME"],
            app_subtitle=app.config["APP_SUBTITLE"],
            llm_status=Config.llm_status(),
        )

    @app.get("/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "app": app.config["APP_NAME"],
                "variant": app.config["APP_SUBTITLE"],
                "providers": Config.llm_status(),
            }
        )

    @app.post("/api/brief")
    def generate_brief():
        payload = request.get_json(silent=True) or {}
        prompt = (payload.get("prompt") or "").strip()
        if not prompt:
            return jsonify({"error": "Prompt is required."}), 400

        parent_content = (payload.get("parent_content") or "").strip() or None
        branch_label = (payload.get("branch_label") or "").strip() or None

        active_provider: LLMProvider = app.extensions["llm_provider"]
        try:
            result = active_provider.generate_brief(
                prompt,
                parent_content=parent_content,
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
            }
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config["DEBUG"])

