"""
Small script to validate that the app's Config loads and required environment variables are present.
Run inside the container or locally in the project venv.
"""
import os
import sys

# Attempt to import the CODE config
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'CODE'))
try:
    from config import Config
except Exception as e:
    print('Failed to import CODE.config:', e)
    sys.exit(2)

print('Config loaded successfully')
print('QDRANT_URL:', Config.QDRANT_URL)
print('QDRANT_COLLECTION:', Config.QDRANT_COLLECTION)
print('POSTGRES host,db,user:', Config.POSTGRES_HOST, Config.POSTGRES_DB, Config.POSTGRES_USER)

# Simple connectivity hints
if not Config.QDRANT_URL:
    print('[WARN] QDRANT_URL is empty. Set QDRANT_URL in .env or environment.')
if not Config.QDRANT_API_KEY:
    print('[WARN] QDRANT_API_KEY is empty. Set QDRANT_API_KEY in .env or environment.')

print('Done')
