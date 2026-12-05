
from django.urls import path

from ai import views


urlpatterns = [
    path("", views.ai_chat, name="ai_chat"),
]
