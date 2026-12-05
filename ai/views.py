
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from ai.exceptions import AIError
from ai.forms import CharacterCreateForm, GameActionForm, PromptForm
from ai.services.assets import static_if_exists
from ai.services.content import CHAPTER_TITLE, MENU_INTRO, class_list
from ai.services.game_engine import (
    ActionError,
    build_ending_context,
    build_play_context,
    create_game,
    latest_game,
    perform_action,
)
from mysite.ai.registry import get_provider


def _session_key(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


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


@never_cache
@require_http_methods(["GET"])
def game_menu(request):
    key = _session_key(request)
    return render(
        request,
        "ai/menu.html",
        {
            "intro": MENU_INTRO,
            "chapter": CHAPTER_TITLE,
            "logo_url": static_if_exists("ai/images/ui/logo.png"),
            "menu_bg": static_if_exists("ai/images/backgrounds/main-menu.jpg"),
            "can_continue": latest_game(key, complete=False) is not None,
            "can_review": latest_game(key, complete=True) is not None,
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def character_create(request):
    if request.method == "POST":
        form = CharacterCreateForm(request.POST)
        if form.is_valid():
            game, warning = create_game(
                _session_key(request),
                form.cleaned_data["name"],
                form.cleaned_data["character_class"],
                form.cleaned_data["provider"],
            )
            if warning:
                messages.warning(
                    request,
                    "說書人暫時無法回應，已改用預設開場。遊戲進度已保存，稍後可以再試。",
                )
            return redirect("game_play")
    else:
        form = CharacterCreateForm()

    return render(
        request,
        "ai/create.html",
        {
            "form": form,
            "classes": class_list(),
            "chapter": CHAPTER_TITLE,
        },
    )


@never_cache
@require_http_methods(["GET"])
def game_play(request):
    game = latest_game(_session_key(request), complete=False)
    if game is None:
        if latest_game(_session_key(request), complete=True) is not None:
            return redirect("game_ending")
        return redirect("game_menu")

    context = build_play_context(game)
    context["chapter"] = CHAPTER_TITLE
    return render(request, "ai/game.html", context)


@never_cache
@require_http_methods(["POST"])
def game_action(request):
    key = _session_key(request)
    game = latest_game(key, complete=False)
    if game is None:
        if latest_game(key, complete=True) is not None:
            messages.error(request, "第一章已經完成，不能再次推進結局。")
            return redirect("game_ending")
        return redirect("game_menu")

    form = GameActionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "無法辨識的行動。")
        return redirect("game_play")

    try:
        perform_action(
            game,
            form.cleaned_data["action"],
            form.cleaned_data["text"],
        )
    except ActionError as exc:
        messages.error(request, str(exc))
        return redirect("game_play")
    except AIError as exc:
        messages.error(
            request,
            f"說書人暫時無法回應，這一回合沒有被消耗。原因：{exc}",
        )
        return redirect("game_play")

    game.refresh_from_db()
    if game.is_complete:
        return redirect("game_ending")
    return redirect("game_play")


@never_cache
@require_http_methods(["GET"])
def game_ending(request):
    game = latest_game(_session_key(request), complete=True)
    if game is None:
        return redirect("game_menu")
    context = build_ending_context(game)
    return render(request, "ai/ending.html", context)
