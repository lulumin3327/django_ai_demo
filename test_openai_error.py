from ai.providers.openai_provider import OpenAIProvider
from ai.exceptions import AIError


try:
    provider = OpenAIProvider()
    print("OpenAI Provider 初始化成功！")

except AIError as exc:
    print(f"成功捕捉預期錯誤：{exc}")