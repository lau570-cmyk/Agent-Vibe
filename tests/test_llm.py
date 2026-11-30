import os
import unittest
from unittest.mock import patch

from agent.llm import LLMError, OllamaLLM, OpenAICompatLLM, build_llm


class OllamaTest(unittest.TestCase):
    def test_messages_with_image(self):
        llm = OllamaLLM(model="m", base_url="http://x")
        msgs = llm._messages([{"role": "user", "text": "salut", "image": "QUJD"}])
        self.assertEqual(msgs[0]["images"], ["QUJD"])
        self.assertEqual(msgs[0]["content"], "salut")

    def test_messages_without_image(self):
        llm = OllamaLLM(model="m", base_url="http://x")
        msgs = llm._messages([{"role": "assistant", "text": "ok"}])
        self.assertNotIn("images", msgs[0])


class OpenAITest(unittest.TestCase):
    def test_requires_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(LLMError):
                OpenAICompatLLM(base_url="http://x")

    def test_image_url_format(self):
        with patch.dict(os.environ, {"MAC_AGENT_API_KEY": "k"}, clear=True):
            llm = OpenAICompatLLM(model="m", base_url="http://x")
        msgs = llm._messages([{"role": "user", "text": "voir", "image": "QUJD"}])
        parts = msgs[0]["content"]
        self.assertEqual(parts[1]["image_url"]["url"], "data:image/png;base64,QUJD")


class BuildTest(unittest.TestCase):
    def test_default_provider_ollama(self):
        with patch.dict(os.environ, {}, clear=True):
            llm = build_llm()
        self.assertIsInstance(llm, OllamaLLM)

    def test_unknown_provider(self):
        with self.assertRaises(LLMError):
            build_llm("inconnu")


if __name__ == "__main__":
    unittest.main()
