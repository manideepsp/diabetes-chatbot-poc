from qdrant_client import QdrantClient
from config import Config


def get_qdrant_client() -> QdrantClient:
    client = QdrantClient(
        url=Config.QDRANT_URL,
        api_key=Config.QDRANT_API_KEY,
    )
    print("Qdrant client initialized.")
    return client

def check_if_collection_exist(client, collection_to_check):
    collections = client.get_collections()
    collection_names = [col.name for col in collections.collections]

    if collection_to_check in collection_names:
        print(f"Collection '{collection_to_check}' exists!")
        return True
    else:
        print(f"Collection '{collection_to_check}' does NOT exist.")
        return False
    
def get_response_from_qdrant(client, collection_name, query_vector):
    """
    Search Qdrant for top 5 matches in given collection using provided query vector.
    Returns text suitable for agent or chatbot.
    """
    try:
        if check_if_collection_exist(client, collection_name):
            response = client.search(
                collection_name=collection_name,
                query_vector=query_vector,  # uses provided vector, not random!
                limit=5
            )
            if response:
                results_str = "\n".join(
                    f"ID: {point.id}, Score: {point.score}, Payload: {point.payload}"
                    for point in response
                )
                return f"Top 5 results for '{collection_name}':\n{results_str}"
            else:
                return f"No results found in collection '{collection_name}'."
        else:
            return f"Collection '{collection_name}' does not exist."
    except Exception as e:
        return f"Error during search in collection '{collection_name}': {e}"
    
# embeddings_utils.py
import numpy as np
from sentence_transformers import SentenceTransformer

# Use a global variable so the model loads only once
_embedding_model = None

def get_embedding(text: str) -> np.ndarray:
    """
    Generates a normalized embedding vector for a given text using the
    same SentenceTransformer model ('BAAI/bge-m3') used in Qdrant ingestion.

    Ensures consistent 1024-dim embeddings for similarity matching.
    """

    embedding_model = SentenceTransformer("BAAI/bge-m3")

    # Safety check
    if not isinstance(text, str) or not text.strip():
        raise ValueError("get_embedding() requires a non-empty string input.")

    # Generate normalized embedding (shape: [1024])
    vector = embedding_model.encode(
        text,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    # Ensure float32 for Qdrant compatibility
    return np.array(vector, dtype=np.float32)

