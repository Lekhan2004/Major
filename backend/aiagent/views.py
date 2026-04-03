from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User
from django.conf import settings

from conversations.services import ConversationService, ConversationMemoryService
from aiagent.gemini import GeminiService
from aiagent.ollama_service import OllamaService
from documents.models import Document
from retrieval.hybrid_retrieval import HybridRetrieval
from retrieval.math_detector import MathQueryDetector


# ─── Prompt constants ────────────────────────────────────────────────────────

_MATH_RULES = """\
MATH RULES — follow strictly:
1. NEVER invent formulas or theorems. Only use what appears in DOCUMENTS below or \
what you are 100% certain about.
2. Show step-by-step reasoning for all computations.
3. Cite [Source N] when using a result from a document.
4. If uncertain, say so explicitly.

"""

_WORD_PROBLEM_COT = """\
WORD PROBLEM RULES:
1. List the given quantities and what is being asked.
2. Write the formula or relationship before calculating.
3. Use the numbers from the USER question unless a retrieved document is clearly the same problem.
4. Use retrieved documents for method or pattern guidance, not for copying unrelated numbers.
5. Show the arithmetic clearly and end with: ANSWER: [value]

"""


def _format_rag_block(chunks: list[dict]) -> tuple[str, list[dict]]:
    """
    Build the RELEVANT DOCUMENTS block matching gsm8k_rag_response.json format.
    Returns (context_string, sources_list).
    """
    if not chunks:
        return "", []

    lines = ["RELEVANT DOCUMENTS:\n"]
    sources = []

    for i, chunk in enumerate(chunks, 1):
        doc   = chunk.get("source_document", "Unknown")
        method = chunk.get("retrieval_method", "")
        star  = " ★" if chunk.get("boosted") else ""
        lines.append(f"\n[Source {i}: {doc} | {method}{star}]\n")
        lines.append(chunk.get("text", "") + "\n")
        sources.append({
            "source":           doc,
            "retrieval_method": method,
            "boosted":          chunk.get("boosted", False),
            "distance":         chunk.get("distance", 0),
        })

    return "".join(lines), sources


def _build_prompt(
    user_message: str,
    recent_messages: list,
    long_term_memory: str,
    rag_context: str,
    is_math: bool,
    is_word_problem: bool,
    topic: str,
) -> str:
    parts = ["You are a helpful, rigorous AI assistant.\n\n"]

    if is_word_problem:
        parts.append(_WORD_PROBLEM_COT)
    elif is_math:
        parts.append(f"MATH TOPIC: {topic.upper()}\n\n")
        parts.append(_MATH_RULES)

    if long_term_memory:
        parts.append(f"CONTEXT ABOUT USER:\n{long_term_memory}\n\n")

    if rag_context:
        parts.append(rag_context)
        parts.append(
            "\nUse the above documents only when they are relevant. "
            "Treat them as method references unless the document clearly matches the same problem. "
            "Cite [Source N] when you rely on a document-based result.\n\n"
        )

    if recent_messages:
        parts.append("RECENT CONVERSATION:\n")
        for msg in recent_messages:
            role = "USER" if msg.role == "user" else "ASSISTANT"
            parts.append(f"{role}: {msg.content.get('text', '')}\n")
        parts.append("\n")

    parts.append(f"User: {user_message}\nAssistant:")
    return "".join(parts)


# ─── View ────────────────────────────────────────────────────────────────────

