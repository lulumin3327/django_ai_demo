
import os
import unittest
import requests

from unittest.mock import Mock, patch

from openai import (
    APITimeoutError,
    APIConnectionError,
    AuthenticationError,
    RateLimitError,
)

from ai.exceptions import AIError
from ai.providers.ollama import OllamaProvider
from ai.providers.openai_provider import OpenAIProvider
from ai.providers.nvidia_provider import NVIDIAProvider


# ==========================================
# Ollama Provider Tests
# ==========================================

class TestOllamaProvider(unittest.TestCase):

    @patch("ai.providers.ollama.requests.Session.post")
    def test_success(self, mock_post):
        """測試 Ollama 正常回傳 AI 回答。"""

        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {
                "content": "你好，我是 Ollama 助手。"
            }
        }

        mock_post.return_value = mock_response

        provider = OllamaProvider()
        result = provider.generate("你好")

        self.assertEqual(result, "你好，我是 Ollama 助手。")
        mock_post.assert_called_once()

    @patch("ai.providers.ollama.requests.Session.post")
    def test_timeout(self, mock_post):
        """測試 Ollama 連線逾時。"""

        mock_post.side_effect = requests.Timeout

        provider = OllamaProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("連線逾時", str(context.exception))

    @patch("ai.providers.ollama.requests.Session.post")
    def test_connection_error(self, mock_post):
        """測試 Ollama 無法建立連線。"""

        mock_post.side_effect = requests.ConnectionError

        provider = OllamaProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("無法連接 Ollama", str(context.exception))

    @patch("ai.providers.ollama.requests.Session.post")
    def test_invalid_json(self, mock_post):
        """測試 Ollama 回傳無效 JSON。"""

        mock_response = Mock()

        mock_response.json.side_effect = requests.exceptions.JSONDecodeError(
            "Invalid JSON",
            "invalid json",
            0,
        )

        mock_post.return_value = mock_response

        provider = OllamaProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("不是有效的 JSON", str(context.exception))

    @patch("ai.providers.ollama.requests.Session.post")
    def test_invalid_response_structure(self, mock_post):
        """測試 Ollama 回傳不符合預期的 JSON 結構。"""

        mock_response = Mock()
        mock_response.json.return_value = {
            "result": "你好"
        }

        mock_post.return_value = mock_response

        provider = OllamaProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("資料格式不正確", str(context.exception))

    @patch("ai.providers.ollama.requests.Session.post")
    def test_empty_content(self, mock_post):
        """測試 Ollama 回傳空白內容。"""

        mock_response = Mock()
        mock_response.json.return_value = {
            "message": {
                "content": "   "
            }
        }

        mock_post.return_value = mock_response

        provider = OllamaProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("空白內容", str(context.exception))

    @patch("ai.providers.ollama.requests.Session.post")
    def test_http_error(self, mock_post):
        """測試 Ollama 回傳 HTTP 錯誤。"""

        mock_response = Mock()

        mock_response.raise_for_status.side_effect = requests.HTTPError(
            "404 Client Error"
        )

        mock_post.return_value = mock_response

        provider = OllamaProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("伺服器回應錯誤", str(context.exception))


# ==========================================
# OpenAI Provider Tests
# ==========================================

class TestOpenAIProvider(unittest.TestCase):

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch("ai.providers.openai_provider.OpenAI")
    def test_success(self, mock_openai):
        """測試 OpenAI 正常回傳 AI 回答。"""

        mock_client = mock_openai.return_value

        mock_client.responses.create.return_value.output_text = (
            "你好，我是 OpenAI 助手。"
        )

        provider = OpenAIProvider()
        result = provider.generate("你好")

        self.assertEqual(result, "你好，我是 OpenAI 助手。")

        mock_openai.assert_called_once_with(
            api_key="test-api-key",
            timeout=120.0,
            max_retries=0,
        )

        mock_client.responses.create.assert_called_once_with(
            model="gpt-5.4-mini",
            input="你好",
            store=False,
            stream=False,
        )

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch("ai.providers.openai_provider.OpenAI")
    def test_timeout(self, mock_openai):
        """測試 OpenAI API 連線逾時。"""

        mock_client = mock_openai.return_value

        mock_request = requests.Request(
            "POST",
            "https://api.openai.com/v1/responses",
        ).prepare()

        mock_client.responses.create.side_effect = APITimeoutError(
            request=mock_request
        )

        provider = OpenAIProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("連線逾時", str(context.exception))

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch("ai.providers.openai_provider.OpenAI")
    def test_connection_error(self, mock_openai):
        """測試 OpenAI API 無法建立連線。"""

        mock_client = mock_openai.return_value

        mock_request = requests.Request(
            "POST",
            "https://api.openai.com/v1/responses",
        ).prepare()

        mock_client.responses.create.side_effect = APIConnectionError(
            request=mock_request
        )

        provider = OpenAIProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("無法連接 OpenAI API", str(context.exception))

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch("ai.providers.openai_provider.OpenAI")
    def test_authentication_error(self, mock_openai):
        """測試 OpenAI API Key 無效或未獲授權。"""

        mock_client = mock_openai.return_value

        mock_error = BaseException.__new__(AuthenticationError)
        BaseException.__init__(mock_error, "Invalid API Key")

        mock_client.responses.create.side_effect = mock_error

        provider = OpenAIProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("API Key 無效", str(context.exception))

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch("ai.providers.openai_provider.OpenAI")
    def test_empty_content(self, mock_openai):
        """測試 OpenAI 回傳空白內容。"""

        mock_client = mock_openai.return_value
        mock_client.responses.create.return_value.output_text = "   "

        provider = OpenAIProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("空白或無效", str(context.exception))

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch("ai.providers.openai_provider.OpenAI")
    def test_rate_limit_error(self, mock_openai):
        """測試 OpenAI API 使用額度或請求頻率受到限制。"""

        mock_client = mock_openai.return_value

        mock_error = BaseException.__new__(RateLimitError)
        BaseException.__init__(mock_error, "Rate limit exceeded")

        mock_client.responses.create.side_effect = mock_error

        provider = OpenAIProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("使用額度或請求頻率", str(context.exception))


