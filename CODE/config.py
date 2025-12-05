import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    DEBUG = os.getenv("DEBUG", "False").lower() == "true"
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    TRAIN_MODEL_ENABLED = os.getenv("TRAIN_MODEL_ENABLED", "true").lower() == "true"

    # Database: use the explicit hard-coded PostgreSQL URI per request.
    # This ignores environment variables and uses the single URI below.
    # If you need to change DB for deployment, edit this constant explicitly.
    SQLALCHEMY_DATABASE_URI = "postgresql://admin:admin123@192.168.1.81:5432/diabetes-poc"

    # Qdrant
    QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
    QDRANT_URL = os.getenv("QDRANT_URL")
    QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "diabetes-interventions")

    # Ollama
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")



