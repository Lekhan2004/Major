"""
Streaming Chat View — Server-Sent Events (SSE)
-----------------------------------------------
Runs each pipeline step separately and yields an SSE event as soon as
each step completes. The frontend reads these events and shows each step
the moment it arrives — exactly like GPT/Gemini's real-time thinking display.

Events emitted:
  data: {"type": "step_start", "step": "standard"}
  data: {"type": "step_done",  "step": "standard", "count": 4, "chunks": [...]}
  data: {"type": "step_start", "step": "hyde"}
  data: {"type": "step_done",  "step": "hyde", "count": 4, "hypothesis": "...", "chunks": [...]}
  data: {"type": "step_start", "step": "merge"}
  data: {"type": "step_done",  "step": "merge", "count": 4, "chunks": [...]}
  data: {"type": "step_start", "step": "prompt"}
  data: {"type": "step_done",  "step": "prompt"}
  data: {"type": "reply",      "text": "...", "rag_trace": {...}}
  data: {"type": "error",      "message": "..."}
"""

import json
import traceback

from django.http import StreamingHttpResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.contrib.auth.models import User
from django.conf import settings

from conversations.services import ConversationService, ConversationMemoryService
from documents.models import Document, DocumentChunk
from retrieval.embeddings import EmbeddingsService
from retrieval.vector_store import VectorStore
from retrieval.hyde_generator import HyDEGenerator
from retrieval.hybrid_retrieval import HybridRetrieval
from retrieval.math_detector import MathQueryDetector
from aiagent.ollama_service import OllamaService


def _sse(event_dict: dict) -> str:
    """Format a dict as an SSE data line."""
    return f"data: {json.dumps(event_dict)}\n\n"


def _enrich_chunks(raw_chunks: list) -> list:
    """
    Enrich raw ChromaDB chunks with full text + document title from Postgres.

    Output schema matches HybridRetrieval._enrich() and _format_rag_block():
      source_document  – document title (used by _format_rag_block)
      text             – full chunk text  (used by _format_rag_block)
      retrieval_method – found_by label  (used by _format_rag_block)
      boosted          – True when found by both paths
      text_preview     – first 200 chars  (used by frontend SSE events)
      source           – alias of source_document (used by frontend SSE events)
      distance, found_by, chunk_id – standard fields
    """
    out = []
    for c in raw_chunks:
        found_by = c.get("found_by", "")
        try:
            db = DocumentChunk.objects.get(embedding_id=c["chunk_id"])
            full_text = db.text_content or ""
            title     = db.document.title
        except DocumentChunk.DoesNotExist:
            full_text = c.get("text", "") or ""
            title     = "Unknown"

        out.append({
            # ── Keys expected by _format_rag_block ──
            "source_document":  title,
            "text":             full_text,
            "retrieval_method": found_by,
            "boosted":          found_by == "both",
            # ── Extra keys used by frontend SSE events ──
            "text_preview":     full_text[:200],
            "source":           title,           # convenience alias
            # ── Standard fields ──
            "chunk_id":         c["chunk_id"],
            "distance":         round(c["distance"], 2),
            "found_by":         found_by,
        })
    return out


def _build_prompt_text(
    user_message, recent_messages, long_term_memory, rag_context,
    is_math, is_word_problem, topic
):
    """Re-use the same prompt builder logic from views.py."""
    from aiagent.views import _MATH_RULES, _WORD_PROBLEM_COT, _format_rag_block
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
        parts.append("\nUse above Documents to answer. Cite [Source N].\n\n")
    if recent_messages:
        parts.append("RECENT CONVERSATION:\n")
        for msg in recent_messages:
            role = "USER" if msg.role == "user" else "ASSISTANT"
            parts.append(f"{role}: {msg.content.get('text', '')}\n")
        parts.append("\n")
    parts.append(f"User: {user_message}\nAssistant:")
    return "".join(parts)


