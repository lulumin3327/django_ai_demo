
import requests
import time

from ai.exceptions import AIError


class OllamaProvider:
    """使用本機 Ollama API 產生文字。"""

    def __init__(
        self,
        model: str = "qwen2.5:0.5b",
        base_url: str = "http://127.0.0.1:11434",
    ):
        self.model = model
        self.base_url = base_url

        # 建立 HTTP Session
        self.session = requests.Session()

        # 不使用系統環境變數中的代理設定
        self.session.trust_env = False

    def generate(self, prompt: str) -> str:
        """傳送提示詞給 Ollama，並回傳 AI 產生的文字。"""

        url = f"{self.base_url}/api/chat"

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {
                "num_predict": 256,
                "temperature": 0.7,
                },
            }

        try:
            # 記錄請求開始時間
            start_time = time.time()

            print("[Ollama] 開始請求")
            print(f"[Ollama] Model: {self.model}")
            print(f"[Ollama] Prompt 長度: {len(prompt)} 字元")
            print(f"[Ollama] 實際 Prompt：\n{prompt}")

            response = self.session.post(
                url,
                json=payload,
                timeout=(3.05, 120),
            )

            # 顯示 HTTP 回應時間
            elapsed = time.time() - start_time
            print(f"[Ollama] HTTP 回應時間: {elapsed:.2f} 秒")

            # HTTP 狀態碼不是成功狀態時，產生 HTTPError
            response.raise_for_status()

            # 將回應內容解析成 JSON
            data = response.json()

            # 確認 JSON 最外層是字典
            if not isinstance(data, dict):
                raise AIError("Ollama 回傳的資料格式不正確。")

            # 確認回傳資料包含 message
            message = data.get("message")

            if not isinstance(message, dict):
                raise AIError("Ollama 回傳的資料格式不正確。")

            # 確認 content 是有效文字
            content = message.get("content")

            if not isinstance(content, str):
                raise AIError("Ollama 回傳的內容不是文字。")

            if not content.strip():
                raise AIError("Ollama 回傳了空白內容。")

            return content

        except requests.Timeout as exc:
            print("[Ollama] 請求逾時")

            raise AIError(
                "Ollama 連線逾時，請稍後再試。"
            ) from exc

        except requests.ConnectionError as exc:
            print(f"[Ollama] 連線失敗: {exc}")

            raise AIError(
                "無法連接 Ollama，請確認 Ollama 正在執行。"
            ) from exc

        except requests.HTTPError as exc:
            print(f"[Ollama] HTTP 錯誤: {exc}")

            raise AIError(
                "Ollama 伺服器回應錯誤，請確認模型或 API 設定。"
            ) from exc

        except requests.exceptions.JSONDecodeError as exc:
            print(f"[Ollama] JSON 解析失敗: {exc}")

            raise AIError(
                "Ollama 回傳的資料不是有效的 JSON。"
            ) from exc

        except AIError:
            raise

        except requests.RequestException as exc:
            print(f"[Ollama] 請求錯誤: {exc}")

            raise AIError(
                "Ollama 發生連線或請求錯誤，請稍後再試。"
            ) from exc
