"""
Hybrid Retrieval: Strategy Selection → Candidate Expansion → Weighted Rerank
----------------------------------------------------------------------------
This retriever is designed to be safer for smaller local models such as
Mistral 7B. It avoids forcing noisy context into the final prompt by:

- choosing retrieval strategy based on query type
- expanding candidate pools before reranking
- using lightweight weighted reranking instead of a simple merge heuristic
- rejecting weak retrieval when top matches are not confident enough
"""

from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings

from documents.models import DocumentChunk
from retrieval.embeddings import EmbeddingsService
from retrieval.hyde_generator import HyDEGenerator
from retrieval.math_detector import MathQueryDetector
from retrieval.vector_store import VectorStore


@dataclass
class RetrievalDecision:
    """Explain which retrieval path ran and whether the context was accepted."""

    mode: str
    use_standard: bool
    use_hyde: bool
    accepted: bool = True
    reason: str = ""


class HybridRetrieval:
    """Run standard retrieval, optional HyDE retrieval, and weighted reranking."""

    def __init__(self):
        self.embeddings = EmbeddingsService()
        self.vector_store = VectorStore()
        self.hyde_gen = HyDEGenerator()
        self.standard_candidates = settings.RAG_STANDARD_CANDIDATES
        self.hyde_candidates = settings.RAG_HYDE_CANDIDATES
        self.max_accepted_distance = settings.RAG_MAX_ACCEPTED_DISTANCE

    def retrieve(
        self,
        query: str,
        n_results: int = 4,
        use_hyde: bool = True,
        retrieval_mode: str | None = None,
    ) -> list[dict]:
        """Run retrieval and return raw ranked chunk dictionaries."""
        chunks, _ = self._retrieve_with_trace_internal(query, n_results, use_hyde, retrieval_mode)
        return chunks

    def retrieve_with_trace(
        self,
        query: str,
        n_results: int = 4,
        use_hyde: bool = True,
        prompt: str = "",
        retrieval_mode: str | None = None,
    ) -> tuple[list[dict], dict]:
        """Run retrieval and return enriched chunks plus a debug trace."""
        chunks, trace = self._retrieve_with_trace_internal(query, n_results, use_hyde, retrieval_mode)
        enriched = self._enrich(chunks)
        trace["prompt_sent_to_llm"] = prompt
        trace["final_merged"]["chunks"] = [
            {
                "chunk_id": c["chunk_id"],
                "text_preview": (c.get("text", "") or "")[:200],
                "source": c.get("source_document", "Unknown"),
                "distance": c.get("distance", 0),
                "found_by": c.get("found_by", ""),
                "rerank_score": c.get("rerank_score", 0),
            }
            for c in enriched
        ]
        return enriched, trace

    def retrieve_with_metadata(
        self,
        query: str,
        n_results: int = 4,
        use_hyde: bool = True,
        retrieval_mode: str | None = None,
    ) -> list[dict]:
        """Run retrieval and enrich chunks with Postgres-backed metadata."""
        chunks, _ = self._retrieve_with_trace_internal(query, n_results, use_hyde, retrieval_mode)
        return self._enrich(chunks)

    def _retrieve_with_trace_internal(
        self,
        query: str,
        n_results: int,
        use_hyde: bool,
        retrieval_mode: str | None,
    ) -> tuple[list[dict], dict]:
        """Run the full retrieval pipeline and return raw ranked chunks plus a trace."""
        qmeta = MathQueryDetector.get_query_metadata(query)
        topic = qmeta["topic"]
        qtype = qmeta["query_type"]
        print(
            f"[Retrieval] math={qmeta['is_math']} "
            f"word_problem={qmeta['is_word_problem']} topic={topic} type={qtype}"
        )

        decision = self._decide_strategy(qmeta, use_hyde, retrieval_mode)
        print(
            f"[Retrieval] mode={decision.mode} "
            f"use_standard={decision.use_standard} use_hyde={decision.use_hyde}"
        )

        standard_chunks: list[dict] = []
        if decision.use_standard:
            print("[Retrieval] Step 1: Standard retrieval...")
            standard_chunks = self._standard_retrieve(query, self.standard_candidates)
        print(f"[Retrieval]   -> {len(standard_chunks)} standard candidates")

        hypothesis = query
        hyde_chunks: list[dict] = []
        if decision.use_hyde:
            print("[Retrieval] Step 2: Generating HyDE hypothesis...")
            hypothesis = self.hyde_gen.generate_hypothetical_answer(query, topic, qtype)
            print(f"[Retrieval]   Hypothesis: {hypothesis[:120]}...")
            hyde_chunks = self._hyde_retrieve(hypothesis, self.hyde_candidates)
        print(f"[Retrieval]   -> {len(hyde_chunks)} HyDE candidates")

        print(
            f"[Retrieval] Step 3: Rerank {len(standard_chunks) + len(hyde_chunks)} merged candidates..."
        )
        final = self._merge_and_rerank(
            query=query,
            qmeta=qmeta,
            standard_chunks=standard_chunks,
            hyde_chunks=hyde_chunks,
            n=n_results,
        )

        decision = self._apply_confidence_gate(final, decision)
        if not decision.accepted:
            print(f"[Retrieval] Context rejected: {decision.reason}")
            final = []
        else:
            print(f"[Retrieval] Context accepted: {decision.reason}")

        trace = {
            "query": query,
            "decision": {
                "mode": decision.mode,
                "use_standard": decision.use_standard,
                "use_hyde": decision.use_hyde,
                "accepted": decision.accepted,
                "reason": decision.reason,
            },
            "standard_retrieval": {
                "input": query,
                "method": "Embed query directly → Search",
                "results_count": len(standard_chunks),
                "chunks": [
                    {
                        "chunk_id": c["chunk_id"],
                        "text_preview": (c.get("text", "") or "")[:200],
                        "source": c.get("metadata", {}).get("source", "Unknown"),
                        "distance": round(c["distance"], 4),
                    }
                    for c in standard_chunks
                ],
            },
            "hyde_retrieval": {
                "input": hypothesis,
                "method": "Generate hypothesis → Embed → Search",
                "results_count": len(hyde_chunks),
                "chunks": [
                    {
                        "chunk_id": c["chunk_id"],
                        "text_preview": (c.get("text", "") or "")[:200],
                        "source": c.get("metadata", {}).get("source", "Unknown"),
                        "distance": round(c["distance"], 4),
                    }
                    for c in hyde_chunks
                ],
            },
            "final_merged": {
                "method": "Weighted rerank over merged candidates with confidence gating",
                "results_count": len(final),
                "chunks": [],
            },
            "prompt_sent_to_llm": "",
        }

        return final, trace

    def _enrich(self, chunks: list[dict]) -> list[dict]:
        """Enrich retrieved chunks with full text and document metadata from Postgres."""
        enriched = []
        for chunk in chunks:
            try:
                db_chunk = DocumentChunk.objects.get(embedding_id=chunk["chunk_id"])
                enriched.append(
                    {
                        "text": db_chunk.text_content,
                        "metadata": db_chunk.metadata,
                        "source_document": db_chunk.document.title,
                        "distance": round(chunk["distance"], 4),
                        "retrieval_method": chunk["found_by"],
                        "boosted": chunk["found_by"] == "both",
                        "chunk_id": chunk["chunk_id"],
                        "found_by": chunk["found_by"],
                        "rerank_score": round(chunk.get("rerank_score", 0), 6),
                    }
                )
            except DocumentChunk.DoesNotExist:
                enriched.append(
                    {
                        "text": chunk.get("text", ""),
                        "metadata": chunk.get("metadata", {}),
                        "source_document": "Unknown",
                        "distance": round(chunk["distance"], 4),
                        "retrieval_method": chunk["found_by"],
                        "boosted": chunk["found_by"] == "both",
                        "chunk_id": chunk["chunk_id"],
                        "found_by": chunk["found_by"],
                        "rerank_score": round(chunk.get("rerank_score", 0), 6),
                    }
                )
        return enriched

    def _standard_retrieve(self, query: str, n: int) -> list[dict]:
        """Search using the original user query embedding."""
        try:
            emb = self.embeddings.embed_query(query)
            results = self.vector_store.search(emb, n_results=n)
            return self._parse_results(results, source="standard")
        except Exception as e:
            print(f"[Retrieval] Standard error: {e}")
            return []

    def _hyde_retrieve(self, hypothesis: str, n: int) -> list[dict]:
        """Search using the HyDE-generated retrieval hypothesis."""
        try:
            emb = self.embeddings.embed_text(hypothesis)
            results = self.vector_store.search(emb, n_results=n)
            return self._parse_results(results, source="hyde")
        except Exception as e:
            print(f"[Retrieval] HyDE error: {e}")
            return []

    @staticmethod
    def _parse_results(results: dict | None, source: str) -> list[dict]:
        """Normalize Chroma search results into a simple candidate structure."""
        if not results:
            return []

        ids = results.get("ids", [[]])[0]
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        chunks = []
        for i, cid in enumerate(ids):
            chunks.append(
                {
                    "chunk_id": cid,
                    "text": docs[i] if i < len(docs) else "",
                    "metadata": metas[i] if i < len(metas) else {},
                    "distance": distances[i] if i < len(distances) else 1.0,
                    "found_by": source,
                }
            )
        return chunks

    def _decide_strategy(
        self,
        qmeta: dict,
        use_hyde: bool,
        retrieval_mode: str | None,
    ) -> RetrievalDecision:
        """Choose the retrieval path that best fits the query type."""
        mode = (retrieval_mode or settings.RAG_RETRIEVAL_MODE or "auto").lower()

        if mode == "off":
            return RetrievalDecision(mode=mode, use_standard=False, use_hyde=False, reason="RAG disabled")
        if mode == "standard":
            return RetrievalDecision(mode=mode, use_standard=True, use_hyde=False, reason="Standard-only mode")
        if mode == "hyde":
            return RetrievalDecision(mode=mode, use_standard=False, use_hyde=use_hyde, reason="HyDE-only mode")
        if mode == "merged":
            return RetrievalDecision(mode=mode, use_standard=True, use_hyde=use_hyde, reason="Forced hybrid mode")

        query_type = qmeta.get("query_type", "general")
        if not use_hyde:
            return RetrievalDecision(mode="auto", use_standard=True, use_hyde=False, reason="HyDE disabled by caller")
        if query_type in {"concept", "proof", "explanation"}:
            return RetrievalDecision(mode="auto", use_standard=True, use_hyde=True, reason="Conceptual query enables HyDE")
        if query_type == "word_problem":
            return RetrievalDecision(
                mode="auto",
                use_standard=True,
                use_hyde=False,
                reason="Word problem avoids HyDE to reduce number drift",
            )
        return RetrievalDecision(mode="auto", use_standard=True, use_hyde=True, reason="Balanced default retrieval")

    def _apply_confidence_gate(self, final_chunks: list[dict], decision: RetrievalDecision) -> RetrievalDecision:
        """Reject low-quality retrieval so weak context does not enter the prompt."""
        if not final_chunks:
            decision.accepted = False
            decision.reason = decision.reason or "No retrieval candidates found"
            return decision

        top_distance = final_chunks[0].get("distance", 999.0)
        if top_distance > self.max_accepted_distance:
            decision.accepted = False
            decision.reason = (
                f"Weak top match rejected (distance={top_distance:.3f}, "
                f"threshold={self.max_accepted_distance:.3f})"
            )
        else:
            decision.accepted = True
            decision.reason = (
                f"Accepted top match (distance={top_distance:.3f}, "
                f"threshold={self.max_accepted_distance:.3f})"
            )
        return decision

    def _merge_and_rerank(
        self,
        query: str,
        qmeta: dict,
        standard_chunks: list[dict],
        hyde_chunks: list[dict],
        n: int,
    ) -> list[dict]:
        """Merge candidates from both branches and rerank them with lightweight features."""
        merged: dict[str, dict] = {}

        for chunk in standard_chunks:
            self._upsert_candidate(merged, chunk, route="standard")
        for chunk in hyde_chunks:
            self._upsert_candidate(merged, chunk, route="hyde")

        ranked = []
        for candidate in merged.values():
            candidate["found_by"] = self._found_by_label(candidate)
            candidate["rerank_score"] = self._score_candidate(query, qmeta, candidate)
            ranked.append(candidate)

        ranked.sort(key=lambda c: (-c["rerank_score"], c["distance"], c["chunk_id"]))
        return ranked[:n]

    @staticmethod
    def _upsert_candidate(merged: dict[str, dict], chunk: dict, route: str) -> None:
        """Track best route-specific evidence for a chunk id."""
        cid = chunk["chunk_id"]
        if cid not in merged:
            merged[cid] = chunk.copy()
            merged[cid]["standard_distance"] = None
            merged[cid]["hyde_distance"] = None

        existing_distance = merged[cid].get("distance", chunk["distance"])
        if chunk["distance"] <= existing_distance:
            merged[cid]["text"] = chunk.get("text", merged[cid].get("text", ""))
            merged[cid]["metadata"] = chunk.get("metadata", merged[cid].get("metadata", {}))
            merged[cid]["distance"] = chunk["distance"]
        else:
            merged[cid]["distance"] = min(existing_distance, chunk["distance"])

        merged[cid][f"{route}_distance"] = chunk["distance"]

    @staticmethod
    def _found_by_label(candidate: dict) -> str:
        """Convert route evidence into a human-readable label."""
        has_standard = candidate.get("standard_distance") is not None
        has_hyde = candidate.get("hyde_distance") is not None
        if has_standard and has_hyde:
            return "both"
        if has_hyde:
            return "hyde"
        return "standard"

    def _score_candidate(self, query: str, qmeta: dict, candidate: dict) -> float:
        """Score a chunk using route agreement, metadata fit, and lexical overlap."""
        metadata = candidate.get("metadata", {}) or {}
        text = (candidate.get("text", "") or "").lower()
        query_terms = {term for term in query.lower().split() if len(term) > 3}
        overlap = sum(1 for term in query_terms if term in text)
        overlap_bonus = min(overlap, 5) * 0.02

        best_distance = candidate.get("distance", 999.0)
        base_similarity = 1.0 / (1.0 + max(best_distance, 0.0))

        route_bonus = 0.0
        if candidate.get("standard_distance") is not None:
            route_bonus += 0.08
        if candidate.get("hyde_distance") is not None:
            route_bonus += 0.05
        if candidate.get("found_by") == "both":
            route_bonus += 0.12

        topic_bonus = 0.0
        if qmeta.get("topic") != "general" and metadata.get("topic") == qmeta.get("topic"):
            topic_bonus += 0.08

        chunk_type = (metadata.get("chunk_type") or "").lower()
        query_type = qmeta.get("query_type")
        chunk_type_bonus = 0.0
        if query_type in {"concept", "explanation"} and chunk_type in {"definition", "theorem", "text"}:
            chunk_type_bonus += 0.06
        elif query_type == "proof" and chunk_type == "proof":
            chunk_type_bonus += 0.08
        elif query_type == "word_problem" and chunk_type in {"question", "solution", "example"}:
            chunk_type_bonus += 0.04

        return round(base_similarity + route_bonus + topic_bonus + chunk_type_bonus + overlap_bonus, 6)
