import os
import sys
import django

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

# Now run migrations
from django.core.management import call_command

print("Running migrations...")
call_command('migrate', '--run-syncdb', verbosity=2)
print("✅ Migrations complete!")
