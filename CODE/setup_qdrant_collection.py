import os
import uuid
import gc
from tqdm import tqdm
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct
from pdfminer.high_level import extract_text
from config import Config

# ---------------- CONFIG ----------------
QDRANT_URL = Config.QDRANT_URL
QDRANT_API_KEY = Config.QDRANT_API_KEY  # set this before running
COLLECTION_NAME = Config.QDRANT_COLLECTION
DATA_DIR = os.path.join(os.path.expanduser("~"), "diabetes-chatbot-poc", "src", "data", "interventions")
VECTOR_SIZE = 1024
BATCH_SIZE = 32  # Qdrant insert batch
# ----------------------------------------

def connect_qdrant():
    print(f"Connecting to Qdrant at {QDRANT_URL}")
    client = QdrantClient(
        url=QDRANT_URL,
        api_key=QDRANT_API_KEY,
        timeout=60,
        prefer_grpc=False
    )
    return client


def recreate_qdrant_collection(client):
    if client.collection_exists(COLLECTION_NAME):
        print(f"Deleting existing collection '{COLLECTION_NAME}'...")
        client.delete_collection(COLLECTION_NAME)

    print(f"Creating collection '{COLLECTION_NAME}'...")
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
    )


def extract_text_from_pdfs():
    docs = []
    for file in os.listdir(DATA_DIR):
        if file.endswith(".pdf"):
            path = os.path.join(DATA_DIR, file)
            print(f"Extracting text from {file}...")
            try:
                text = extract_text(path)
                docs.append({"name": file, "content": text})
            except Exception as e:
                print(f"⚠️ Error extracting {file}: {e}")
    return docs


def chunk_text(text, chunk_size=1000, overlap=100):
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end].strip())
        start += chunk_size - overlap
    return chunks


def embed_chunks(model, chunks):
    embeddings = []
    for i in tqdm(range(0, len(chunks), BATCH_SIZE), desc="Embedding chunks", ncols=100):
        batch = chunks[i:i+BATCH_SIZE]
        batch_embeds = model.encode(batch, show_progress_bar=False, convert_to_numpy=True, normalize_embeddings=True)
        embeddings.extend(batch_embeds)
    return embeddings


def upload_to_qdrant(client, chunks, embeddings, doc_name):
    print(f"Uploading {len(chunks)} chunks from {doc_name} to Qdrant...")
    for i in tqdm(range(0, len(chunks), BATCH_SIZE), desc=f"Uploading {doc_name}", ncols=100):
        batch_chunks = chunks[i:i+BATCH_SIZE]
        batch_embeds = embeddings[i:i+BATCH_SIZE]
        points = [
            PointStruct(id=str(uuid.uuid4()), vector=vec, payload={"text": chunk, "source": doc_name})
            for chunk, vec in zip(batch_chunks, batch_embeds)
        ]
        client.upsert(collection_name=COLLECTION_NAME, points=points)
        gc.collect()


def main():
    print("Loading embedding model: SentenceTransformer('BAAI/bge-m3')")
    model = SentenceTransformer("BAAI/bge-m3")

    client = connect_qdrant()
    recreate_qdrant_collection(client)

    documents = extract_text_from_pdfs()
    for doc in documents:
        chunks = chunk_text(doc["content"])
        embeddings = embed_chunks(model, chunks)
        upload_to_qdrant(client, chunks, embeddings, doc["name"])

    print("\n✅ Completed: all documents uploaded successfully!")


if __name__ == "__main__":
    main()
