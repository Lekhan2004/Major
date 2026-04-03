from django.core.exceptions import ObjectDoesNotExist
from .models import Conversation, Message, ConversationMemory


class ConversationService:
    @staticmethod
    def get_or_create_conversation(user, conversation_id=None):
        if conversation_id:
            try:
                return Conversation.objects.get(id=conversation_id, user=user)
            except ObjectDoesNotExist:
                raise ValueError("Invalid conversation_id")

        return Conversation.objects.create(user=user)

    @staticmethod
    def save_message(conversation, role, content):
        return Message.objects.create(
            conversation=conversation,
            role=role,
            content=content
        )

    @staticmethod
    def get_recent_messages(conversation, limit=5):
        """
        Short-term memory:
        Fetch last N messages in chronological order.
        """
        return (
            Message.objects
            .filter(conversation=conversation)
            .order_by("-created_at")[:limit]
            [::-1]
        )


class ConversationMemoryService:
    @staticmethod
    def upsert_memory(conversation, memories: list):
        """
        Merge extracted memories into key–value JSON memory.
        """
        memory_obj, _ = ConversationMemory.objects.get_or_create(
            conversation=conversation
        )

        data = memory_obj.memory  # existing dict

        for m in memories:
            if m.get("g", 0) < 4:
                continue  # confidence gate

            key = m.get("k")
            value = m.get("v")

            if key and value:
                data[key] = value  # 🔥 merge by key

        memory_obj.memory = data
        memory_obj.save()

        return memory_obj

    @staticmethod
    def build_summary(conversation) -> str:
        """
        Build LLM-ready long-term memory summary from key–value memory.
        """
        try:
            memory = conversation.memory.memory
        except ConversationMemory.DoesNotExist:
            return ""

        return " ".join(memory.values())
