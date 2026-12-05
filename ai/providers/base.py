
from typing import Protocol


class TextProvider(Protocol):
    """所有 AI Provider 必須遵守的共同介面。"""

    def generate(self, prompt: str) -> str:
        """接收提示詞，並回傳 AI 產生的文字。"""
        ...