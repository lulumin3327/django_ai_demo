
from django import forms


class PromptForm(forms.Form):

    PROVIDER_CHOICES = [
        ("ollama", "Ollama"),
        ("openai", "OpenAI"),
        ("nvidia", "NVIDIA"),
    ]

    provider = forms.ChoiceField(
        choices=PROVIDER_CHOICES,
        label="AI Provider",
    )

    prompt = forms.CharField(
        max_length=2000,
        strip=True,
        label="輸入提示詞",
        widget=forms.Textarea(
            attrs={
                "rows": 5,
                "placeholder": "請輸入你想詢問 AI 的內容……",
            }
        ),
    )
