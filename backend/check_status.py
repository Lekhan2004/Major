import os
import sys
import django

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from documents.models import Document, DocumentChunk
from retrieval.vector_store import VectorStore

print("=" * 60)
print("CHECKING CURRENT STATUS")
print("=" * 60)

# Check documents
docs = Document.objects.all()
print(f"\n📄 Total Documents: {docs.count()}")

for doc in docs:
    print(f"\n  ID {doc.id}: {doc.title}")
    print(f"     Type: {doc.file_type}")
    print(f"     Processed: {doc.processed}")
    print(f"     Chunks: {doc.chunk_count}")

# Check chunks in database
total_chunks = DocumentChunk.objects.count()
print(f"\n💾 Total Chunks in Database: {total_chunks}")

# Check vector store
try:
    vector_store = VectorStore()
    vector_count = vector_store.count_chunks()
    print(f"🧮 Total Vectors in ChromaDB: {vector_count}")
    print(f"📍 ChromaDB Location: d:\\chatbot\\backend\\chroma_db\\")
except Exception as e:
    print(f"⚠️  ChromaDB Error: {e}")

print("\n" + "=" * 60)
