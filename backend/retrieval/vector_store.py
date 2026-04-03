import chromadb
from chromadb.config import Settings
from django.conf import settings as django_settings
import os
import re


class VectorStore:
    """
    ChromaDB vector store for document chunks
    """
    
    def __init__(self):
        # Set up ChromaDB persistence directory
        persist_dir = os.path.join(django_settings.BASE_DIR, 'chroma_db')
        os.makedirs(persist_dir, exist_ok=True)
        
        # Initialize ChromaDB client
        self.client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )
        
        # Keep collections keyed to the embedding model, not the chat model.
        # This prevents dimension mismatches when generation and embedding use
        # different models.
        provider = getattr(django_settings, "EMBEDDING_PROVIDER", "unknown")
        if provider == "ollama":
            model = getattr(
                django_settings,
                "OLLAMA_EMBEDDING_MODEL",
                getattr(django_settings, "OLLAMA_MODEL", "default"),
            )
        elif provider == "gemini":
            model = getattr(django_settings, "GEMINI_EMBEDDING_MODEL", "models_embedding_001")
        else:
            model = "default"
        normalized_model = re.sub(r"[^a-zA-Z0-9]+", "_", str(model)).strip("_").lower()
        self.collection_name = f"document_chunks_{provider}_{normalized_model}"

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"description": f"Math document chunks for RAG ({provider}/{model})"}
        )
    
    def add_chunks(self, chunk_ids, embeddings, texts, metadatas):
        """
        Add document chunks to vector store
        
        Args:
            chunk_ids: List of unique chunk IDs
            embeddings: List of embedding vectors
            texts: List of chunk texts
            metadatas: List of metadata dicts
        """
        try:
            self.collection.add(
                ids=chunk_ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas
            )
            print(f"Added {len(chunk_ids)} chunks to vector store")
        except Exception as e:
            print(f"Error adding chunks: {e}")
            raise
    
    def search(self, query_embedding, n_results=5, filter_metadata=None):
        """
        Search for similar chunks using vector similarity
        
        Args:
            query_embedding: Query embedding vector
            n_results: Number of results to return
            filter_metadata: Optional metadata filters
            
        Returns:
            dict: Search results with ids, documents, metadatas, distances
        """
        try:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
                where=filter_metadata
            )
            return results
        except Exception as e:
            print(f"Error searching: {e}")
            raise
    
    def delete_chunks(self, chunk_ids):
        """
        Delete chunks from vector store
        
        Args:
            chunk_ids: List of chunk IDs to delete
        """
        try:
            self.collection.delete(ids=chunk_ids)
            print(f"Deleted {len(chunk_ids)} chunks from vector store")
        except Exception as e:
            print(f"Error deleting chunks: {e}")
            raise
    
    def get_chunk(self, chunk_id):
        """
        Get a specific chunk by ID
        
        Args:
            chunk_id: Chunk ID
            
        Returns:
            dict: Chunk data
        """
        try:
            result = self.collection.get(ids=[chunk_id])
            return result
        except Exception as e:
            print(f"Error getting chunk: {e}")
            raise
    
    def count_chunks(self):
        """
        Get total number of chunks in vector store
        
        Returns:
            int: Number of chunks
        """
        return self.collection.count()
    
    def delete_document_chunks(self, document_id):
        """
        Delete all chunks for a specific document
        
        Args:
            document_id: Document ID
        """
        try:
            # Query all chunks for this document
            results = self.collection.get(
                where={"document_id": document_id}
            )
            
            if results['ids']:
                self.collection.delete(ids=results['ids'])
                print(f"Deleted {len(results['ids'])} chunks for document {document_id}")
        except Exception as e:
            print(f"Error deleting document chunks: {e}")
            raise
    
    def reset_collection(self):
        """
        Reset the entire collection (careful!)
        """
        try:
            self.client.delete_collection(self.collection_name)
            self.collection = self.client.get_or_create_collection(
                name=self.collection_name,
                metadata={"description": self.collection.metadata.get("description", "Math document chunks for RAG")}
            )
            print("Collection reset successfully")
        except Exception as e:
            print(f"Error resetting collection: {e}")
            raise
