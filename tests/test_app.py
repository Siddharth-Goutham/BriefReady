from __future__ import annotations

import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import create_app
from services.demo_store import DEMO_ACCOUNT
from services.llm_provider import LLMProvider, LLMProviderError, ProviderEndpoint


class _FakeCompletions:
    def __init__(self, behavior):
        self._behavior = behavior

    def create(self, **kwargs):
        if isinstance(self._behavior, Exception):
            raise self._behavior
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self._behavior))]
        )


class _FakeClient:
    def __init__(self, behavior):
        self.chat = SimpleNamespace(completions=_FakeCompletions(behavior))


class TestLLMProvider(unittest.TestCase):
    def test_from_env_reads_primary_and_fallback_vars(self):
        env = {
            "PRIMARY_LLM_BASE_URL": "https://primary.example/v1",
            "PRIMARY_LLM_API_KEY": "pk-test",
            "PRIMARY_LLM_MODEL": "primary-model",
            "FALLBACK_LLM_BASE_URL": "https://fallback.example/v1",
            "FALLBACK_LLM_API_KEY": "fk-test",
            "FALLBACK_LLM_MODEL": "fallback-model",
        }
        with patch.dict(os.environ, env, clear=False):
            provider = LLMProvider.from_env()

        self.assertEqual(provider.primary.base_url, "https://primary.example/v1")
        self.assertEqual(provider.primary.api_key, "pk-test")
        self.assertEqual(provider.primary.model, "primary-model")
        self.assertEqual(provider.fallback.base_url, "https://fallback.example/v1")
        self.assertEqual(provider.fallback.api_key, "fk-test")
        self.assertEqual(provider.fallback.model, "fallback-model")

    def test_primary_success_skips_fallback(self):
        called_urls: list[str] = []

        def fake_factory(base_url, api_key, timeout):
            called_urls.append(base_url)
            return _FakeClient("Primary brief output")

        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "https://f/v1", "k2", "m2"),
            client_factory=fake_factory,
        )
        result = provider.complete([{"role": "user", "content": "Draft brief"}])

        self.assertEqual(called_urls, ["https://p/v1"])
        self.assertEqual(result.content, "Primary brief output")
        self.assertEqual(result.provider, "primary")
        self.assertEqual(result.model, "m1")
        self.assertFalse(result.fallback_used)

    def test_automatic_fallback_when_primary_fails(self):
        called_urls: list[str] = []

        def fake_factory(base_url, api_key, timeout):
            called_urls.append(base_url)
            if base_url == "https://p/v1":
                return _FakeClient(RuntimeError("Primary rate limit"))
            return _FakeClient("Fallback brief output")

        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "https://f/v1", "k2", "m2"),
            client_factory=fake_factory,
        )
        result = provider.complete([{"role": "user", "content": "Draft brief"}])

        self.assertEqual(called_urls, ["https://p/v1", "https://f/v1"])
        self.assertEqual(result.content, "Fallback brief output")
        self.assertEqual(result.provider, "fallback")
        self.assertEqual(result.model, "m2")
        self.assertTrue(result.fallback_used)
        self.assertIn("Primary rate limit", result.primary_error)

    def test_raises_when_both_providers_fail(self):
        def fake_factory(base_url, api_key, timeout):
            return _FakeClient(ConnectionError(f"down: {base_url}"))

        provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "k1", "m1"),
            fallback=ProviderEndpoint("fallback", "https://f/v1", "k2", "m2"),
            client_factory=fake_factory,
        )
        with self.assertRaises(LLMProviderError):
            provider.complete([{"role": "user", "content": "Draft brief"}])