def pipeline_event_stream(user_message, conversation_id, user):
    """
    Generator that yields SSE events as each pipeline step completes.
    Saves the final reply + rag_trace to the DB when done.
    """
    print("In pipeline")
    embeddings   = EmbeddingsService()
    vector_store = VectorStore()
    hyde_gen     = HyDEGenerator()
    retriever    = HybridRetrieval()

    qmeta      = MathQueryDetector.get_query_metadata(user_message)
    is_math    = qmeta["is_math"]
    is_word    = qmeta["is_word_problem"]
    topic      = qmeta["topic"]
    qtype      = qmeta["query_type"]

    has_docs = Document.objects.filter(user=user, processed=True).exists()

    standard_chunks_raw = []
    hyde_chunks_raw     = []
    merged_chunks       = []
    hypothesis          = user_message
    rag_context         = ""
    sources             = []
    rag_trace           = None

    print("Has Docs: {}", has_docs)
    
    if has_docs:
        try:
            # ── Step 1: Standard retrieval ──────────────────────────
            yield _sse({"type": "step_start", "step": "standard"})
            try:
                emb = embeddings.embed_query(user_message)
                results = vector_store.search(emb, n_results=4)
                standard_chunks_raw = HybridRetrieval._parse_results(results, "standard")
            except Exception as e:
                print(f"[Stream] Standard error: {e}")

            std_enriched = _enrich_chunks(standard_chunks_raw)
            print("Standard enriched: {}", std_enriched)
            yield _sse({
                "type":   "step_done",
                "step":   "standard",
                "count":  len(standard_chunks_raw),
                "chunks": std_enriched,
            })

            # ── Step 2: HyDE retrieval ───────────────────────────────
            yield _sse({"type": "step_start", "step": "hyde"})
            try:
                hypothesis = hyde_gen.generate_hypothetical_answer(user_message, topic, qtype)
                emb2 = embeddings.embed_text(hypothesis)
                results2 = vector_store.search(emb2, n_results=4)
                hyde_chunks_raw = HybridRetrieval._parse_results(results2, "hyde")
                print("HyDE chunks raw: {}", hyde_chunks_raw)
            except Exception as e:
                print(f"[Stream] HyDE error: {e}")

            hyde_enriched = _enrich_chunks(hyde_chunks_raw)
            print("HyDE enriched: {}", hyde_enriched)
            yield _sse({
                "type":       "step_done",
                "step":       "hyde",
                "count":      len(hyde_chunks_raw),
                "hypothesis": hypothesis,
                "chunks":     hyde_enriched,
            })

            # ── Step 3: Merge & Re-rank ──────────────────────────────
            yield _sse({"type": "step_start", "step": "merge"})
            merged_chunks = retriever._merge_and_rerank(
                query=user_message,
                qmeta=qmeta,
                standard_chunks=standard_chunks_raw,
                hyde_chunks=hyde_chunks_raw,
                n=4,
            )
            merged_enriched = _enrich_chunks(merged_chunks)
            print("Merged enriched: {}", merged_enriched)
            yield _sse({
                "type":   "step_done",
                "step":   "merge",
                "count":  len(merged_chunks),
                "chunks": merged_enriched,
            })

            # Build RAG context block from merged
            from aiagent.views import _format_rag_block
            if merged_enriched:
                rag_context, sources = _format_rag_block(merged_enriched)

            # Build partial trace
            rag_trace = {
                "query": user_message,
                "standard_retrieval": {
                    "input": user_message,
                    "method": "Embed query → Search",
                    "results_count": len(standard_chunks_raw),
                    "chunks": [{"chunk_id": c["chunk_id"], "text_preview": c.get("text_preview","")[:200], "source": c.get("source",""), "distance": c["distance"]} for c in std_enriched],
                },
                "hyde_retrieval": {
                    "input": hypothesis,
                    "method": "Generate hypothesis → Embed → Search",
                    "results_count": len(hyde_chunks_raw),
                    "chunks": [{"chunk_id": c["chunk_id"], "text_preview": c.get("text_preview","")[:200], "source": c.get("source",""), "distance": c["distance"]} for c in hyde_enriched],
                },
                "final_merged": {
                    "method": "Merge + De-duplicate + Re-rank",
                    "results_count": len(merged_chunks),
                    "chunks": [{"chunk_id": c["chunk_id"], "text_preview": c.get("text_preview","")[:200], "source": c.get("source",""), "distance": c["distance"], "found_by": c.get("found_by","")} for c in merged_enriched],
                },
                "prompt_sent_to_llm": "",
            }
            print("RAG trace: {}", rag_trace)

        except Exception as e:
            print(f"[Stream] RAG error: {e}")
            traceback.print_exc()

    # ── Step 4: Build prompt ─────────────────────────────────────────
    yield _sse({"type": "step_start", "step": "prompt"})
    try:
        conversation = ConversationService.get_or_create_conversation(
            user=user, conversation_id=conversation_id
        )
    except Exception:
        conversation = ConversationService.get_or_create_conversation(user=user)

    ConversationService.save_message(conversation, role="user", content={"text": user_message})
    recent_messages  = ConversationService.get_recent_messages(conversation, limit=5)
    long_term_memory = ConversationMemoryService.build_summary(conversation)

    prompt = _build_prompt_text(
        user_message, recent_messages, long_term_memory, rag_context,
        is_math, is_word, topic
    )
    print("\n\nPrompt: {}", prompt)
    if rag_trace:
        rag_trace["prompt_sent_to_llm"] = prompt

    yield _sse({"type": "step_done", "step": "prompt", "prompt_preview": prompt[:4000]})

    # ── LLM call ─────────────────────────────────────────────────────
    try:
        service = OllamaService(model=settings.OLLAMA_MODEL)
        reply   = service.get_response(prompt)
    except Exception as e:
        yield _sse({"type": "error", "message": str(e)})
        return

    # ── Save to DB ───────────────────────────────────────────────────
    assistant_content = {"text": reply}
    if rag_trace:
        assistant_content["rag_trace"] = rag_trace
    ConversationService.save_message(conversation, role="assistant", content=assistant_content)

    # ── Final event ──────────────────────────────────────────────────
    yield _sse({
        "type":          "reply",
        "text":           reply,
        "conversation_id": conversation.id,
        "rag_used":       bool(rag_context),
        "math_detected":  is_math,
        "word_problem":   is_word,
        "topic":          topic,
        "rag_trace":      rag_trace,
    })


