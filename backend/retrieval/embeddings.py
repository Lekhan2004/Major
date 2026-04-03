import google.generativeai as genai
from django.conf import settings
import time
from aiagent.ollama_service import OllamaService


class EmbeddingsService:
    """
    Unified embeddings service - supports multiple providers
    """
    
    def __init__(self):
        self.provider = settings.EMBEDDING_PROVIDER
        self.embedding_model_name = self._resolve_model_name()

        if self.provider == "ollama":
            # Use the dedicated embedding model instead of the chat model.
            self.ollama = OllamaService(model=self.embedding_model_name)
        elif self.provider == "gemini":
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self.gemini_model = self.embedding_model_name

    def _resolve_model_name(self) -> str:
        """Resolve the active embedding model name for collection isolation and logs."""
        if self.provider == "ollama":
            return getattr(settings, "OLLAMA_EMBEDDING_MODEL", settings.OLLAMA_MODEL)
        if self.provider == "gemini":
            return getattr(settings, "GEMINI_EMBEDDING_MODEL", "models/embedding-001")
        return "unknown"
    
    def embed_text(self, text):
        """Generate embedding for text"""
        text = " ".join((text or "").split())
        if self.provider == "ollama":
            return self.ollama.generate_embeddings(text)
        elif self.provider == "gemini":
            result = genai.embed_content(
                model=self.gemini_model,
                content=text,
                task_type="retrieval_document"
            )
            return result['embedding']
    
    def embed_query(self, query):
        """Generate embedding for search query"""
        query = " ".join((query or "").split())
        if self.provider == "ollama":
            return self.ollama.generate_embeddings(query)
        elif self.provider == "gemini":
            result = genai.embed_content(
                model=self.gemini_model,
                content=query,
                task_type="retrieval_query"
            )
            return result['embedding']
    
    def embed_batch(self, texts, batch_size=100):
        """Generate embeddings for multiple texts"""
        embeddings = []
        cache = {}
        
        for i, text in enumerate(texts):
            normalized = " ".join((text or "").split())
            if normalized in cache:
                embedding = cache[normalized]
            else:
                embedding = self.embed_text(normalized)
                cache[normalized] = embedding
            embeddings.append(embedding)
            
            # Progress indicator
            if (i + 1) % 10 == 0:
                print(f"  Embedded {i + 1}/{len(texts)} chunks...")
            
            # delay for Gemini to avoid rate limits
            if self.provider == "gemini":
                time.sleep(0.1)
        
        return embeddings


# Backward compatibility
class GeminiEmbeddings(EmbeddingsService):
    """Legacy class name for compatibility"""
    pass
