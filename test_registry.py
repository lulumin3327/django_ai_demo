
import unittest
from unittest.mock import Mock, patch

from ai.exceptions import AIError
from mysite.ai.registry import get_provider, PROVIDERS


class TestProviderRegistry(unittest.TestCase):

    def test_ollama_provider(self):
        """測試 Registry 能正確取得 Ollama Provider。"""

        mock_provider = Mock()

        with patch.dict(PROVIDERS, {"ollama": mock_provider}):
            result = get_provider("ollama")

        mock_provider.assert_called_once()
        self.assertEqual(result, mock_provider.return_value)

    def test_openai_provider(self):
        """測試 Registry 能正確取得 OpenAI Provider。"""

        mock_provider = Mock()

        with patch.dict(PROVIDERS, {"openai": mock_provider}):
            result = get_provider("openai")

        mock_provider.assert_called_once()
        self.assertEqual(result, mock_provider.return_value)

    def test_nvidia_provider(self):
        """測試 Registry 能正確取得 NVIDIA Provider。"""

        mock_provider = Mock()

        with patch.dict(PROVIDERS, {"nvidia": mock_provider}):
            result = get_provider("nvidia")

        mock_provider.assert_called_once()
        self.assertEqual(result, mock_provider.return_value)

    def test_unknown_provider(self):
        """測試 Registry 會拒絕不支援的 Provider。"""

        with self.assertRaises(AIError) as context:
            get_provider("unknown")

        self.assertIn("不支援的 AI Provider", str(context.exception))

    def test_provider_whitelist(self):
        """測試 Registry 只允許指定的三種 Provider。"""

        expected_providers = {
            "ollama",
            "openai",
            "nvidia",
        }

        self.assertEqual(set(PROVIDERS.keys()), expected_providers)


if __name__ == "__main__":
    unittest.main(verbosity=2)