@method_decorator(csrf_exempt, name="dispatch")
class ChatStreamView(View):
    """
    POST /api/chat/stream/
    Returns a Server-Sent Events stream — one event per pipeline step.
    """

    def post(self, request):
        try:
            body         = json.loads(request.body)
            user_message = body.get("message", "").strip()
            conv_id      = body.get("conversation_id")
        except (json.JSONDecodeError, KeyError):
            return StreamingHttpResponse(
                iter([_sse({"type": "error", "message": "Invalid JSON body"})]),
                content_type="text/event-stream",
                status=400,
            )

        if not user_message:
            return StreamingHttpResponse(
                iter([_sse({"type": "error", "message": "message is required"})]),
                content_type="text/event-stream",
                status=400,
            )

        user = User.objects.first()
        if not user:
            return StreamingHttpResponse(
                iter([_sse({"type": "error", "message": "No user found"})]),
                content_type="text/event-stream",
                status=500,
            )

        response = StreamingHttpResponse(
            pipeline_event_stream(user_message, conv_id, user),
            content_type="text/event-stream",
        )
        response["Cache-Control"]               = "no-cache"
        response["X-Accel-Buffering"]           = "no"
        response["Access-Control-Allow-Origin"] = "*"
        return response

    def options(self, request):
        response = StreamingHttpResponse(iter([]), content_type="text/event-stream")
        response["Access-Control-Allow-Origin"]  = "*"
        response["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        response["Access-Control-Allow-Headers"] = "Content-Type"
        return response
