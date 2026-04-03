import os
import sys
import json
import django

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')

# Force ollama for embeddings since chromadb has ollama vectors
os.environ['LLM_PROVIDER'] = 'ollama'
os.environ['EMBEDDING_PROVIDER'] = 'ollama'

django.setup()

from retrieval.vector_store import VectorStore

vs = VectorStore()
stats = vs.get_stats()
print(json.dumps(stats, indent=2))

# Get all chunks
results = vs.collection.get(include=['documents','metadatas'])
print(f"\nTotal chunks: {len(results['ids'])}")
for i, (id_, doc, meta) in enumerate(zip(results['ids'], results['documents'], results['metadatas'])):
    print(f"\n[{id_}]")
    print(f"  Source: {meta.get('source','?')}")
    print(f"  Topic: {meta.get('topic','?')}")
    print(f"  Text: {doc[:80]}...")
