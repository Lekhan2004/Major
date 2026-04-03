import os
import sys
import shutil
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from documents.models import Document
from retrieval.document_processor import DocumentProcessor
from django.contrib.auth.models import User
from django.core.files import File

def reset_and_embed():
    print("=" * 60)
    print("🧹 WIPING OLD VECTOR DATABASE AND PROGRESS")
    print("=" * 60)
    
    # 1. Delete Chroma DB files physically
    chroma_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chroma_db')
    if os.path.exists(chroma_dir):
        print(f"🗑️  Deleting ChromaDB folder: {chroma_dir}")
        shutil.rmtree(chroma_dir)
        os.makedirs(chroma_dir) # Recreate empty dir
    
    # 2. Delete DB document records
    doc_count, _ = Document.objects.all().delete()
    print(f"🗑️  Deleted previous Document records from PostgreSQL: {doc_count}")
    
    # 3. Source directory
    rag_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rag")
    docs_tmp_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'media', 'documents')
    os.makedirs(docs_tmp_dir, exist_ok=True)

    print("\n=" * 60)
    print("📥 UPLOADING NEW RAG DOCUMENTS")
    print("=" * 60)
    
    user = User.objects.first()
    if not user:
        user = User.objects.create(username="admin")

    # 4. Upload files
    files = [f for f in os.listdir(rag_dir) if f.endswith(".md") or f.endswith(".txt")]
    files.sort()
    
    for filename in files:
        filepath = os.path.join(rag_dir, filename)
        with open(filepath, 'rb') as f:
            doc = Document.objects.create(
                user=user,
                title=filename.replace('.md', '').replace('.txt', '').replace('_', ' ').title(),
                file=File(f, name=filename),
                file_type='md' if filename.endswith('.md') else 'txt',
                file_size=os.path.getsize(filepath),
                processed=False
            )
            print(f"✅ Saved to pg: {doc.title}")

    # 5. Process
    print("\n=" * 60)
    print("🧠 EMBEDDING NEW DOCUMENTS INTO CHROMA")
    print("=" * 60)
    
    processor = DocumentProcessor()
    documents = Document.objects.filter(processed=False).order_by('id')
    
    total_chunks = 0
    for doc in documents:
        print(f"\n🔄 Embedding: {doc.title}...")
        try:
            result = processor.process_document(doc.id)
            if result['success']:
                 print(f"   ✅ Embedded! {result['chunks_created']} chunks generated.")
                 total_chunks += result['chunks_created']
            else:
                 print(f"   ❌ FAILED: {result['error']}")
        except Exception as e:
            print(f"   ❌ ERROR: {e}")
            
    print("\n" + "=" * 60)
    print(f"✨ DONE! Successfully created new vector db with {total_chunks} total chunks.")
    print("=" * 60)

if __name__ == "__main__":
    reset_and_embed()
