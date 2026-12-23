from django.conf import settings

from ai.exceptions import AIError
from ai.providers.ollama import OllamaProvider
from ai.providers.openai_provider import OpenAIProvider
from ai.providers.nvidia_provider import NVIDIAProvider


# 只允許使用這三種 Provider
PROVIDERS = {
    "ollama": OllamaProvider,
    "openai": OpenAIProvider,
    "nvidia": NVIDIAProvider,
}


def get_provider(name: str):
    """依照名稱取得 AI Provider。"""

    provider_class = PROVIDERS.get(name)

    if provider_class is None:
        raise AIError(f"不支援的 AI Provider：{name}")

    if name == "ollama":
        return provider_class(
            base_url=settings.OLLAMA_BASE_URL
        )

    return provider_class()