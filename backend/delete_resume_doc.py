import os
import sys
import django

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from documents.models import Document

# Delete the resume document that no longer exists
try:
    resume_doc = Document.objects.filter(title__icontains='resume').first()
    if resume_doc:
        print(f"Deleting document: {resume_doc.title}")
        resume_doc.delete()
        print("✅ Deleted!")
    else:
        print("No resume document found in database")
except Exception as e:
    print(f"Error: {e}")
