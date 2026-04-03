import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from documents.models import Document
from retrieval.document_processor import DocumentProcessor

print("=" * 60)
print("Processing All Uploaded Documents")
print("=" * 60)

# Get all unprocessed documents
documents = Document.objects.all().order_by('id')

if not documents.exists():
    print("❌ No documents found in database!")
    print("Please upload documents first via API")
    sys.exit(1)

print(f"\nFound {documents.count()} document(s) to process:\n")

processor = DocumentProcessor()
results = []

for doc in documents:
    print(f"📄 Document {doc.id}: {doc.title}")
    print(f"   Type: {doc.file_type}, Size: {doc.file_size} bytes")
    print(f"   Processed: {doc.processed}")
    
    if doc.processed:
        print(f"   ⚠️  Already processed with {doc.chunk_count} chunks")
        reprocess = input(f"   Re-process? (y/n): ").lower()
        if reprocess != 'y':
            print(f"   ⏭️  Skipping...\n")
            continue
    
    print(f"   🔄 Processing...")
    try:
        result = processor.process_document(doc.id)
        
        if result['success']:
            print(f"   ✅ SUCCESS!")
            print(f"      - Chunks created: {result['chunks_created']}")
            print(f"      - Embeddings generated: {result['embeddings_generated']}")
            print(f"      - Vector DB size: {result['vector_store_size']}")
            results.append({
                'id': doc.id,
                'title': doc.title,
                'status': 'success',
                'chunks': result['chunks_created']
            })
        else:
            print(f"   ❌ FAILED: {result['error']}")
            results.append({
                'id': doc.id,
                'title': doc.title,
                'status': 'failed',
                'error': result['error']
            })
    except Exception as e:
        print(f"   ❌ ERROR: {str(e)}")
        results.append({
            'id': doc.id,
            'title': doc.title,
            'status': 'error',
            'error': str(e)
        })
    
    print()

# Summary
print("=" * 60)
print("PROCESSING SUMMARY")
print("=" * 60)
successful = [r for r in results if r['status'] == 'success']
failed = [r for r in results if r['status'] in ['failed', 'error']]

print(f"\n✅ Successful: {len(successful)}")
for r in successful:
    print(f"   - {r['title']}: {r['chunks']} chunks")

if failed:
    print(f"\n❌ Failed: {len(failed)}")
    for r in failed:
        print(f"   - {r['title']}: {r.get('error', 'Unknown error')}")

print(f"\n📊 ChromaDB Location: d:\\chatbot\\backend\\chroma_db\\")
print("=" * 60)
