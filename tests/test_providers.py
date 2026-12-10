"""Unit and MockTransport integration tests for all provider adapters."""

from __future__ import annotations

import asyncio
import json
import unittest

import httpx

from brutal_council.models import ImagePayload
from brutal_council.providers.anthropic_provider import AnthropicProvider
from brutal_council.providers.base import ProviderError, extract_json_object
from brutal_council.providers.gemini import GeminiProvider
from brutal_council.providers.offline_forensic import OfflineForensicProvider
from brutal_council.providers.openai_compat import OpenAICompatProvider


class ProviderTests(unittest.TestCase):
    def test_extract_json_handles_fences_and_prose(self) -> None:
        raw = 'Here is the verdict:\n```json\n{"score": 4.5, "note": "a {braced} str"}\n```\nDone.'
        parsed = extract_json_object(raw)
        self.assertEqual(parsed["score"], 4.5)
        self.assertEqual(parsed["note"], "a {braced} str")
        with self.assertRaises(ProviderError):
            extract_json_object("no json here")

    def test_gemini_provider_with_retry_and_multimodal(self) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            self.assertEqual(request.headers["x-goog-api-key"], "test-gem-key")
            payload = json.loads(request.content)
            parts = payload["contents"][0]["parts"]
            self.assertEqual(len(parts), 2)
            self.assertEqual(parts[1]["inlineData"]["mimeType"], "image/png")
            if calls == 1:
                return httpx.Response(429, text="rate limited")
            return httpx.Response(
                200,
                json={"candidates": [{"content": {"parts": [{"text": '{"score": 7.5}'}]}}]},
            )

        async def run() -> dict:
            prov = GeminiProvider(
                api_key="test-gem-key",
                max_retries=1,
                transport=httpx.MockTransport(handler),
            )
            try:
                img = ImagePayload(mime_type="image/png", base64_data="AAAA", source_path="ui.png")
                return await prov.complete_json(system_prompt="sys", user_prompt="usr", image=img)
            finally:
                await prov.aclose()

        res = asyncio.run(run())
        self.assertEqual(calls, 2)
        self.assertEqual(res["score"], 7.5)

    def test_openai_compat_fallback_and_anthropic(self) -> None:
        seen_without_fmt = False

        def oai_handler(request: httpx.Request) -> httpx.Response:
            nonlocal seen_without_fmt
            body = json.loads(request.content)
            if "response_format" in body:
                return httpx.Response(400, text="unsupported response_format")
            seen_without_fmt = True
            return httpx.Response(200, json={"choices": [{"message": {"content": '{"score": 8.0}'}}]})

        def anth_handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.headers["x-api-key"], "ant-key")
            body = json.loads(request.content)
            self.assertEqual(body["messages"][0]["content"][0]["type"], "image")
            return httpx.Response(200, json={"content": [{"type": "text", "text": '{"score": 6.5}'}]})

        async def run() -> tuple[dict, dict]:
            oai = OpenAICompatProvider(api_key="k", transport=httpx.MockTransport(oai_handler))
            ant = AnthropicProvider(api_key="ant-key", transport=httpx.MockTransport(anth_handler))
            img = ImagePayload(mime_type="image/png", base64_data="AAAA", source_path="ui.png")
            try:
                r1 = await oai.complete_json(system_prompt="s", user_prompt="u", image=img)
                r2 = await ant.complete_json(system_prompt="s", user_prompt="u", image=img)
                return r1, r2
            finally:
                await oai.aclose()
                await ant.aclose()

        r1, r2 = asyncio.run(run())
        self.assertTrue(seen_without_fmt)
        self.assertEqual(r1["score"], 8.0)
        self.assertEqual(r2["score"], 6.5)

    def test_offline_forensic_detects_real_code_and_prose_flaws(self) -> None:
        prov = OfflineForensicProvider()
        bad_code = "def f(x):\n    eval(x)\n    try:\n        do_it()\n    except:\n        pass\n"

        async def run() -> tuple[dict, dict]:
            d = await prov.complete_json(
                system_prompt="STAGE: SINGLE_DIRECTOR\nDIRECTOR_ID: technical_realist",
                user_prompt=bad_code,
            )
            f = await prov.complete_json(
                system_prompt="STAGE: CANDIDATE_FILTER",
                user_prompt="[1] Thrilled and humbled Flowify seamless\n[2] Cut 30-day churn 42% using zero external keys",
            )
            return d, f

        code_res, filter_res = asyncio.run(run())
        self.assertLessEqual(code_res["score"], 5.0)
        self.assertTrue(code_res["veto_triggered"])
        self.assertEqual(filter_res["candidates"][0]["name"], "Cut 30-day churn 42% using zero external keys")
        self.assertEqual(filter_res["candidates"][-1]["verdict"], "KILL")

        # Anti-pattern documentation mentioning forbidden buzzwords must not false-trigger cliché veto
        async def check_prose() -> tuple[dict, dict]:
            slop_prose = await prov.complete_json(
                system_prompt="STAGE: SINGLE_DIRECTOR\nDIRECTOR_ID: human_voice",
                user_prompt="DOMAIN: writing_docs\n\n--- ARTIFACT TO AUDIT ---\nWe are thrilled and humbled to unlock the power of our revolutionary seamless platform in today's fast-paced world.",
            )
            doc_spec = await prov.complete_json(
                system_prompt="STAGE: SINGLE_DIRECTOR\nDIRECTOR_ID: human_voice",
                user_prompt=(
                    "DOMAIN: writing_docs\n\n--- ARTIFACT TO AUDIT ---\n"
                    "CampusConnect replaces 20 scattered menus with 3 focused student workspaces. "
                    "Never write marketing buzzwords like \"seamless\" or \"revolutionary\". "
                    "Enforce <= 5.0 orthogonal veto bounds across 10 directors with verified unit tests:\n"
                    "```\nPASS >= 8.0\n```"
                ),
            )
            return slop_prose, doc_spec

        slop_r, doc_r = asyncio.run(check_prose())
        self.assertLessEqual(slop_r["score"], 5.0)
        self.assertGreaterEqual(doc_r["score"], 8.0)


if __name__ == "__main__":
    unittest.main()