class ChatAPIView(APIView):

    def get(self, request):
        return Response({
            "status": "Chat API running",
            "provider": settings.LLM_PROVIDER,
            "model": settings.OLLAMA_MODEL,
        })

    def post(self, request):
        print("\n" + "=" * 60)
        print("[Chat] POST /api/chat/")

        # 1. Parse
        user_message    = request.data.get("message", "").strip()
        conversation_id = request.data.get("conversation_id")

        if not user_message:
            return Response({"error": "Message is required"}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.first()
        if not user:
            return Response({"error": "No user found. Run createsuperuser."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # 2. Conversation
        try:
            conversation = ConversationService.get_or_create_conversation(
                user=user, conversation_id=conversation_id
            )
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        # 3. Save user message
        ConversationService.save_message(conversation, role="user", content={"text": user_message})

        # 4. Memory
        recent_messages  = ConversationService.get_recent_messages(conversation, limit=5)
        long_term_memory = ConversationMemoryService.build_summary(conversation)

        # 5. Classify query
        qmeta          = MathQueryDetector.get_query_metadata(user_message)
        is_math        = qmeta["is_math"]
        is_word        = qmeta["is_word_problem"]
        topic          = qmeta["topic"]
        qtype          = qmeta["query_type"]
        print(f"[Chat] math={is_math} word_problem={is_word} topic={topic} type={qtype}")

        # 6. Standard → HyDE → Merge/Rerank
        rag_context = ""
        sources     = []
        rag_trace   = None
        has_docs    = Document.objects.filter(user=user, processed=True).exists()
        retrieval_mode = request.data.get("retrieval_mode")

        if has_docs:
            try:
                print("[Chat] Running HyDE hybrid retrieval...")
                retriever = HybridRetrieval()
                # retrieve_with_trace returns (enriched_chunks, trace_dict)
                chunks, rag_trace = retriever.retrieve_with_trace(
                    user_message,
                    n_results=settings.RAG_FINAL_RESULTS,
                    use_hyde=True,
                    retrieval_mode=retrieval_mode,
                )
                if chunks:
                    rag_context, sources = _format_rag_block(chunks)
                    boosted = sum(1 for c in chunks if c.get("boosted"))
                    print(f"[Chat] {len(chunks)} chunks ({boosted} boosted)")
                elif rag_trace:
                    print(
                        "[Chat] Retrieval rejected context: "
                        f"{rag_trace.get('decision', {}).get('reason', 'unknown reason')}"
                    )
            except Exception as e:
                print(f"[Chat] RAG error (skipping): {e}")
        else:
            print("[Chat] No processed documents - RAG skipped")

        # 7. Build prompt
        prompt = _build_prompt(
            user_message=user_message,
            recent_messages=recent_messages,
            long_term_memory=long_term_memory,
            rag_context=rag_context,
            is_math=is_math,
            is_word_problem=is_word,
            topic=topic,
        )
        print(f"[Chat] Prompt length: {len(prompt)} chars")

        # 8. LLM call
        try:
            if settings.LLM_PROVIDER == "gemini":
                service = GeminiService()
            else:
                service = OllamaService(model=settings.OLLAMA_MODEL)
            reply = service.get_response(prompt)
            print(f"[Chat] Reply: {len(reply)} chars")
        except Exception as e:
            print(f"[Chat] LLM error: {e}")
            return Response({"error": f"LLM error: {str(e)}"}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        # 9. Fill prompt into the trace
        if rag_trace:
            rag_trace["prompt_sent_to_llm"] = prompt

        # 10. Save assistant reply + full RAG trace into Message.content
        assistant_content = {"text": reply}
        if rag_trace:
            assistant_content["rag_trace"] = rag_trace

        # Ensure the DB connection hasn't dropped while we waited for the LLM
        from django.db import connection
        connection.close()
        
        ConversationService.save_message(conversation, role="assistant", content=assistant_content)

        # 10. Respond
        resp = {
            "conversation_id": conversation.id,
            "reply":           reply,
            "rag_used":        bool(rag_context),
            "math_detected":   is_math,
            "word_problem":    is_word,
            "topic":           topic,
            "query_type":      qtype,
            "retrieval_mode":  (
                (rag_trace or {}).get("decision", {}).get("mode")
                or retrieval_mode
                or settings.RAG_RETRIEVAL_MODE
            ),
        }
        if sources:
            resp["sources"] = sources
        if rag_trace:
            resp["rag_trace"] = rag_trace

        print("=" * 60 + "\n")
        return Response(resp, status=status.HTTP_200_OK)
