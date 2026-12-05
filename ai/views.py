
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from ai.forms import PromptForm
from ai.exceptions import AIError
from mysite.ai.registry import get_provider


@never_cache
@require_http_methods(["GET", "POST"])
def ai_chat(request):

    answer = None
    error = None

    if request.method == "POST":
        form = PromptForm(request.POST)

        if form.is_valid():
            provider_name = form.cleaned_data["provider"]
            prompt = form.cleaned_data["prompt"]

            try:
                provider = get_provider(provider_name)
                answer = provider.generate(prompt)

            except AIError as exc:
                error = str(exc)

    else:
        form = PromptForm()

    return render(
        request,
        "ai/chat.html",
        {
            "form": form,
            "answer": answer,
            "error": error,
        },
    )
