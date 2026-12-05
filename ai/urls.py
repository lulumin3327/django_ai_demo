
from django.urls import path

from ai import views


urlpatterns = [
    path("", views.game_menu, name="game_menu"),
    path("chat/", views.ai_chat, name="ai_chat"),
    path("game/new/", views.character_create, name="character_create"),
    path("game/", views.game_play, name="game_play"),
    path("game/action/", views.game_action, name="game_action"),
    path("game/ending/", views.game_ending, name="game_ending"),
]
