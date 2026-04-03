from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User

from .models import Conversation, Message
from .serializers import ConversationSerializer, MessageSerializer


class ConversationListAPIView(APIView):
    """
    List all conversations for the user
    """

    def get(self, request):
        # TEMP: auth will replace this later
        user = User.objects.first()

        conversations = Conversation.objects.filter(user=user).order_by("-updated_at")
        serializer = ConversationSerializer(conversations, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)


class ConversationMessagesAPIView(APIView):
    """
    Get full message history for a conversation
    """

    def get(self, request, conversation_id):
        # TEMP: auth will replace this later
        user = User.objects.first()

        try:
            conversation = Conversation.objects.get(id=conversation_id, user=user)
        except Conversation.DoesNotExist:
            return Response(
                {"error": "Conversation not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        messages = Message.objects.filter(conversation=conversation).order_by("created_at")
        serializer = MessageSerializer(messages, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)
