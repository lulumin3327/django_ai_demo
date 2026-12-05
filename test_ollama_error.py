from ai.providers.ollama import OllamaProvider
from ai.exceptions import AIError


provider = OllamaProvider(model="this-model-does-not-exist")

try:
    answer = provider.generate("Hello")
    print(answer)

except AIError as exc:
    print(f"成功捕捉錯誤：{exc}")