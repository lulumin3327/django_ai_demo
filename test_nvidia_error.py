
from ai.providers.nvidia_provider import NVIDIAProvider
from ai.exceptions import AIError


try:
    provider = NVIDIAProvider()
    print("NVIDIA Provider 初始化成功！")

except AIError as exc:
    print(f"成功捕捉預期錯誤：{exc}")
