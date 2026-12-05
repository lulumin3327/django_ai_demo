
import re

from django import forms

from ai.services.content import CLASSES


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


class CharacterCreateForm(forms.Form):
    """角色名稱、職業與 AI。能力值不接受前端輸入。"""

    name = forms.CharField(
        max_length=20,
        min_length=1,
        strip=True,
        label="角色名稱",
        widget=forms.TextInput(
            attrs={
                "maxlength": "20",
                "autocomplete": "off",
                "placeholder": "例如：灰行者",
            }
        ),
    )
    character_class = forms.ChoiceField(
        choices=[(key, value["name"]) for key, value in CLASSES.items()],
        label="職業",
    )
    provider = forms.ChoiceField(
        choices=PromptForm.PROVIDER_CHOICES,
        label="說書人",
    )

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not re.fullmatch(r"[0-9A-Za-z\u4e00-\u9fff ]{1,20}", name):
            raise forms.ValidationError("名稱只能使用中文、英文、數字與空格，最多 20 字。")
        return name


class GameActionForm(forms.Form):
    action = forms.CharField(max_length=40, strip=True)
    text = forms.CharField(max_length=500, required=False, strip=True)
