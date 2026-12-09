import unittest
from unittest.mock import patch

from agent_reach_br.actions import (
    _youtube_target,
    channel_listing,
    read_target,
    run_action,
)
from agent_reach_br.catalog import CHANNELS, channel_for_host
from agent_reach_br.providers import ReachError, _parse_search_text, public_url


class CatalogTests(unittest.TestCase):
    def test_lists_all_supported_channels(self):
        self.assertEqual(len(channel_listing()["canais"]), 14)

    def test_routes_known_and_unknown_hosts(self):
        self.assertEqual(channel_for_host("www.github.com").name, "github")
        self.assertEqual(channel_for_host("example.org").name, "web")
        self.assertEqual(len(CHANNELS), 14)


class SafetyTests(unittest.TestCase):
    def test_rejects_non_http_and_local_urls(self):
        for value in ("file:///etc/passwd", "http://127.0.0.1/", "http://localhost/"):
            with self.subTest(value=value), self.assertRaises(ReachError):
                public_url(value)

    def test_accepts_public_https_url(self):
        self.assertEqual(
            public_url("https://example.com/path"), "https://example.com/path"
        )

    def test_rejects_malformed_port(self):
        with self.assertRaises(ReachError):
            public_url("https://example.com:invalid/")

    def test_youtube_target_cannot_point_to_another_host(self):
        with self.assertRaises(ReachError):
            _youtube_target("https://example.com/watch?v=abc")
        self.assertEqual(
            _youtube_target("jNQXAC9IVRw"),
            "https://www.youtube.com/watch?v=jNQXAC9IVRw",
        )


class ActionTests(unittest.TestCase):
    @patch("agent_reach_br.actions._github_search", return_value=[{"titulo": "repo"}])
    def test_github_search_uses_public_api_handler(self, search):
        result = run_action("github", "buscar", {"consulta": "quant", "limite": 2})
        search.assert_called_once_with("quant", 2)
        self.assertTrue(result["ok"])
        self.assertEqual(result["resultados"], [{"titulo": "repo"}])

    def test_authentication_dependent_action_is_explicitly_unavailable(self):
        with self.assertRaises(ReachError) as raised:
            run_action(
                "xiaohongshu",
                "comentarios",
                {"alvo": "https://www.xiaohongshu.com/explore/id"},
            )
        self.assertEqual(raised.exception.code, "ACAO_INDISPONIVEL")

    @patch(
        "agent_reach_br.actions.read_web",
        return_value={"url": "https://example.com", "texto": "página"},
    )
    def test_auto_read_routes_public_fallback(self, read):
        result = read_target("https://example.com")
        read.assert_called_once()
        self.assertEqual(result["canal"], "web")
        self.assertEqual(result["resultados"][0]["texto"], "página")

    def test_rejects_unknown_channel(self):
        with self.assertRaises(ValueError):
            run_action("nao-existe", "buscar", {"consulta": "teste"})

    def test_search_provider_text_becomes_structured_json(self):
        results = _parse_search_text(
            "Title: Exemplo\nURL: https://example.com\nPublished: hoje\nResumo do resultado",
            3,
        )
        self.assertEqual(results[0]["titulo"], "Exemplo")
        self.assertEqual(results[0]["url"], "https://example.com")


if __name__ == "__main__":
    unittest.main()
