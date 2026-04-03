from django.urls import path
from aiagent.views import ChatAPIView
from aiagent.stream_views import ChatStreamView

urlpatterns = [
    path("chat/", ChatAPIView.as_view(), name="chat"),
    path("chat/stream/", ChatStreamView.as_view(), name="chat-stream"),
]
