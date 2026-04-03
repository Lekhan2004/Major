from django.conf import settings
from django.db import models


class Conversation(models.Model):
    """
    Represents a single chat session (New Chat).
    """

    STATUS_CHOICES = (
        ("open", "Open"),
        ("closed", "Closed"),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversations",
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="open",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Conversation {self.id} ({self.status})"


class Message(models.Model):
    """
    Stores each message inside a conversation.
    Content is stored as JSON for LLM friendliness.
    """

    ROLE_CHOICES = (
        ("user", "user"),
        ("assistant", "assistant"),
    )

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
    )

    # PostgreSQL JSONB (Django handles this automatically)
    content = models.JSONField()

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.role} message (Conversation {self.conversation.id})"
class ConversationMemory(models.Model):
    """
    Stores long-term summarized memory for a conversation.
    One row per conversation.
    """

    conversation = models.OneToOneField(
        Conversation,
        on_delete=models.CASCADE,
        related_name="memory",
    )

    # Summarized long-term context
    memory = models.JSONField(default=dict)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Memory for Conversation {self.conversation.id}"
