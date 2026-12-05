
import os

from dotenv import load_dotenv
from openai import (
    OpenAI,
    APITimeoutError,
    APIConnectionError,
    AuthenticationError,
    PermissionDeniedError,
    RateLimitError,
    APIStatusError,
    OpenAIError,
)

from ai.exceptions import AIError


# 載入專案根目錄的 .env
load_dotenv()


class OpenAIProvider:
    """使用 OpenAI Responses API 產生文字。"""

    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")

        if not api_key:
            raise AIError("尚未設定 OPENAI_API_KEY。")

        self.client = OpenAI(
            api_key=api_key,
            timeout=120.0,
            max_retries=0,
        )

    def generate(self, prompt: str) -> str:
        """傳送提示詞給 OpenAI，並回傳 AI 產生的文字。"""

        try:
            response = self.client.responses.create(
                model="gpt-5.4-mini",
                input=prompt,
                store=False,
                stream=False,
            )

            content = response.output_text

            if not isinstance(content, str) or not content.strip():
                raise AIError("OpenAI 回傳了空白或無效的文字內容。")

            return content

        except APITimeoutError as exc:
            raise AIError("OpenAI 連線逾時，請稍後再試。") from exc

        except APIConnectionError as exc:
            raise AIError("無法連接 OpenAI API，請檢查網路連線。") from exc

        except AuthenticationError as exc:
            raise AIError("OpenAI API Key 無效或未獲授權。") from exc

        except PermissionDeniedError as exc:
            raise AIError("OpenAI API 權限不足。") from exc

        except RateLimitError as exc:
            raise AIError("OpenAI API 使用額度或請求頻率受到限制。") from exc

        except APIStatusError as exc:
            raise AIError("OpenAI API 發生伺服器錯誤。") from exc

        except OpenAIError as exc:
            raise AIError("OpenAI API 發生未預期錯誤。") from exc

        except AIError:
            raise
