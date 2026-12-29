import json
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.ai.config_manager import LLMConfigManager, get_llm_config_manager
from app.ai.exceptions import LLMConfigurationError
from app.ai.llm_factory import LLMFactory
from app.ai.providers.anthropic_provider import AnthropicProvider
from app.ai.providers.gemini_provider import GeminiProvider
from app.ai.providers.ollama_provider import OllamaProvider
from app.ai.providers.openai_compatible_provider import OpenAICompatibleProvider
from app.core.config import get_settings
from app.main import app


class LLMSettingsAndFactoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        get_settings.cache_clear()
        get_llm_config_manager().reset_cache()

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        get_settings.cache_clear()
        get_llm_config_manager().reset_cache()

    def test_factory_creates_independent_providers_and_rejects_missing_keys(self) -> None:
        ollama = LLMFactory.create(
            provider="ollama",
            model="qwen3.5:4b",
            base_url="http://host.docker.internal:11434",
        )
        self.assertIsInstance(ollama, OllamaProvider)

        gemini = LLMFactory.create(
            provider="gemini",
            model="gemini-2.5-flash",
            api_key="fake-gemini-key",
        )
        self.assertIsInstance(gemini, GeminiProvider)

        claude = LLMFactory.create(
            provider="anthropic",
            model="claude-sonnet-4-20250514",
            api_key="fake-anthropic-key",
        )
        self.assertIsInstance(claude, AnthropicProvider)

        for provider_name in ("openai", "groq", "openrouter"):
            instance = LLMFactory.create(
                provider=provider_name,
                model="test-model",
                api_key="fake-key",
            )
            self.assertIsInstance(instance, OpenAICompatibleProvider)

        with self.assertRaises(LLMConfigurationError) as ctx:
            LLMFactory.create(provider="gemini", model="gemini-2.5-flash", api_key="")
        self.assertIn("GEMINI_API_KEY", str(ctx.exception))

        with self.assertRaises(LLMConfigurationError):
            LLMFactory.create(provider="custom", model="local-model", base_url="")

    async def test_independent_providers_chat_and_headers(self) -> None:
        captured: dict = {}

        def gemini_handler(request: httpx.Request) -> httpx.Response:
            captured["gemini_url"] = str(request.url)
            captured["gemini_header"] = request.headers.get("x-goog-api-key")
            return httpx.Response(
                200,
                json={"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]},
            )

        gemini = GeminiProvider(
            api_key="secret-gemini-val",
            model="gemini-2.5-flash",
            transport=httpx.MockTransport(gemini_handler),
        )
        res_gemini = await gemini.chat("sys", "user", temperature=0.2, max_tokens=512)
        self.assertEqual(res_gemini, '{"ok": true}')
        self.assertEqual(captured["gemini_header"], "secret-gemini-val")
        # Ensure API key is NOT in URL query string.
        self.assertNotIn("secret-gemini-val", captured["gemini_url"])

        def anthropic_handler(request: httpx.Request) -> httpx.Response:
            captured["anthropic_header"] = request.headers.get("x-api-key")
            return httpx.Response(
                200,
                json={"content": [{"type": "text", "text": '{"ok": true}'}]},
            )

        anthropic = AnthropicProvider(
            api_key="secret-claude-val",
            model="claude-sonnet-4-20250514",
            transport=httpx.MockTransport(anthropic_handler),
        )
        res_claude = await anthropic.chat("sys", "user")
        self.assertEqual(res_claude, '{"ok": true}')
        self.assertEqual(captured["anthropic_header"], "secret-claude-val")

        def openai_handler(request: httpx.Request) -> httpx.Response:
            captured["openai_auth"] = request.headers.get("authorization")
            captured["openai_body"] = json.loads(request.content.decode("utf-8"))
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": '{"ok": true}'}}]},
            )

        openai_p = OpenAICompatibleProvider(
            provider_name="openai",
            base_url="https://api.openai.com/v1",
            model="gpt-4o-mini",
            api_key="secret-openai-val",
            transport=httpx.MockTransport(openai_handler),
        )
        res_openai = await openai_p.chat("sys", "user", temperature=0.3, max_tokens=1024)
        self.assertEqual(res_openai, '{"ok": true}')
        self.assertEqual(captured["openai_auth"], "Bearer secret-openai-val")
        self.assertEqual(captured["openai_body"]["max_tokens"], 1024)

    def test_settings_api_dynamic_switch_and_never_exposes_keys(self) -> None:
        secret_env = {
            "LLM_PROVIDER": "ollama",
            "LLM_MODEL": "qwen3.5:4b",
            "GEMINI_API_KEY": "super-secret-gemini-key-999",
            "OPENAI_API_KEY": "",
            "DATABASE_URL": "",
        }
        with patch.dict(os.environ, secret_env, clear=False):
            get_settings.cache_clear()
            manager = LLMConfigManager()
            app.dependency_overrides[get_llm_config_manager] = lambda: manager

            with TestClient(app) as http:
                get_res = http.get("/llm/settings")
                self.assertEqual(get_res.status_code, 200)
                raw_text = get_res.text
                self.assertNotIn("super-secret-gemini-key-999", raw_text)

                body = get_res.json()
                self.assertEqual(body["active"]["provider"], "ollama")
                self.assertEqual(body["active"]["model"], "qwen3.5:4b")

                providers_by_id = {p["id"]: p for p in body["providers"]}
                self.assertTrue(providers_by_id["gemini"]["api_key_configured"])
                self.assertFalse(providers_by_id["openai"]["api_key_configured"])

                # Switching to OpenAI without OPENAI_API_KEY must fail with a clear error.
                fail_switch = http.put(
                    "/llm/settings",
                    json={
                        "provider": "openai",
                        "model": "gpt-4o-mini",
                        "temperature": 0.1,
                        "max_tokens": 2048,
                    },
                )
                self.assertEqual(fail_switch.status_code, 400)
                self.assertIn("OPENAI_API_KEY", fail_switch.json()["detail"])

                # Switching to Gemini (key present in env) succeeds immediately without restart.
                ok_switch = http.put(
                    "/llm/settings",
                    json={
                        "provider": "gemini",
                        "model": "gemini-2.5-flash",
                        "temperature": 0.25,
                        "max_tokens": 4096,
                    },
                )
                self.assertEqual(ok_switch.status_code, 200)
                self.assertNotIn("super-secret-gemini-key-999", ok_switch.text)
                self.assertEqual(ok_switch.json()["active"]["provider"], "gemini")
                self.assertEqual(ok_switch.json()["active"]["model"], "gemini-2.5-flash")
                self.assertEqual(ok_switch.json()["active"]["max_tokens"], 4096)

                # Subsequent GET reflects the updated dynamic state.
                after_res = http.get("/llm/settings")
                self.assertEqual(after_res.json()["active"]["provider"], "gemini")


if __name__ == "__main__":
    unittest.main()
