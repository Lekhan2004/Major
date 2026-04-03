import re


class TextChunker:
    """
    Smart chunking for mathematical documents
    Preserves semantic units like theorems, definitions, proofs
    """
    
    def __init__(self, chunk_size=500, overlap=100):
        """
        Args:
            chunk_size: Target size in tokens (roughly words)
            overlap: Number of tokens to overlap between chunks
        """
        self.chunk_size = chunk_size
        self.overlap = overlap
    
    def chunk_text(self, text, metadata=None):
        """
        Split text into semantic chunks
        
        Args:
            text: Full document text
            metadata: Optional metadata dict
            
        Returns:
            List of dicts with 'text' and 'metadata'
        """
        if not text or not text.strip():
            return []

        text = self._normalize_text(text)

        # Split by semantic markers first. This now understands textbook-style
        # documents as well as markdown/GSM8K-style problem banks.
        semantic_chunks = self._split_by_semantics(text)

        # Ensure chunks are within size limits.
        final_chunks = []
        for chunk in semantic_chunks:
            if self._estimate_tokens(chunk) > self.chunk_size:
                final_chunks.extend(self._split_large_chunk(chunk))
            else:
                final_chunks.append(chunk)

        final_chunks = self._merge_related_chunks(final_chunks)
        final_chunks = self._dedupe_chunks(final_chunks)
        overlapped_chunks = self._add_overlap(final_chunks)

        result = []
        for i, chunk_text in enumerate(overlapped_chunks):
            chunk_metadata = metadata.copy() if metadata else {}
            chunk_metadata['chunk_index'] = i
            chunk_metadata['chunk_type'] = self._detect_chunk_type(chunk_text)

            result.append({
                'text': chunk_text,
                'metadata': chunk_metadata
            })

        return result

    def _normalize_text(self, text):
        """Normalize line endings and collapse excessive blank space."""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def _split_by_semantics(self, text):
        """
        Split by mathematical semantic markers
        """
        patterns = [
            r'(?m)^#{1,6}\s+.+$',
            r'(?m)^(?:Question|Problem|Example|Exercise|Solution|Answer|Worked Example)\b.*$',
            r'(?m)^(?:\*\*(?:Question|Problem|Example|Exercise|Solution|Answer)\*\*)\s*$',
            r'(?m)^(?:Q|A)\d+\s*[:.)-].*$',
            r'(?m)^\s*\d+\.\d+\s+.+$',
            r'(?m)^\s*(?:Chapter|Section)\s+\d+.*$',
            r'(?m)^---+\s*$',
            r'(?m)^\*\*\s*(?:Theorem|Definition|Lemma|Proof|Corollary)\b.*$',
            r'(?m)^(?:Theorem|Definition|Lemma|Proof|Corollary)\b.*$',
        ]

        chunks = self._split_by_markers(text, patterns)
        if chunks:
            return chunks

        return self._split_by_paragraphs(text)

    def _split_by_markers(self, text, patterns):
        """Split text at matched boundaries while preserving marker lines."""
        starts = {0}
        for pattern in patterns:
            starts.update(match.start() for match in re.finditer(pattern, text))

        starts = sorted(starts)
        if len(starts) <= 1:
            return []

        chunks = []
        for index, start in enumerate(starts):
            end = starts[index + 1] if index + 1 < len(starts) else len(text)
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
        return chunks

    def _split_large_chunk(self, text):
        """
        Split oversized chunks progressively: paragraphs first, then sentences.
        """
        paragraph_chunks = self._split_by_paragraphs(text)
        final_chunks = []

        for chunk in paragraph_chunks:
            if self._estimate_tokens(chunk) <= self.chunk_size:
                final_chunks.append(chunk)
            else:
                final_chunks.extend(self._split_by_sentences(chunk))

        return final_chunks

    def _split_by_paragraphs(self, text):
        """
        Split by paragraphs (double newlines)
        """
        paragraphs = re.split(r'\n\s*\n', text)

        chunks = []
        current_chunk = ""

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if self._estimate_tokens(current_chunk + " " + para) > self.chunk_size:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = para
            else:
                if current_chunk:
                    current_chunk += "\n\n" + para
                else:
                    current_chunk = para
        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks if chunks else [text]

    def _split_by_sentences(self, text):
        """Final fallback when paragraphs are still too large."""
        sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9(])', text)

        chunks = []
        current_chunk = ""
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            if self._estimate_tokens(current_chunk + " " + sentence) > self.chunk_size:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence
            else:
                current_chunk = f"{current_chunk} {sentence}".strip()

        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks if chunks else [text]

    def _dedupe_chunks(self, chunks):
        """Remove empty and duplicate chunks while preserving order."""
        seen = set()
        deduped = []

        for chunk in chunks:
            normalized = re.sub(r'\s+', ' ', chunk).strip()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            deduped.append(chunk.strip())

        return deduped

    def _merge_related_chunks(self, chunks):
        """
        Keep problem/solution pairs together when possible.
        This is especially important for GSM-style corpora where retrieving the
        question without the answer pattern is often not enough.
        """
        merged = []
        i = 0

        while i < len(chunks):
            current = chunks[i].strip()
            current_kind = self._segment_kind(current)

            if current_kind == "question" and i + 1 < len(chunks):
                nxt = chunks[i + 1].strip()
                next_kind = self._segment_kind(nxt)
                combined = f"{current}\n\n{nxt}".strip()

                if next_kind in {"solution", "answer"} and self._estimate_tokens(combined) <= self.chunk_size:
                    merged.append(combined)
                    i += 2
                    continue

            if current_kind == "header" and i + 1 < len(chunks):
                nxt = chunks[i + 1].strip()
                combined = f"{current}\n\n{nxt}".strip()
                if self._estimate_tokens(combined) <= self.chunk_size:
                    merged.append(combined)
                    i += 2
                    continue

            merged.append(current)
            i += 1

        return merged

    def _add_overlap(self, chunks):
        """
        Add overlap between consecutive chunks for context
        """
        if len(chunks) <= 1:
            return chunks

        overlapped = []
        for i, chunk in enumerate(chunks):
            if i == 0 or self._starts_new_section(chunk):
                overlapped.append(chunk)
            else:
                prev_words = chunks[i-1].split()[-self.overlap:]
                overlap_text = " ".join(prev_words)
                if overlap_text:
                    overlapped.append(overlap_text + "\n\n" + chunk)
                else:
                    overlapped.append(chunk)

        return overlapped

    def _starts_new_section(self, text):
        text = text.lstrip()
        return bool(re.match(
            r'^(#{1,6}\s+|(?:Question|Problem|Example|Exercise|Solution|Answer)\b|(?:Q|A)\d+\s*[:.)-])',
            text,
            re.IGNORECASE,
        ))

    def _segment_kind(self, text):
        text = text.lstrip()
        if re.match(r'^#{1,6}\s+', text):
            return "header"
        if re.match(r'^(?:Question|Problem|Example|Exercise)\b', text, re.IGNORECASE):
            return "question"
        if re.match(r'^(?:Solution)\b', text, re.IGNORECASE):
            return "solution"
        if re.match(r'^(?:Answer)\b', text, re.IGNORECASE):
            return "answer"
        return "other"

    def _estimate_tokens(self, text):
        """
        Rough token estimation (words + formulas)
        """
        if not text:
            return 0
        return len(text.split())

    def _detect_chunk_type(self, text):
        """
        Detect type of mathematical content
        """
        text_lower = text.lower()

        if any(word in text_lower for word in ['question', 'problem']):
            return 'question'
        elif any(word in text_lower for word in ['solution', 'answer']):
            return 'solution'
        if any(word in text_lower for word in ['theorem', 'lemma', 'corollary']):
            return 'theorem'
        elif 'definition' in text_lower:
            return 'definition'
        elif 'proof' in text_lower:
            return 'proof'
        elif 'example' in text_lower:
            return 'example'
        else:
            return 'text'
