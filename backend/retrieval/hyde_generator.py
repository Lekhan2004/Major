"""
HyDE Generator — math-aware hypothetical document embeddings.
Selects the right prompt template based on query type so the
hypothetical answer closely matches the vocabulary of academic documents.
"""

import re

from aiagent.ollama_service import OllamaService
from django.conf import settings

try:
    from aiagent.gemini import GeminiService
    _GEMINI_AVAILABLE = True
except Exception:
    _GEMINI_AVAILABLE = False


_WORD_PROBLEM_PROMPT = """\
You are a retrieval assistant for grade-school math.
Do not solve the problem with concrete arithmetic.
Rewrite it as a compact reasoning schema that preserves the structure only.
List:
1. quantities
2. variable roles
3. equation pattern
4. answer type
Keep the wording generic so semantically similar methods can be retrieved.

Problem: {query}

Reasoning schema:"""

_PROOF_PROMPT = """\
You are a mathematics professor writing lecture notes.
Write a concise, rigorous proof outline for the question below.
Use formal proof language: Let, Suppose, It follows that, Therefore, QED.

Question: {query}

Proof outline:"""

_COMPUTATION_PROMPT = """\
You are a mathematics tutor writing a worked example.
Show the method name first, then each calculation step on its own line. State the final answer.
Ignore multiple-choice option labels and solve the problem directly.

Question: {query}

Worked example:"""

_CONCEPT_PROMPT = """\
You are writing a mathematics encyclopedia entry.
Give a precise definition and list the key properties.
Use standard mathematical notation.

Question: {query}

Encyclopedia entry:"""

_MATH_PROMPT = """\
You are a mathematics textbook author. Write a concise, accurate textbook passage
that directly answers the question. Use formal mathematical language and notation.

Topic: {topic}
Question: {query}

Textbook passage:"""

_GENERAL_PROMPT = """\
You are a knowledgeable assistant. Write a concise, accurate reference answer
to the question below in academic language.

Question: {query}

Reference answer:"""


class HyDEGenerator:
    """Generates hypothetical answers for HyDE retrieval."""

    def __init__(self):
        self._llm = None
        self.last_hypothesis = ""

    @property
    def llm(self):
        if self._llm is None:
            if settings.LLM_PROVIDER == "gemini" and _GEMINI_AVAILABLE:
                try:
                    self._llm = GeminiService()
                except Exception:
                    self._llm = OllamaService(model=settings.OLLAMA_MODEL)
            else:
                self._llm = OllamaService(model=settings.OLLAMA_MODEL)
        return self._llm

    def generate_hypothetical_answer(
        self, query: str, topic: str = "general", query_type: str = "general"
    ) -> str:
        """Generate a retrieval-oriented hypothesis instead of a final answer."""
        cleaned_query = self._strip_answer_choices(query)
        prompt = self._pick_prompt(cleaned_query, topic, query_type)
        try:
            answer = self._clean_hypothesis(self.llm.get_response(prompt))
            self.last_hypothesis = answer if answer else cleaned_query
            return self.last_hypothesis
        except Exception as e:
            print(f"[HyDE] Error: {e}")
            self.last_hypothesis = cleaned_query
            return query

    def _pick_prompt(self, query: str, topic: str, query_type: str) -> str:
        if query_type == "word_problem":
            return _WORD_PROBLEM_PROMPT.format(query=query)
        elif query_type == "proof":
            return _PROOF_PROMPT.format(query=query)
        elif query_type == "computation":
            return _COMPUTATION_PROMPT.format(query=query)
        elif query_type == "concept":
            return _CONCEPT_PROMPT.format(query=query)
        elif topic != "general":
            return _MATH_PROMPT.format(query=query, topic=topic)
        else:
            return _GENERAL_PROMPT.format(query=query)

    def _strip_answer_choices(self, query: str) -> str:
        """Remove trailing multiple-choice options that often add retrieval noise."""
        stripped = re.sub(r"(?is)\boptions?\b\s*:.*$", "", query).strip()
        return stripped or query

    def _clean_hypothesis(self, text: str) -> str:
        text = text.strip()
        if not text:
            return ""

        cleaned_lines = [line.strip() for line in text.splitlines() if line.strip()]
        cleaned = "\n".join(cleaned_lines)

        max_chars = 1200
        if len(cleaned) > max_chars:
            cleaned = cleaned[:max_chars].rsplit(" ", 1)[0].strip()

        return cleaned
