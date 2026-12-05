
from ai.providers.ollama import OllamaProvider

provider = OllamaProvider()

answer = provider.generate(
    "請用繁體中文簡單介紹你自己。"
)

print("AI 回答：")
print(answer)
