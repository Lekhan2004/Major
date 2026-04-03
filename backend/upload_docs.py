import os
import sys
import django

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from documents.models import Document
from django.contrib.auth.models import User
from django.core.files import File

# Get user
user = User.objects.first()

# Documents directory
docs_dir = 'media/documents/'

# Upload each file
files = [
    ('calculus_fundamentals.txt', 'txt'),
    ('linear_algebra.txt', 'txt'),
    ('number_theory.txt', 'txt')
]

print("Uploading documents to database...")

for filename, file_type in files:
    filepath = os.path.join(docs_dir, filename)
    
    if os.path.exists(filepath):
        # Check if already exists
        if Document.objects.filter(title=filename.replace('.txt', '')).exists():
            print(f"⏭️  {filename} already exists, skipping")
            continue
        
        # Create document record
        with open(filepath, 'rb') as f:
            doc = Document.objects.create(
                user=user,
                title=filename.replace('.txt', '').replace('_', ' ').title(),
                file=File(f, name=filename),
                file_type=file_type,
                file_size=os.path.getsize(filepath),
                processed=False
            )
            print(f"✅ Uploaded: {doc.title} (ID: {doc.id})")
    else:
        print(f"❌ File not found: {filepath}")

print("\n📄 Total documents in DB:", Document.objects.count())
