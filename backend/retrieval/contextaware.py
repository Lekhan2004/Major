import re
from dataclasses import dataclass
from typing import List, Dict, Any, Optional

from sentence_transformers import SentenceTransformer
import faiss
import numpy as np


# -----------------------------
# 1) Data model
# -----------------------------
@dataclass
class Chunk:
    chunk_id: str
    text: str
    meta: Dict[str, Any]


# -----------------------------
# 2) Helpers: section tracking + theorem extraction
# -----------------------------
SECTION_RE = re.compile(r"^(#{1,6})\s+(.*)\s*$")  # Markdown headers

# Matches common math blocks in plain text:
# Theorem 2.1 ... (until next block/header/blank rule)
BLOCK_START_RE = re.compile(
    r"^(Theorem|Lemma|Corollary|Proposition|Axiom|Definition)\b.*",
    re.IGNORECASE
)

# Matches LaTeX theorem-like environments
LATEX_ENV_RE = re.compile(
    r"\\begin\{(theorem|lemma|corollary|proposition|axiom|definition)\}(.*?)\\end\{\1\}",
    re.IGNORECASE | re.DOTALL
)


def extract_latex_blocks(text: str) -> List[Dict[str, str]]:
    blocks = []
    for m in LATEX_ENV_RE.finditer(text):
        env = m.group(1).lower()
        body = m.group(2).strip()
        blocks.append({"type": env, "body": body, "raw": m.group(0)})
    return blocks


def extract_plain_blocks(lines: List[str]) -> List[Dict[str, Any]]:
    blocks = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if BLOCK_START_RE.match(line):
            start = i
            block_type = BLOCK_START_RE.match(line).group(1).lower()

            i += 1
            # Capture until next block start or markdown header or end
            while i < len(lines):
                nxt = lines[i].strip()
                if BLOCK_START_RE.match(nxt) or SECTION_RE.match(nxt):
                    break
                # Heuristic: stop if we hit a strong delimiter
                if nxt == "" and (i - start) > 2:
                    break
                i += 1

            block_text = "\n".join(lines[start:i]).strip()
            blocks.append({"type": block_type, "body": block_text})
        else:
            i += 1
    return blocks


def build_chunks(doc_text: str, doc_id: str, doc_title: str) -> List[Chunk]:
    lines = doc_text.splitlines()

    # Track current section path for context
    section_stack: List[str] = []
    chunks: List[Chunk] = []

    # 2A) First, extract LaTeX environment blocks (good for textbooks/notes)
    latex_blocks = extract_latex_blocks(doc_text)
    latex_seen_raw = set(b["raw"] for b in latex_blocks)

    # 2B) Remove latex blocks from plain parsing to avoid duplicates (optional)
    # Simple approach: just do plain parsing on original lines anyway
    plain_blocks = extract_plain_blocks(lines)

    # 2C) Walk through lines to update section stack (for context)
    # Then assign nearest section context to each plain block by scanning upwards
    section_by_line = {}
    for idx, raw in enumerate(lines):
        m = SECTION_RE.match(raw.strip())
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            section_stack = section_stack[: level - 1]
            section_stack.append(title)
        section_by_line[idx] = list(section_stack)

    # Helper to make contextual text
    def contextualize(block_body: str, block_type: str, section_path: List[str]) -> str:
        header = " > ".join(section_path) if section_path else "Unsectioned"
        # Context packaging. This is the key idea for "contextual embedding".
        return (
            f"Document: {doc_title}\n"
            f"Section: {header}\n"
            f"Type: {block_type}\n\n"
            f"{block_body.strip()}"
        )

    # For plain blocks, approximate start line by searching the first line
    for k, b in enumerate(plain_blocks):
        first_line = b["body"].splitlines()[0].strip()
        # find first occurrence (simple heuristic)
        start_line = next((i for i, ln in enumerate(lines) if ln.strip() == first_line), 0)
        section_path = section_by_line.get(start_line, [])

        chunk_text = contextualize(b["body"], b["type"], section_path)
        chunks.append(
            Chunk(
                chunk_id=f"{doc_id}::plain::{k}",
                text=chunk_text,
                meta={
                    "doc_id": doc_id,
                    "doc_title": doc_title,
                    "type": b["type"],
                    "section_path": section_path,
                    "start_line": start_line,
                    "parser": "plain",
                },
            )
        )

    # Add LaTeX blocks too (often cleaner boundaries)
    for k, b in enumerate(latex_blocks):
        chunk_text = contextualize(b["body"], b["type"], section_path=[])
        chunks.append(
            Chunk(
                chunk_id=f"{doc_id}::latex::{k}",
                text=chunk_text,
                meta={
                    "doc_id": doc_id,
                    "doc_title": doc_title,
                    "type": b["type"],
                    "section_path": [],
                    "parser": "latex",
                },
            )
        )

    return chunks


# -----------------------------
# 3) Embed + store in FAISS
# -----------------------------
def build_faiss_index(chunks: List[Chunk], model_name: str = "all-MiniLM-L6-v2"):
    model = SentenceTransformer(model_name)

    texts = [c.text for c in chunks]
    emb = model.encode(texts, normalize_embeddings=True, show_progress_bar=True)
    emb = np.asarray(emb, dtype=np.float32)

    dim = emb.shape[1]
    index = faiss.IndexFlatIP(dim)  # cosine similarity since embeddings normalized
    index.add(emb)

    id_map = [c.chunk_id for c in chunks]
    meta_map = {c.chunk_id: c.meta for c in chunks}
    return index, model, id_map, meta_map


def search(index, model, id_map, meta_map, query: str, top_k: int = 5, filter_type: Optional[str] = None):
    q = model.encode([query], normalize_embeddings=True)
    q = np.asarray(q, dtype=np.float32)

    scores, idxs = index.search(q, top_k * 3)  # oversample then filter
    results = []
    for score, i in zip(scores[0], idxs[0]):
        chunk_id = id_map[i]
        meta = meta_map[chunk_id]
        if filter_type and meta.get("type") != filter_type.lower():
            continue
        results.append((float(score), chunk_id, meta))
        if len(results) >= top_k:
            break
    return results


# -----------------------------
# 4) Example usage
# -----------------------------
if __name__ == "__main__":
    doc_text = """
# Group Theory

## Homomorphisms

Definition 2.1 (Group Homomorphism).
A function f: G -> H is a homomorphism if f(xy)=f(x)f(y).

Theorem 2.2.
If f is a homomorphism, then f(e_G)=e_H and f(x^{-1})=f(x)^{-1}.
Proof. Standard.

Axiom (Choice).
Every family of nonempty sets has a choice function.
"""
    chunks = build_chunks(doc_text, doc_id="doc1", doc_title="Algebra Notes")
    index, model, id_map, meta_map = build_faiss_index(chunks)

    results = search(index, model, id_map, meta_map, query="property of homomorphism identity inverse", top_k=3)
    for score, chunk_id, meta in results:
        print(score, chunk_id, meta["type"], meta.get("section_path"))