# ==========================================
# NVIDIA Provider Tests
# ==========================================

class TestNVIDIAProvider(unittest.TestCase):

    @patch.dict(os.environ, {"NVIDIA_API_KEY": "test-api-key"})
    @patch("ai.providers.nvidia_provider.OpenAI")
    def test_success(self, mock_openai):
        """測試 NVIDIA 正常回傳 AI 回答。"""

        mock_client = mock_openai.return_value

        mock_client.chat.completions.create.return_value.choices = [
            Mock(
                finish_reason="stop",
                message=Mock(
                    content="你好，我是 NVIDIA 助手。"
                ),
            )
        ]

        provider = NVIDIAProvider()
        result = provider.generate("你好")

        self.assertEqual(result, "你好，我是 NVIDIA 助手。")

        mock_openai.assert_called_once_with(
            api_key="test-api-key",
            base_url="https://integrate.api.nvidia.com/v1",
            timeout=120.0,
            max_retries=0,
        )

        mock_client.chat.completions.create.assert_called_once_with(
            model="nvidia/nemotron-3.5-lightning-30b-a3b",
            messages=[{"role": "user", "content": "你好"}],
            stream=False,
        )

    @patch.dict(os.environ, {"NVIDIA_API_KEY": "test-api-key"})
    @patch("ai.providers.nvidia_provider.OpenAI")
    def test_timeout(self, mock_openai):
        """測試 NVIDIA API 連線逾時。"""

        mock_client = mock_openai.return_value

        mock_request = requests.Request(
            "POST",
            "https://integrate.api.nvidia.com/v1/chat/completions",
        ).prepare()

        mock_client.chat.completions.create.side_effect = APITimeoutError(
            request=mock_request
        )

        provider = NVIDIAProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("連線逾時", str(context.exception))

    @patch.dict(os.environ, {"NVIDIA_API_KEY": "test-api-key"})
    @patch("ai.providers.nvidia_provider.OpenAI")
    def test_connection_error(self, mock_openai):
        """測試 NVIDIA API 無法建立連線。"""

        mock_client = mock_openai.return_value

        mock_request = requests.Request(
            "POST",
            "https://integrate.api.nvidia.com/v1/chat/completions",
        ).prepare()

        mock_client.chat.completions.create.side_effect = APIConnectionError(
            request=mock_request
        )

        provider = NVIDIAProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("無法連接 NVIDIA API", str(context.exception))

    @patch.dict(os.environ, {"NVIDIA_API_KEY": "test-api-key"})
    @patch("ai.providers.nvidia_provider.OpenAI")
    def test_authentication_error(self, mock_openai):
        """測試 NVIDIA API Key 無效或未獲授權。"""

        mock_client = mock_openai.return_value

        mock_error = BaseException.__new__(AuthenticationError)
        BaseException.__init__(mock_error, "Invalid API Key")

        mock_client.chat.completions.create.side_effect = mock_error

        provider = NVIDIAProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("API Key 無效", str(context.exception))

    @patch.dict(os.environ, {"NVIDIA_API_KEY": "test-api-key"})
    @patch("ai.providers.nvidia_provider.OpenAI")
    def test_empty_content(self, mock_openai):
        """測試 NVIDIA 回傳空白內容。"""

        mock_client = mock_openai.return_value

        mock_client.chat.completions.create.return_value.choices = [
            Mock(
                finish_reason="stop",
                message=Mock(content="   "),
            )
        ]

        provider = NVIDIAProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("空白或無效", str(context.exception))

    @patch.dict(os.environ, {"NVIDIA_API_KEY": "test-api-key"})
    @patch("ai.providers.nvidia_provider.OpenAI")
    def test_finish_reason_length(self, mock_openai):
        """測試 NVIDIA 回應超過輸出長度限制。"""

        mock_client = mock_openai.return_value

        mock_client.chat.completions.create.return_value.choices = [
            Mock(
                finish_reason="length",
                message=Mock(content="這是一段尚未完成的回答"),
            )
        ]

        provider = NVIDIAProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("超過輸出長度限制", str(context.exception))

    @patch.dict(os.environ, {"NVIDIA_API_KEY": "test-api-key"})
    @patch("ai.providers.nvidia_provider.OpenAI")
    def test_rate_limit_error(self, mock_openai):
        """測試 NVIDIA API 使用額度或請求頻率受到限制。"""

        mock_client = mock_openai.return_value

        mock_error = BaseException.__new__(RateLimitError)
        BaseException.__init__(mock_error, "Rate limit exceeded")

        mock_client.chat.completions.create.side_effect = mock_error

        provider = NVIDIAProvider()

        with self.assertRaises(AIError) as context:
            provider.generate("你好")

        self.assertIn("使用額度或請求頻率", str(context.exception))


# ==========================================
# Run All Tests
# ==========================================

if __name__ == "__main__":
    unittest.main(verbosity=2)