class TestFlaskApp(unittest.TestCase):
    def setUp(self):
        def fake_factory(base_url, api_key, timeout):
            if base_url == "https://p/v1":
                return _FakeClient(TimeoutError("primary timed out"))
            return _FakeClient("# Objective\nGenerated fallback brief.")

        self.provider = LLMProvider(
            primary=ProviderEndpoint("primary", "https://p/v1", "secret-1", "m1"),
            fallback=ProviderEndpoint("fallback", "https://f/v1", "secret-2", "m2"),
            client_factory=fake_factory,
        )
        self.app = create_app({"TESTING": True}, llm_provider=self.provider)
        self.client = self.app.test_client()

    def test_health_route(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["app"], "BriefReady")
        self.assertIn("providers", data)
        self.assertNotIn("secret", resp.get_data(as_text=True))

    def test_workspace_redirects_to_login_when_unauthenticated_and_loads_after_signin(self):
        unauth_resp = self.client.get("/")
        self.assertEqual(unauth_resp.status_code, 302)
        self.assertTrue(unauth_resp.headers["Location"].endswith("/login"))

        login_resp = self.client.post("/api/auth/login", json=DEMO_ACCOUNT)
        self.assertEqual(login_resp.status_code, 200)

        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("BriefReady", html)
        self.assertIn("IBM+Plex+Serif", html)
        self.assertIn("Client Project Message", html)
        self.assertIn("Scope Brief", html)
        self.assertIn("styles.css", html)
        self.assertIn("app.js", html)
        self.assertIn("briefready-logo.svg", html)
        self.assertIn('rel="icon"', html)
        self.assertIn('class="brand-lockup"', html)
        self.assertIn('id="sign-out-btn"', html)
        self.assertIn('id="share-client-link-btn" class="btn btn-secondary btn-compact" disabled', html)
        self.assertNotIn("copy-brief-btn", html)
        self.assertIn('id="export-pdf-btn"', html)
        self.assertIn('id="whatsapp-summary-btn"', html)
        self.assertIn(
            '<div id="source-highlighted-text" class="source-highlighted-text is-empty">Generate a brief',
            html,
        )
        self.assertNotIn("demo-account-bar", html)
        self.assertNotIn("health-btn", html)
        self.assertNotIn("API: Checking", html)

        with self.client.get("/static/img/briefready-logo.svg") as logo_resp:
            self.assertEqual(logo_resp.status_code, 200)
            logo_svg = logo_resp.get_data(as_text=True)
        self.assertIn("#194350", logo_svg)
        self.assertIn("#FF8882", logo_svg)

        with self.client.get("/static/css/styles.css") as css_resp:
            self.assertEqual(css_resp.status_code, 200)
            css = css_resp.get_data(as_text=True)
        self.assertIn('"IBM Plex Serif", serif', css)
        self.assertIn("#194350", css)
        self.assertIn("#9dbeb8", css)
        self.assertIn("#ffc2b4", css)
        self.assertIn("#ff8882", css)
        self.assertIn("--green-bg", css)
        self.assertIn("--amber-bg", css)
        self.assertIn("--blue-bg", css)

    def test_generate_brief_validation_and_fallback(self):
        bad_resp = self.client.post("/api/brief", json={"prompt": "   "})
        self.assertEqual(bad_resp.status_code, 400)

        ok_resp = self.client.post("/api/brief", json={"prompt": "Launch plan"})
        self.assertEqual(ok_resp.status_code, 200)
        data = ok_resp.get_json()
        self.assertEqual(data["provider"], "fallback")
        self.assertTrue(data["fallback_used"])
        self.assertEqual(data["model"], "m2")
        self.assertIn("Generated fallback brief", data["content"])

    def test_openrouter_api_key_shorthand_and_proxy_fix_https_share_url(self):
        from config import Config

        env = {
            "OPENROUTER_API_KEY": "or-key-test",
            "PRIMARY_LLM_BASE_URL": "",
            "PRIMARY_LLM_API_KEY": "",
            "PRIMARY_LLM_MODEL": "",
        }
        with patch.dict(os.environ, env, clear=False):
            provider = LLMProvider.from_env()
            status = Config.llm_status()

        self.assertEqual(provider.primary.api_key, "or-key-test")
        self.assertEqual(provider.primary.base_url, "https://openrouter.ai/api/v1")
        self.assertEqual(provider.primary.model, "google/gemma-4-31b-it:free")
        self.assertTrue(status["primary"]["configured"])

        # Behind Railway reverse proxy, external share_url honors X-Forwarded-Proto/Host
        share_resp = self.client.post(
            "/api/share",
            headers={
                "X-Forwarded-Proto": "https",
                "X-Forwarded-Host": "briefready-prod.up.railway.app",
            },
            json={
                "project_title": "Railway Demo",
                "brief_draft": "CONFIRMED SCOPE\n• Launch site",
            },
        )
        self.assertEqual(share_resp.status_code, 200)
        self.assertTrue(
            share_resp.get_json()["share_url"].startswith(
                "https://briefready-prod.up.railway.app/share/"
            )
        )

    def test_config_llm_status_strips_whitespace_and_newlines(self):
        from config import Config

        env = {
            "OPENROUTER_API_KEY": "",
            "PRIMARY_LLM_BASE_URL": " https://openrouter.ai/api/v1 \n",
            "PRIMARY_LLM_API_KEY": " pk-clean \n",
            "PRIMARY_LLM_MODEL": "google/gemma-4-31b-it:free\n",
            "FALLBACK_LLM_BASE_URL": "https://api.groq.com/openai/v1\n",
            "FALLBACK_LLM_API_KEY": " fk-clean \r\n",
            "FALLBACK_LLM_MODEL": " openai/gpt-oss-120b\n",
        }
        with patch.dict(os.environ, env, clear=False):
            status = Config.llm_status()
            health_resp = self.client.get("/health")

        self.assertEqual(status["primary"]["base_url"], "https://openrouter.ai/api/v1")
        self.assertEqual(status["primary"]["model"], "google/gemma-4-31b-it:free")
        self.assertTrue(status["primary"]["configured"])
        self.assertEqual(status["fallback"]["base_url"], "https://api.groq.com/openai/v1")
        self.assertEqual(status["fallback"]["model"], "openai/gpt-oss-120b")
        self.assertTrue(status["fallback"]["configured"])

        health_data = health_resp.get_json()
        self.assertFalse(health_data["providers"]["primary"]["model"].endswith("\n"))
        self.assertFalse(health_data["providers"]["fallback"]["model"].endswith("\n"))


if __name__ == "__main__":
    unittest.main()

