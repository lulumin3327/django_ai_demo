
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


class NVIDIAProvider:
    """使用 NVIDIA API 產生文字。"""

    def __init__(self):
        api_key = os.getenv("NVIDIA_API_KEY")

        if not api_key:
            raise AIError("尚未設定 NVIDIA_API_KEY。")

        self.client = OpenAI(
            api_key=api_key,
            base_url="https://integrate.api.nvidia.com/v1",
            timeout=120.0,
            max_retries=0,
        )

    def generate(self, prompt: str) -> str:
        """傳送提示詞給 NVIDIA，並回傳 AI 產生的文字。"""

        try:
            response = self.client.chat.completions.create(
                model="nvidia/nemotron-3.5-lightning-30b-a3b",
                messages=[
                    {
                        "role": "user",
                        "content": prompt,
                    }
                ],
                stream=False,
            )

            # 檢查是否因輸出長度限制而截斷
            choice = response.choices[0]

            if choice.finish_reason == "length":
                raise AIError("NVIDIA 回應超過輸出長度限制，內容可能不完整。")

            content = choice.message.content

            if not isinstance(content, str) or not content.strip():
                raise AIError("NVIDIA 回傳了空白或無效的文字內容。")

            return content

        except APITimeoutError as exc:
            raise AIError("NVIDIA 連線逾時，請稍後再試。") from exc

        except APIConnectionError as exc:
            raise AIError("無法連接 NVIDIA API，請檢查網路連線。") from exc

        except AuthenticationError as exc:
            raise AIError("NVIDIA API Key 無效或未獲授權。") from exc

        except PermissionDeniedError as exc:
            raise AIError("NVIDIA API 權限不足。") from exc

        except RateLimitError as exc:
            raise AIError("NVIDIA API 使用額度或請求頻率受到限制。") from exc

        except APIStatusError as exc:
            raise AIError("NVIDIA API 發生伺服器錯誤。") from exc

        except OpenAIError as exc:
            raise AIError("NVIDIA API 發生未預期錯誤。") from exc

        except AIError:
            raise
